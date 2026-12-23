"""Local model access, image analysis and shared image maths."""
import gc
import os
import threading
from collections import OrderedDict
from pathlib import Path

os.environ.setdefault("GLOG_minloglevel", "2")
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"
ANALYSIS_SIDE = 1600
_lock = threading.RLock()
_heavy = OrderedDict()
MAX_HEAVY = 2          # large ONNX sessions kept in memory at once (8 GB machines)


# ------------------------------------------------------------------ models
def model_path(name):
    p = MODELS / name
    if not p.exists():
        raise FileNotFoundError(f"Model {name} is missing. Run setup_offline.py once while online.")
    return p


def session(name):
    import onnxruntime as ort
    with _lock:
        if name in _heavy:
            _heavy.move_to_end(name)
            return _heavy[name]
        while len(_heavy) >= MAX_HEAVY:
            _heavy.popitem(last=False)
            gc.collect()
        opt = ort.SessionOptions()
        opt.log_severity_level = 3
        opt.enable_cpu_mem_arena = not name.startswith("birefnet")     # its peak must not stay reserved
        opt.intra_op_num_threads = max(1, (os.cpu_count() or 4) // 2)
        _heavy[name] = ort.InferenceSession(str(model_path(name)), opt, providers=["CPUExecutionProvider"])
        return _heavy[name]


def release_models():
    with _lock:
        _heavy.clear()
        gc.collect()


def matting_model():
    """The 1024 px model needs about 7 GB while it runs, so it is only used on larger machines."""
    big = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") >= 15 * 2 ** 30
    return "birefnet_hq.onnx" if big and (MODELS / "birefnet_hq.onnx").exists() else "birefnet.onnx"


def _nchw(rgb, mean=(.485, .456, .406), std=(.229, .224, .225)):
    x = (rgb - np.float32(mean)) / np.float32(std)
    return x.transpose(2, 0, 1)[None].astype(np.float32)


def _task(kind, rgb8):
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb8))
    if kind == "face":
        opts = vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=model_path("face_landmarker.task").read_bytes()),
            num_faces=20)
        cls = vision.FaceLandmarker
    else:
        opts = vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=model_path("pose_landmarker.task").read_bytes()),
            num_poses=4)
        cls = vision.PoseLandmarker
    with _lock, cls.create_from_options(opts) as task:
        return task.detect(image)


# ------------------------------------------------------------------- maths
def lab(rgb):
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2Lab)


def rgb(lab_img):
    return np.clip(cv2.cvtColor(lab_img, cv2.COLOR_Lab2RGB), 0, 1)


def hex_rgb(value):
    return np.float32([int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def hex_lab(value):
    return lab(hex_rgb(value)[None, None])[0, 0]


def resize(img, w, h):
    if img.shape[1] == w and img.shape[0] == h:
        return img
    shrink = w * h < img.shape[0] * img.shape[1]
    return cv2.resize(img, (int(w), int(h)), interpolation=cv2.INTER_AREA if shrink else cv2.INTER_LINEAR)


def fit(img, side):
    h, w = img.shape[:2]
    k = side / max(h, w)
    return img if k >= 1 else resize(img, max(1, round(w * k)), max(1, round(h * k)))


def blur(img, sigma):
    """Gaussian blur; large radii run on a reduced copy, which is visually identical."""
    if sigma < .3:
        return img
    if sigma <= 4:
        return cv2.GaussianBlur(img, (0, 0), sigma)
    h, w = img.shape[:2]
    k = min(sigma / 2.5, min(h, w) / 8)
    if k <= 1:
        return cv2.GaussianBlur(img, (0, 0), sigma)
    small = resize(img, max(4, round(w / k)), max(4, round(h / k)))
    small = cv2.GaussianBlur(small, (0, 0), sigma / k)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)


def mblur(img, mask, sigma):
    """Blur that ignores pixels outside the mask, so edges do not bleed in."""
    m = mask if img.ndim == 2 else mask[..., None]
    den = blur(mask, sigma)
    den = den if img.ndim == 2 else den[..., None]
    return (blur(img * m, sigma) + 1e-3 * img) / (np.maximum(den, 0) + 1e-3)


def smoothstep(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, m):
    if isinstance(m, np.ndarray) and m.ndim == 2 and a.ndim == 3:
        m = m[..., None]
    return a + (b - a) * m


def poly(points, shape, feather=0.):
    """Soft filled polygon."""
    h, w = shape[:2]
    k = min(1., 1024 / max(h, w))
    m = np.zeros((max(1, round(h * k)), max(1, round(w * k))), np.uint8)
    cv2.fillPoly(m, [np.round(np.float32(points) * k * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    m = blur(m.astype(np.float32) / 255, feather * k)
    return np.clip(resize(m, w, h), 0, 1)


def ellipse(center, radius, shape, power=1.):
    yy, xx = np.ogrid[:shape[0], :shape[1]]
    rx, ry = (radius, radius) if np.isscalar(radius) else radius
    d = ((xx - center[0]) / max(rx, 1e-3)) ** 2 + ((yy - center[1]) / max(ry, 1e-3)) ** 2
    return np.exp(-(d.astype(np.float32) ** power) * 1.2)


def refine(mask, guide, radius=8, eps=1e-3):
    """Fast guided filter: snap a low-resolution mask to edges of a full-resolution guide."""
    h, w = guide.shape[:2]
    mh, mw = mask.shape[:2]
    gray = guide if guide.ndim == 2 else cv2.cvtColor(guide, cv2.COLOR_RGB2GRAY)
    g = resize(gray, mw, mh)
    box = lambda x: cv2.blur(x, (2 * radius + 1,) * 2)
    mg, mm = box(g), box(mask)
    a = (box(g * mask) - mg * mm) / (box(g * g) - mg * mg + eps)
    b = mm - a * mg
    return np.clip(resize(box(a), w, h) * gray + resize(box(b), w, h), 0, 1)


# ---------------------------------------------------------------- analysis
class Face:
    """One detected face; coordinates are fractions of the image size."""

    def __init__(self, pts):
        self.n = np.float32(pts)

    def set_aspect(self, w, h):
        px = self.n * (w, h)
        self.fw = float(np.linalg.norm(px[454] - px[234])) / w
        self.fh = float(np.linalg.norm(px[10] - px[152])) / w
        c = (px.min(0) + px.max(0)) / 2
        side = 2.2 * max(self.fh, self.fw) * w
        c[1] -= .04 * side
        self.box = [(c[0] - side / 2) / w, (c[1] - side / 2) / h, (c[0] + side / 2) / w, (c[1] + side / 2) / h]

    def roi(self, shape):
        h, w = shape[:2]
        x0, y0, x1, y1 = self.box
        return (max(0, int(x0 * w)), max(0, int(y0 * h)), min(w, int(np.ceil(x1 * w))), min(h, int(np.ceil(y1 * h))))


class Patch:
    """A face crop at the working resolution with landmarks and region masks in crop pixels."""

    def __init__(self, img, face, face_index):
        h, w = img.shape[:2]
        self.face, self.index = face, face_index
        self.x0, self.y0, self.x1, self.y1 = face.roi(img.shape)
        self.img = img[self.y0:self.y1, self.x0:self.x1].copy()
        self.shape = self.img.shape[:2]
        self.pts = face.n * (w, h) - (self.x0, self.y0)
        self.fw = face.fw * w
        up = self.pts[10] - self.pts[152]
        self.up = up / (np.linalg.norm(up) + 1e-6)
        right = self.pts[454] - self.pts[234]
        self.right = right / (np.linalg.norm(right) + 1e-6)

    def paste(self, img):
        img[self.y0:self.y1, self.x0:self.x1] = self.img

    def region(self, *classes):
        m = self.face.parse[list(classes)].sum(0)
        return smoothstep(resize(m, self.shape[1], self.shape[0]), .3, .7)

    def poly(self, ids, feather=0.):
        return poly(self.pts[ids], self.shape, feather * self.fw)

    def skin(self, neck=True):
        m = self.region(1, 10, 7, 8, *([14] if neck else []))
        grow = .012 * self.fw
        for ids in (EYE_L, EYE_R, BROW_L, BROW_R, LIPS):
            p = self.pts[ids]
            c = p.mean(0)
            d = p - c
            p = c + d * (1 + grow / (np.linalg.norm(d, axis=1, keepdims=True) + 1e-3) * 1.6)
            m = m * (1 - poly(p, self.shape, .006 * self.fw))
        for i in (NOSTRIL_L, NOSTRIL_R):
            m = m * (1 - ellipse(self.pts[i], .022 * self.fw, self.shape, 2))
        return m


FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148,
             176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
EYE_L = [33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7]
EYE_R = [263, 466, 388, 387, 386, 385, 384, 398, 362, 382, 381, 380, 374, 373, 390, 249]
BROW_L = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
BROW_R = [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
LIPS = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146]
INNER_LIPS = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308, 324, 318, 402, 317, 14, 87, 178, 88, 95]
IRIS = [(468, [469, 470, 471, 472], EYE_L), (473, [474, 475, 476, 477], EYE_R)]
NOSTRIL_L, NOSTRIL_R = 242, 462


def _face_boxes(img8):
    """YuNet boxes (x, y, w, h) in pixels: finds distant and turned faces MediaPipe misses."""
    h, w = img8.shape[:2]
    with _lock:
        net = cv2.FaceDetectorYN.create(str(model_path("yunet.onnx")), "", (w, h), .7, .3, 200)
        found = net.detect(cv2.cvtColor(img8, cv2.COLOR_RGB2BGR))[1]
    return [] if found is None else [f[:4] for f in found]


def _detect_faces(img8):
    """Locate faces, then place landmarks on an enlarged crop of each one."""
    h, w = img8.shape[:2]
    tiles = []
    for x, y, bw, bh in _face_boxes(img8):
        if max(bw, bh) < 16:
            continue
        r = 1.1 * max(bw, bh)
        x0, y0 = max(0, int(x + bw / 2 - r)), max(0, int(y + bh / 2 - r))
        tiles.append((x0, y0, min(w, int(x + bw / 2 + r)) - x0, min(h, int(y + bh / 2 + r)) - y0))
    found = []
    for x, y, tw, th in tiles + [(0, 0, w, h)]:         # the full frame catches extreme close-ups
        crop = img8[y:y + th, x:x + tw]
        if max(tw, th) < 512:
            k = 512 / max(tw, th)
            crop = cv2.resize(crop, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        for lm in _task("face", crop).face_landmarks:
            p = np.float32([((q.x * tw + x) / w, (q.y * th + y) / h) for q in lm])
            c, size = p.mean(0), np.ptp(p, axis=0)
            if c.min() < 0 or c.max() > 1:
                continue
            if all(np.any(np.abs(c - o.mean(0)) > .5 * np.maximum(size, np.ptp(o, axis=0))) for o in found):
                found.append(p)
    return sorted(found, key=lambda p: p[:, 0].mean())


class Analysis:
    """Everything learned from an image, computed once at a fixed size.

    Preview and full-resolution export share it, so both apply the same edit."""

    def __init__(self, img):
        self.small = fit(img, ANALYSIS_SIDE).astype(np.float32).copy()
        self.h, self.w = self.small.shape[:2]
        self.img8 = (self.small * 255 + .5).astype(np.uint8)
        self.faces = [Face(p) for p in _detect_faces(self.img8)]
        for f in self.faces:
            f.set_aspect(self.w, self.h)
            f.parse = self._parse(f.box)
        self.cache = {}
        self._matte = self._hair = self._pose = None

    def _crop(self, box):
        x0, x1 = box[0] * self.w, box[2] * self.w
        y0, y1 = box[1] * self.h, box[3] * self.h
        k = 512 / (x1 - x0), 512 / (y1 - y0)
        m = np.float32([[k[0], 0, -x0 * k[0]], [0, k[1], -y0 * k[1]]])
        return cv2.warpAffine(self.small, m, (512, 512), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)

    def _parse(self, box):
        """19-class face parsing, returned for the part of the box inside the image."""
        s = session("bisenet.onnx")
        out = s.run(None, {s.get_inputs()[0].name: _nchw(self._crop(box))})[0][0].astype(np.float32)
        out = np.exp(out - out.max(0))
        out /= out.sum(0)
        x0, y0, x1, y1 = box
        cut = lambda a, lo, hi: int(round((np.clip(a, 0, 1) - lo) / (hi - lo) * 512))
        return out[:, cut(y0, y0, y1):max(cut(y1, y0, y1), 1), cut(x0, x0, x1):max(cut(x1, x0, x1), 1)].copy()

    @property
    def matte(self):
        """Person alpha at analysis size (BiRefNet)."""
        if self._matte is None:
            s = session(matting_model())
            inp = s.get_inputs()[0]
            side = inp.shape[2]
            x = _nchw(resize(self.small, side, side))
            if "16" in inp.type:
                x = x.astype(np.float16)
            out = np.squeeze(s.run(None, {inp.name: x})[-1]).astype(np.float32)
            if out.min() < -.01 or out.max() > 1.01:
                out = 1 / (1 + np.exp(-np.clip(out, -40, 40)))
            self._matte = np.clip(resize(out, self.w, self.h), 0, 1)
        return self._matte

    @property
    def hair(self):
        """Hair mask of all faces at analysis size; a second wide pass covers long hair."""
        if self._hair is None:
            full = np.zeros((self.h, self.w), np.float32)
            for f in self.faces:
                x0, y0, x1, y1 = f.box
                cx, cy, sx, sy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0), (y1 - y0)
                wide = [cx - sx * .9, cy - sy * .6, cx + sx * .9, cy + sy * 1.2]
                for box, parse in ((wide, self._parse(wide)), (f.box, f.parse)):
                    a, b = max(0, int(box[0] * self.w)), max(0, int(box[1] * self.h))
                    c, d = min(self.w, int(np.ceil(box[2] * self.w))), min(self.h, int(np.ceil(box[3] * self.h)))
                    m = resize(parse[17], c - a, d - b)
                    view = full[b:d, a:c]
                    if box is wide:
                        np.maximum(view, m, out=view)
                    else:
                        t = np.minimum(1, np.minimum.outer(np.hanning(d - b), np.hanning(c - a)) * 6).astype(np.float32)
                        view += (m - view) * t
            self._hair = smoothstep(full, .25, .75).astype(np.float32)
        return self._hair

    @property
    def pose(self):
        """33 body landmarks of the largest person as (x, y, visibility), or None."""
        if self._pose is None:
            poses = _task("pose", self.img8).pose_landmarks
            arr = [np.float32([(q.x, q.y, q.visibility or 0) for q in p]) for p in poses]
            self._pose = max(arr, key=lambda p: np.ptp(p[:, 1])) if arr else False
        return self._pose if self._pose is not False else None


# --------------------------------------------------------------- inpainting
def _lama(crop, mask):
    s = session("lama.onnx")
    a, b = (i.name for i in s.get_inputs())
    x = resize(crop, 512, 512).transpose(2, 0, 1)[None].astype(np.float32)
    m = (resize(mask.astype(np.float32), 512, 512) > .02).astype(np.float32)[None, None]
    out = s.run(None, {a: x, b: m})[0][0].transpose(1, 2, 0)
    if out.max() > 2:
        out = out / 255
    return np.clip(resize(out.astype(np.float32), crop.shape[1], crop.shape[0]), 0, 1)


def _texture(crop, fill, mask, sigma):
    """Give upsampled fill the native grain of clean neighbouring pixels."""
    low = blur(crop, sigma)
    high = crop - low
    out = fill.copy()
    n, labels, stats, _ = cv2.connectedComponentsWithStats((mask > .05).astype(np.uint8))
    H, W = mask.shape
    energy, rng = np.abs(high).mean(2), np.random.default_rng(0)
    for i in range(1, min(n, 400)):
        x, y, w, h, _ = stats[i]
        here, best = labels[y:y + h, x:x + w] == i, None
        pad = int(3 * sigma) + 4
        near = np.s_[max(0, y - pad):y + h + pad, max(0, x - pad):x + w + pad]
        clean = energy[near][mask[near] <= .05]
        grain = float(np.median(clean)) if clean.size else 0.
        for ang in np.arange(0, 2 * np.pi, np.pi / 6):
            for r in (1.2, 2.0):
                xx, yy = int(x + np.cos(ang) * w * r), int(y + np.sin(ang) * h * r)
                if xx < 0 or yy < 0 or xx + w > W or yy + h > H or (mask[yy:yy + h, xx:xx + w][here] > .05).any():
                    continue
                donor = np.s_[yy:yy + h, xx:xx + w]      # similar and calm: never copy strands or edges
                level = energy[donor][here].mean()
                if level > 2.2 * grain + .002:
                    continue
                cost = np.abs(low[donor][here] - fill[y:y + h, x:x + w][here]).mean() + 4 * level
                if best is None or cost < best[0]:
                    best = cost, xx, yy
        if best:
            _, xx, yy = best
            out[y:y + h, x:x + w][here] += high[yy:yy + h, xx:xx + w][here]
        else:                                    # no matching neighbour: neutral grain of the same strength
            noise = blur(rng.normal(0, 1, (h, w)).astype(np.float32), .5 * sigma)
            out[y:y + h, x:x + w][here] += (noise * grain / (np.abs(noise).mean() + 1e-6))[here][:, None]
    return np.clip(out, 0, 1)


def lama_fill(crop, hard):
    """LaMa result with native grain; only meaningful where `hard` is 1."""
    fill = _lama(crop, hard)
    scale = max(crop.shape[:2]) / 512
    if scale > 1.15:
        fill = _texture(crop, fill, hard, 1.2 * scale)
    return fill


def soft_edge(hard, feather):
    return np.clip(blur(hard, feather) * 2 - 1, 0, 1) if feather > .3 else hard


def inpaint_crop(crop, mask, feather=1.5):
    """LaMa on one crop. `mask` is 0..1; pixels outside it are returned untouched."""
    if mask.max() < .05:
        return crop
    hard = (mask > .05).astype(np.float32)
    return mix(crop, lama_fill(crop, hard), soft_edge(hard, feather))


def inpaint(img, mask, dilate=7):
    """Remove painted areas at native resolution, one context crop per cluster of strokes."""
    H, W = img.shape[:2]
    mask = (mask > .1).astype(np.uint8)
    if not mask.any():
        return img
    if dilate:
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * dilate + 1,) * 2))
    k = max(1, max(H, W) // 800)
    grouped = cv2.dilate(resize(mask.astype(np.float32), W // k, H // k), np.ones((25, 25)))
    _, _, stats, _ = cv2.connectedComponentsWithStats((grouped > 0).astype(np.uint8))
    out = img.copy()
    for x, y, w, h, _ in stats[1:]:
        cx, cy = (x + w / 2) * k, (y + h / 2) * k
        side = int(min(max(512, 1.8 * k * max(w, h)), max(H, W)))
        sw, sh = min(side, W), min(side, H)
        x0, y0 = int(np.clip(cx - sw / 2, 0, W - sw)), int(np.clip(cy - sh / 2, 0, H - sh))
        view = np.s_[y0:y0 + sh, x0:x0 + sw]
        out[view] = inpaint_crop(out[view], mask[view].astype(np.float32), 2.5)
        mask[view] = 0
    return out


# ----------------------------------------------------------------- warping
def mls(v, p, q, alpha=1.3, rigid=False, soft=0.):
    """Moving least squares deformation (Schaefer et al.) with 2-D points as complex numbers.

    `soft` is a radius that rounds off the peaks at control points, which avoids wavy contours."""
    z = lambda a: (np.asarray(a, np.float64) @ [1, 1j])
    v, p, q = z(v), z(p), z(q)
    out = np.empty_like(v)
    for s in range(0, len(v), 4096):
        x = v[s:s + 4096, None]
        w = 1 / (np.abs(p - x) ** 2 + soft ** 2 + 1e-6) ** alpha
        w /= w.sum(1, keepdims=True)
        pc, qc = (w * p).sum(1, keepdims=True), (w * q).sum(1, keepdims=True)
        ph, qh = p - pc, q - qc
        m = (w * np.conj(ph) * qh).sum(1, keepdims=True)
        m /= (np.abs(m) + 1e-12) if rigid else ((w * np.abs(ph) ** 2).sum(1, keepdims=True) + 1e-12)
        out[s:s + 4096] = ((x - pc) * m + qc)[:, 0]
    return np.stack([out.real, out.imag], 1)


class Warp:
    """Sum of smooth displacement grids in image fractions, applied in a single resampling."""

    def __init__(self):
        self.grids = []

    def add(self, box, grid):
        if np.abs(grid).max() > 1e-6:
            self.grids.append((tuple(map(float, box)), grid.astype(np.float32)))

    def apply(self, img, linear=False):
        if not self.grids:
            return img
        h, w = img.shape[:2]
        out = np.empty_like(img)
        for y in range(0, h, 512):
            ys, xs = np.mgrid[y:min(y + 512, h), 0:w].astype(np.float32)
            mx, my = xs.copy(), ys.copy()
            for (x0, y0, x1, y1), g in self.grids:
                gx = ((xs + .5) / w - x0) / (x1 - x0) * (g.shape[1] - 1)
                gy = ((ys + .5) / h - y0) / (y1 - y0) * (g.shape[0] - 1)
                d = cv2.remap(g, gx, gy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
                mx += d[..., 0] * w
                my += d[..., 1] * h
            out[y:y + 512] = cv2.remap(img, mx, my, cv2.INTER_LINEAR if linear else cv2.INTER_LANCZOS4,
                                       borderMode=cv2.BORDER_REPLICATE)
        return np.clip(out, 0, 1)


def grid_points(box, nx, ny):
    x0, y0, x1, y1 = box
    gx, gy = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny))
    return np.stack([gx.ravel(), gy.ravel()], 1)
