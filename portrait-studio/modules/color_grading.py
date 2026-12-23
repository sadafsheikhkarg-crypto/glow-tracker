"""Global colour: tone, white balance, HSL mixer, LUTs, dehaze, denoise, reference matching."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from scipy.linalg import sqrtm
from scipy.ndimage import map_coordinates

from .common import ROOT, blur, fit, lab, mix, resize, rgb, smoothstep
from .imageio import load
from .params import HSL_BANDS

LUTS = ROOT / "luts"
TONE = ("exposure", "contrast", "highlights", "shadows", "whites", "blacks", "temperature", "tint", "vibrance",
        "saturation")
HSL = [f"hsl_{b.lower()}_{c}" for b in HSL_BANDS for c in "hsl"]
CENTER = {"Red": 0, "Orange": 25, "Yellow": 55, "Green": 120, "Blue": 220, "Purple": 290}
LUMA = np.float32([.2126, .7152, .0722])


def list_luts():
    return ["None"] + sorted(p.name for p in LUTS.glob("*.cube"))


@lru_cache(maxsize=16)
def _read_cube(path, _mtime):
    size, lo, hi, rows = None, np.zeros(3), np.ones(3), []
    for line in Path(path).read_text(errors="replace").splitlines():
        t = line.split()
        if not t or t[0].startswith("#"):
            continue
        if t[0] == "LUT_3D_SIZE":
            size = int(t[1])
        elif t[0] == "DOMAIN_MIN":
            lo = np.float64(t[1:4])
        elif t[0] == "DOMAIN_MAX":
            hi = np.float64(t[1:4])
        elif t[0][0] in "0123456789.-+":
            rows.append([float(x) for x in t[:3]])
    if not size or len(rows) != size ** 3:
        raise ValueError(f"{Path(path).name} is not a valid 3D .cube LUT")
    return np.float32(rows).reshape(size, size, size, 3), np.float32(lo), np.float32(hi)     # indexed b, g, r


def read_lut(name):
    path = LUTS / Path(name).name
    if not path.exists():
        raise ValueError(f"LUT {name} was not found in luts/")
    return _read_cube(str(path), path.stat().st_mtime)


def _strips(img, fn, rows=384):
    """Run a per-pixel function in parallel strips, in place, to limit memory."""
    def work(y):
        img[y:y + rows] = fn(img[y:y + rows])
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(work, range(0, img.shape[0], rows)))
    return img


def _tone(s):
    v = {k: s[k] / 100 for k in TONE}
    t, g = v["temperature"], v["tint"]
    gain = np.float32([1 + .28 * t + .06 * g, 1 - .14 * g, 1 - .28 * t + .06 * g])
    gain = gain / (gain @ LUMA) * 2 ** (2 * v["exposure"])

    def fn(x):
        x = np.maximum(x, 0) ** 2.2 * gain
        if v["exposure"] > 0 or t or g:              # roll highlights off instead of clipping them
            over = np.maximum(x - .8, 0)
            x = np.where(x > .8, .8 + .2 * (1 - np.exp(-over / .2)), x)
        x = x ** (1 / 2.2)
        y = (x @ LUMA)[..., None]
        n = y
        if v["contrast"]:
            c = v["contrast"]
            n = n + (.9 * c if c > 0 else .55 * c) * (n - .45) * 4 * np.clip(n * (1 - n), 0, .25)
        n = n + .38 * v["shadows"] * np.clip(n, 0, 1) ** .6 * (1 - smoothstep(n, .1, .65))
        n = n + .3 * v["highlights"] * smoothstep(n, .4, .95) * (1.15 - np.clip(n, 0, 1))
        n = n + .16 * v["whites"] * np.clip(n, 0, 1) ** 3 + .14 * v["blacks"] * (1 - np.clip(n, 0, 1)) ** 4
        x = x * (np.maximum(n, 0) / (y + 1e-4)) if n is not y else x
        if v["blacks"] > 0:
            x = x + np.maximum(.14 * v["blacks"] * (1 - np.clip(n, 0, 1)) ** 4 - x, 0) * .5
        if v["vibrance"] or v["saturation"]:
            y = (x @ LUMA)[..., None]
            sat = np.ptp(x, axis=-1, keepdims=True) / (x.max(-1, keepdims=True) + 1e-4)
            warm = smoothstep(x[..., :1] - x[..., 2:3], .05, .3) * .4                  # protect skin
            x = y + (x - y) * np.maximum(0, (1 + v["saturation"]) * (1 + v["vibrance"] * (1 - sat) * (1 - warm)))
        return np.clip(x, 0, 1).astype(np.float32)
    return fn


def _hsl(s):
    order = sorted(HSL_BANDS, key=CENTER.get)
    cen = [CENTER[b] for b in order]

    def fn(x):
        hls = cv2.cvtColor(x, cv2.COLOR_RGB2HLS)
        H, dh, ds, dl = hls[..., 0], 0., 0., 0.
        chroma = smoothstep(np.ptp(x, axis=-1), .02, .12)
        for i, b in enumerate(order):
            h, sa, l = (s[f"hsl_{b.lower()}_{c}"] / 100 for c in "hsl")
            if not (h or sa or l):
                continue
            left, right = (cen[i] - cen[i - 1]) % 360, (cen[(i + 1) % 6] - cen[i]) % 360
            d = (H - cen[i] + 180) % 360 - 180
            w = np.cos(np.clip(np.where(d < 0, -d / left, d / right), 0, 1) * np.pi / 2) ** 2 * chroma
            dh, ds, dl = dh + w * h * 30, ds + w * sa, dl + w * l
        hls[..., 0] = (H + dh) % 360
        hls[..., 2] = np.clip(hls[..., 2] * (1 + ds), 0, 1)
        L = hls[..., 1]
        hls[..., 1] = np.clip(L + dl * .9 * L * (1 - L), 0, 1)
        return np.clip(cv2.cvtColor(hls, cv2.COLOR_HLS2RGB), 0, 1)
    return fn


def _lut(name, amount):
    cube, lo, hi = read_lut(name)
    n = cube.shape[0] - 1

    def fn(x):
        c = (np.clip((x - lo) / (hi - lo), 0, 1) * n).reshape(-1, 3).T[::-1]
        out = np.stack([map_coordinates(cube[..., i], c, order=1, mode="nearest") for i in range(3)], 1)
        return np.clip(x + (out.reshape(x.shape) - x) * amount, 0, 1)
    return fn


def _dehaze(img, amount):
    small = fit(img, 600)
    r = 2 * (max(small.shape[:2]) // 80) + 1
    dark = cv2.erode(small.min(2), np.ones((r, r)))
    top = dark >= np.percentile(dark, 99.5)
    air = np.maximum(small[top].mean(0), .5)
    t = 1 - .75 * amount * blur(cv2.erode((small / air).min(2), np.ones((r, r))), r)
    t = np.clip(resize(t, img.shape[1], img.shape[0]), .3, 1)[..., None]
    return np.clip((img - air) / t + air, 0, 1)


def _denoise(img, amount):
    """Edge-preserving luminance filter plus stronger colour-noise smoothing."""
    L = lab(img)
    k = max(1, round(max(img.shape[:2]) / 1600))
    y = L[..., 0]
    eps, box = (1 + 5 * amount) ** 2, lambda v: cv2.blur(v, (4 * k + 1,) * 2)
    m = box(y)
    a = np.maximum(box(y * y) - m * m, 0)
    a = a / (a + eps)
    L[..., 0] = mix(y, box(a) * y + box(m - a * m), amount)
    guide = np.dstack([L[..., 1:], y * .3])
    L[..., 1:] = mix(L[..., 1:], cv2.bilateralFilter(guide, 5, 8 * amount + 1, 2. * k)[..., :2], amount)
    return rgb(L)


@lru_cache(maxsize=4)
def _reference(path, _mtime):
    return lab(np.ascontiguousarray(fit(load(path)[0], 400))).reshape(-1, 3)


def _match(img, s, source):
    """Statistics come from `source` so tiles, previews and exports agree."""
    ref = _reference(s["ref_image"], Path(s["ref_image"]).stat().st_mtime)
    src = lab(np.ascontiguousarray(fit(source, 400))).reshape(-1, 3)
    ms, mr = src.mean(0), ref.mean(0)
    if s["ref_method"] == "Reinhard LAB":
        T = np.diag(np.clip(ref.std(0) / (src.std(0) + 1e-3), .4, 2.5))
    else:                       # closed-form optimal transport between the two colour Gaussians
        cs, cr = np.cov(src.T) + np.eye(3) * .5, np.cov(ref.T) + np.eye(3) * .5
        root = np.real(sqrtm(cs))
        inv = np.linalg.inv(root)
        T = inv @ np.real(sqrtm(root @ cr @ root)) @ inv
        u, d, vt = np.linalg.svd(T)
        T = u @ np.diag(np.clip(d, .3, 2.5)) @ vt
    T, amount = T.astype(np.float32), s["ref_amount"] / 100
    return lambda x: mix(x, rgb(((lab(x) - ms) @ T.T + mr).astype(np.float32)), amount)


def apply(img, s):
    img = np.ascontiguousarray(img)
    if s["denoise"] > 0:
        img = _denoise(img, s["denoise"] / 100)
    if s["dehaze"] > 0:
        img = _dehaze(img, s["dehaze"] / 100)
    if any(s[k] for k in TONE):
        img = _strips(img, _tone(s))
    if s["ref_amount"] > 0 and s["ref_image"]:
        img = _strips(img, _match(img, s, img.copy() if max(img.shape) < 500 else fit(img, 400)))
    if any(s[k] for k in HSL):
        img = _strips(img, _hsl(s))
    if s["lut"] != "None" and s["lut_amount"] > 0:
        img = _strips(img, _lut(s["lut"], s["lut_amount"] / 100))
    return img
