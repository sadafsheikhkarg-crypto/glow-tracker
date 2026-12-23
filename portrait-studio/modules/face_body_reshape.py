"""Moving Least Squares reshaping of faces and bodies, collected into one smooth warp."""
import cv2
import numpy as np

from .common import (BROW_L, BROW_R, EYE_L, EYE_R, FACE_OVAL, INNER_LIPS, LIPS, blur, ellipse, grid_points, lab, mls,
                     rgb, smoothstep)

FACE_KEYS = ("face_width", "v_shape", "chin", "nose", "eyes", "brows", "lips", "smile", "double_chin")
BODY_KEYS = ("waist", "arms", "shoulders", "head", "neck", "legs")
NOSE_L, NOSE_R, NOSE_MID = [129, 98, 64, 49, 102], [358, 327, 294, 279, 331], [168, 6, 197, 195, 5, 4, 2]
JAW_L, JAW_R = [58, 172, 136, 150, 149, 176], [288, 397, 365, 379, 378, 400]
UNDER_CHIN = [152, 148, 176, 149, 150, 377, 400, 378, 379]


def _window(nx, ny):
    """Fades a local grid to zero at its border so the surroundings never move."""
    f = lambda n: smoothstep(np.minimum(np.linspace(0, 1, n), np.linspace(1, 0, n)), 0, .16)
    return np.outer(f(ny), f(nx))[..., None]


def face_warp(warp, face, index, s, w, h):
    if not any(s[k] for k in FACE_KEYS):
        return
    on = lambda k: s[k] / 100
    pts = face.n.astype(np.float64) * (w, h)
    fw = face.fw * w
    up = pts[10] - pts[152]
    up /= np.linalg.norm(up)
    right = np.array([-up[1], up[0]])
    if right @ (pts[454] - pts[234]) < 0:
        right = -right
    mid = pts[168]
    side = lambda i: (pts[i] - mid) @ right
    ids = sorted(set(FACE_OVAL + EYE_L + EYE_R + BROW_L + BROW_R + LIPS + INNER_LIPS + NOSE_L + NOSE_R + NOSE_MID
                     + JAW_L + JAW_R + [468, 473]))
    move = {i: np.zeros(2) for i in ids}

    for i in FACE_OVAL:
        below = smoothstep(np.array(-((pts[i] - pts[10]) @ up) / fw), .15, .7)
        move[i] -= right * side(i) * .13 * on("face_width") * below
    for group in (JAW_L, JAW_R):
        for i, k in zip(group, (.5, .85, 1, 1, .8, .5)):
            move[i] -= right * side(i) * .16 * on("v_shape") * k
            move[i] += up * fw * .02 * on("v_shape") * k
    for i, k in ((152, 1), (148, .95), (377, .95), (176, .8), (400, .8), (149, .5), (378, .5)):
        move[i] -= up * fw * .07 * on("chin") * k
    for i in NOSE_L + NOSE_R:
        move[i] -= right * side(i) * .22 * on("nose")
    for eye, iris in ((EYE_L, 468), (EYE_R, 473)):
        c = pts[eye].mean(0)
        for i in eye + [iris]:
            move[i] += (pts[i] - c) * .2 * on("eyes")
    for brow in (BROW_L, BROW_R):
        for i in brow:
            move[i] += up * fw * .045 * on("brows")
    c = pts[LIPS].mean(0)
    for i in LIPS:
        d = pts[i] - c
        move[i] += (up * (d @ up) * .3 + right * (d @ right) * .04) * on("lips")
    for corner, near, sign in ((61, [185, 146, 78, 40, 91], -1), (291, [409, 375, 308, 270, 321], 1)):
        for i, k in [(corner, 1)] + [(n, .5) for n in near]:
            move[i] += (up * .04 + right * sign * .02) * fw * on("smile") * k

    p = [pts[i] for i in ids]
    q = [pts[i] + move[i] for i in ids]
    for i in UNDER_CHIN:                      # points below the jaw are lifted towards it
        for drop, lift in ((.09, .06), (.18, .085), (.32, .03)):
            base = pts[i] - up * fw * drop
            p.append(base)
            q.append(base + up * fw * lift * on("double_chin") + move[i] * max(0, 1 - drop * 4))
    x0, y0, x1, y1 = face.box
    box = (x0 * w, y0 * h, x1 * w, y1 * h)
    ring = grid_points(box, 9, 9)
    edge = (ring[:, 0] <= box[0] + 1) | (ring[:, 0] >= box[2] - 1) | (ring[:, 1] <= box[1] + 1) | (ring[:, 1] >= box[3] - 1)
    p, q = np.vstack([p, ring[edge]]), np.vstack([q, ring[edge]])
    n = 80
    v = grid_points(box, n, n)
    # Backward map: for each output position, where to read from.
    d = ((mls(v, q, p, soft=.045 * fw) - v) / (w, h)).reshape(n, n, 2) * _window(n, n)
    d = cv2.GaussianBlur(d, (0, 0), 1.2)
    warp.add(tuple(face.box), d)


def soften_under_chin(p, s):
    """Lift the shadow under the jaw towards the brightness of the face."""
    if s["double_chin"] <= 0:
        return
    fw, pts = p.fw, p.pts
    zone = np.zeros(p.shape, np.float32)
    for i in UNDER_CHIN:
        zone = np.maximum(zone, ellipse(pts[i] - p.up * fw * .13, (.13 * fw, .1 * fw), p.shape))
    jaw = p.poly(FACE_OVAL, .012)
    zone *= (1 - jaw) * p.region(1, 14)
    L = lab(p.img)
    face_l = np.median(L[..., 0][jaw > .8]) if (jaw > .8).any() else 65
    low = blur(L[..., 0], .05 * fw)
    L[..., 0] += np.clip(face_l * .88 - low, 0, 14) * .6 * zone * s["double_chin"] / 100
    p.img = rgb(L)


# -------------------------------------------------------------------- body
def _edge(matte, start, direction, limit):
    """Distance from `start` to the silhouette edge along `direction`."""
    h, w = matte.shape
    for t in np.arange(0, limit, 1.):
        x, y = (start + direction * t).astype(int)
        if not (0 <= x < w and 0 <= y < h) or matte[y, x] < .5:
            return t
    return limit


def body_warp(warp, a, s):
    """Body sliders act on the largest person; the background is pinned with anchor points."""
    if not any(s[k] for k in BODY_KEYS) or a.pose is None:
        return
    w, h, matte = a.w, a.h, a.matte
    on = lambda k: s[k] / 100
    pose = a.pose
    pt = pose[:, :2].astype(np.float64) * (w, h)
    seen = lambda *i: all(pose[j, 2] > .5 and -.02 < pose[j, 0] < 1.02 and -.02 < pose[j, 1] < 1.02 for j in i)
    if not seen(11, 12):
        return
    span = np.linalg.norm(pt[11] - pt[12])
    neck = (pt[11] + pt[12]) / 2
    p, q = [], []

    def put(point, delta=(0., 0.)):
        p.append(point)
        q.append(point + np.asarray(delta))

    if seen(23, 24):
        hip = (pt[23] + pt[24]) / 2
        down = (hip - neck) / (np.linalg.norm(hip - neck) + 1e-6)
        across = np.array([-down[1], down[0]])
        torso = np.linalg.norm(hip - neck)
        for t, k in ((.3, 0), (.5, .7), (.66, 1), (.8, .7), (1., 0)):
            c = neck + down * torso * t
            for sign in (-1, 1):
                r = _edge(matte, c, across * sign, .62 * span)
                put(c + across * sign * r, -across * sign * r * .24 * k * on("waist"))
            put(c)
        for j in (25, 26, 27, 28):
            if seen(j):
                put(pt[j])
    for sh, el, wr in ((11, 13, 15), (12, 14, 16)):
        out = (pt[sh] - neck) / (np.linalg.norm(pt[sh] - neck) + 1e-6)
        pull = -out * span * .1 * on("shoulders")
        r = _edge(matte, pt[sh], out, .3 * span)
        put(pt[sh] + out * r, pull)
        put(pt[sh], pull * .8)
        for i, j, ts in ((sh, el, (.35, .65, .95)), (el, wr, (.35, .7))):
            if not seen(i, j):
                continue
            along = pt[j] - pt[i]
            n = np.array([-along[1], along[0]]) / (np.linalg.norm(along) + 1e-6)
            for t in ts:
                c = pt[i] + along * t
                follow = pull * (.6 * (1 - t) if i == sh else 0)
                for sign in (-1, 1):
                    r = _edge(matte, c, n * sign, .2 * span)
                    put(c + n * sign * r, follow - n * sign * r * .28 * on("arms"))
    if any(s[k] for k in ("waist", "arms", "shoulders")):
        away = cv2.dilate((matte > .1).astype(np.uint8), np.ones((int(.1 * span) | 1,) * 2))
        nx, ny = 26, max(8, round(26 * h / w))
        for g in grid_points((0, 0, w - 1, h - 1), nx, ny):
            if not away[int(g[1]), int(g[0])]:
                put(g)
        gx, gy = 90, max(20, round(90 * h / w))
        v = grid_points((0, 0, w, h), gx, gy)
        d = (mls(v, q, p, alpha=1.5, rigid=True, soft=.09 * span) - v).reshape(gy, gx, 2)
        reach = cv2.distanceTransform((matte < .3).astype(np.uint8), cv2.DIST_L2, 5)
        keep = 1 - smoothstep(cv2.resize(reach, (gx, gy), interpolation=cv2.INTER_AREA), .08 * span, .5 * span)
        border = smoothstep(np.minimum.reduce([v[:, 0], w - v[:, 0], v[:, 1]]), 0, .06 * w).reshape(gy, gx)
        warp.add((0, 0, 1, 1), d * (keep * border)[..., None] / (w, h))

    if s["head"] or s["neck"]:
        _head_and_neck(warp, a, s, pt, neck, span)
    if s["legs"] > 0 and seen(23, 24):
        hip_y = (pt[23][1] + pt[24][1]) / 2
        foot = max([pt[j][1] for j in (27, 28, 29, 30, 31, 32) if seen(j)], default=h)
        if foot - hip_y > .08 * h:
            top, want = _head_top(matte), .14 * (foot - hip_y) * on("legs")
            rise = min(want, .6 * top)
            sink = min(want - rise, .5 * max(0, h - foot))
            _rows(warp, h, [0, top, hip_y, foot, h], [0, top - rise, hip_y - rise, foot + sink, h])


def _head_top(matte):
    rows = np.nonzero((matte > .5).any(1))[0]
    return float(rows[0]) if len(rows) else 0.


def _rows(warp, h, src, dst):
    """Move whole image rows from src to dst heights: vertical lines stay straight."""
    ys = np.linspace(0, h, 240)
    dy = np.float32(np.interp(ys, np.maximum.accumulate(np.array(dst, float) + np.arange(len(dst)) * 1e-3), src) - ys)
    dy = cv2.GaussianBlur(dy[:, None].repeat(8, 1), (0, 0), 2, borderType=cv2.BORDER_REPLICATE)
    dy[0] = 0
    warp.add((0, 0, 1, 1), np.dstack([np.zeros_like(dy), dy / h]))


def _head_and_neck(warp, a, s, pt, neck, span):
    w, h = a.w, a.h
    ears = (pt[7] + pt[8]) / 2
    f = min(a.faces, key=lambda f: np.linalg.norm(f.n.mean(0) * (w, h) - ears), default=None)
    fh = f.fh * w if f is not None else span * .5
    chin = f.n[152].astype(float) * (w, h) if f is not None else ears + [0, fh * .6]
    if s["head"]:
        # Scale about the chin so the head stays attached to the neck; fades out around the hair.
        x0, y0, x1, y1 = box = (chin[0] - 2.2 * fh, chin[1] - 2.7 * fh, chin[0] + 2.2 * fh, chin[1] + 1.1 * fh)
        n = 90
        g = grid_points(box, n, n)
        rel = g - (chin - [0, .1 * fh])
        r = np.hypot(rel[:, 0] / (1.05 * fh), np.where(rel[:, 1] < 0, rel[:, 1] / (1.45 * fh), rel[:, 1] / (.45 * fh)))
        k = 1 + .3 * s["head"] / 100
        d = rel * (1 / k - 1) * (1 - smoothstep(r, .75, 1.75))[:, None]
        warp.add((x0 / w, y0 / h, x1 / w, y1 / h), (d / (w, h)).reshape(n, n, 2))
    if s["neck"] > 0 and neck[1] > chin[1]:
        top, want = _head_top(a.matte), .16 * fh * s["neck"] / 100
        rise = min(want, .6 * top)
        sink = want - rise                      # without headroom the shoulders move down instead
        end = max(neck[1], chin[1] + .25 * fh)
        rows = np.nonzero(a.matte[-3:].max(0) > .5)[0]
        bottom = h + sink if len(rows) else h       # cropped at the frame: let the body slide out
        _rows(warp, h, [0, top, chin[1], end, h], [0, top - rise, chin[1] - rise, end + sink, bottom])
