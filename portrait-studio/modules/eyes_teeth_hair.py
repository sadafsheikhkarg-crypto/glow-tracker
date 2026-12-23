"""Eyes, teeth, glasses glare and hair."""
import cv2
import numpy as np

from .common import (INNER_LIPS, IRIS, blur, ellipse, hex_lab, inpaint_crop, lab, mblur, mix, poly, refine,
                     resize, rgb, smoothstep)

HAIR_KEYS = ("hair_tint", "hair_shine", "flyaway", "hairline")


def teeth_mask(p, L):
    """Feathered teeth area inside the open mouth, without gums, lips and tongue."""
    top, bottom = p.pts[13], p.pts[14]
    if np.linalg.norm(top - bottom) < .02 * p.fw:
        return None
    mouth = p.poly(INNER_LIPS, .004)
    inside = mouth > .6
    if inside.sum() < 12:
        return None
    ref = np.percentile(L[..., 0][inside], 85)
    hsv = cv2.cvtColor(p.img, cv2.COLOR_RGB2HSV)
    pink = smoothstep(L[..., 1], 11, 19) * smoothstep(hsv[..., 1], .22, .38)
    m = mouth * (1 - pink) * smoothstep(L[..., 0], ref * .5, ref * .72)
    return blur(m, .005 * p.fw)


def _glare(p, amount, cache):
    def build():
        glasses = p.region(6)
        if (glasses > .5).sum() < .004 * p.fw ** 2:
            return None                                # no glasses: leave natural highlights alone
        ids = [70, 63, 105, 66, 107, 336, 296, 334, 293, 300, 446, 261, 6, 31, 226,
               117, 118, 119, 346, 347, 348]
        hull = cv2.convexHull(np.float32(p.pts[ids]))[:, 0]
        zone = np.maximum(poly(hull, p.shape, .01 * p.fw), blur(glasses, .01 * p.fw))
        L = lab(p.img)
        chroma = np.hypot(L[..., 1], L[..., 2])
        local = blur(L[..., 0], .09 * p.fw)
        hit = (L[..., 0] > 78) & (L[..., 0] > local + 12) & (chroma < 26) & (zone > .4)
        n, lbl, st, _ = cv2.connectedComponentsWithStats(hit.astype(np.uint8))
        keep = st[:, 4] > (.018 * p.fw) ** 2           # tiny catchlights stay
        keep[0] = False
        if not keep.any():
            return None
        r = 2 * max(1, round(.012 * p.fw)) + 1
        m = cv2.dilate(keep[lbl].astype(np.float32), np.ones((r, r)))
        ys, xs = np.nonzero(m)
        pad = int(.35 * p.fw)
        v = np.s_[max(0, ys.min() - pad):ys.max() + pad, max(0, xs.min() - pad):xs.max() + pad]
        delta = inpaint_crop(p.img[v], m[v], .006 * p.fw) - p.img[v]
        iris = np.zeros(p.shape, np.float32)            # keep fine iris detail under the glare
        for c, ring, _ in IRIS:
            iris = np.maximum(iris, ellipse(p.pts[c], np.linalg.norm(p.pts[ring] - p.pts[c], axis=1).mean(), p.shape, 3))
        fine = p.img[v] - blur(p.img[v], .012 * p.fw)
        return v, delta + fine * (iris[v] * m[v] * .5)[..., None]
    key = ("glare", p.index, p.shape)
    if key not in cache:
        cache[key] = build()
    if cache[key]:
        v, delta = cache[key]
        p.img[v] = np.clip(p.img[v] + delta * amount, 0, 1)


def apply(p, s, cache=None):
    """Per-face eye and teeth edits."""
    cache = {} if cache is None else cache
    on = lambda k: s[k] / 100
    if s["glare"] > 0:
        _glare(p, on("glare"), cache)
    if not any(s[k] > 0 for k in ("iris", "sclera", "catchlight", "teeth_white", "teeth_bright")):
        return
    L = lab(p.img)
    for c, ring, eye in IRIS:
        r = np.linalg.norm(p.pts[ring] - p.pts[c], axis=1).mean()
        openness = np.linalg.norm(p.pts[eye[4]] - p.pts[eye[12]]) / (np.linalg.norm(p.pts[eye[0]] - p.pts[eye[8]]) + 1e-6)
        if openness < .12:
            continue
        lid = p.poly(eye, .004)
        disc = ellipse(p.pts[c], r, p.shape, 4)
        if s["iris"] > 0:
            m = np.clip(disc * 1.2, 0, 1) * lid * on("iris")
            pupil = 1 - ellipse(p.pts[c], r * .42, p.shape, 3)
            detail = L[..., 0] - blur(L[..., 0], .25 * r)
            L[..., 0] += m * pupil * (9 + .6 * detail)
            L[..., 1:] *= 1 + (m * pupil * .45)[..., None]
        if s["sclera"] > 0:
            white = lid * (1 - np.clip(ellipse(p.pts[c], r * 1.12, p.shape, 4) * 1.5, 0, 1)) * smoothstep(L[..., 0], 25, 50)
            m = white * on("sclera")
            smooth = mblur(L, (white > .3).astype(np.float32), .012 * p.fw)
            L += (smooth - L) * (m * .6)[..., None]
            L[..., 1] -= np.maximum(L[..., 1] - 1, 0) * m * .8
            L[..., 2] -= np.maximum(L[..., 2] - 2, 0) * m * .5
            L[..., 0] += 5 * m
        if s["catchlight"] > 0:
            spot = p.pts[c] + (p.up * .38 - p.right * .3) * r
            light = np.clip(1.5 * ellipse(spot, .2 * r, p.shape, 2), 0, 1) * lid * on("catchlight")
            L = mix(L, np.float32([97, 0, 0]), light * .9)
    if s["teeth_white"] > 0 or s["teeth_bright"] > 0:
        m = teeth_mask(p, L)
        if m is not None:
            L[..., 2] -= np.maximum(L[..., 2] - 2, 0) * m * on("teeth_white") * .8
            L[..., 1] -= np.maximum(L[..., 1] - 1, 0) * m * on("teeth_white") * .4
            L[..., 0] += np.clip(94 - L[..., 0], 0, 40) * .42 * m * on("teeth_bright")
    p.img = rgb(L)


# -------------------------------------------------------------------- hair
def _bounds(mask, shape, pad=.03):
    ys, xs = np.nonzero(mask > .15)
    if len(ys) < 40:
        return None
    h, w = mask.shape
    H, W = shape[:2]
    y0, y1 = max(0, ys.min() / h - pad), min(1, ys.max() / h + pad)
    x0, x1 = max(0, xs.min() / w - pad), min(1, xs.max() / w + pad)
    return np.s_[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)], np.s_[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]


def apply_hair(img, a, s, cache=None):
    """Hair colour, shine, flyaway cleanup and parting fill, on the hair's bounding box."""
    if not a.faces or not any(s[k] > 0 for k in HAIR_KEYS):
        return img
    both = _bounds(a.hair, img.shape, .06)
    if both is None:
        return img
    view, small = both
    crop = img[view].copy()
    on = lambda k: s[k] / 100
    fw = max(f.fw for f in a.faces) * img.shape[1]
    hair_s = a.hair[small]
    if s["flyaway"] > 0:
        key = ("flyaway", crop.shape)
        cache = {} if cache is None else cache
        if key not in cache:
            cache[key] = _flyaway(crop, hair_s, a.matte[small], fw) - crop
        crop = np.clip(crop + cache[key] * on("flyaway"), 0, 1)
    hair = refine(hair_s, crop, 6)
    if s["hairline"] > 0:
        crop = _fill_parting(crop, hair_s, fw, on("hairline"))
    if s["hair_tint"] > 0 or s["hair_shine"] > 0:
        L = lab(crop)
        if s["hair_tint"] > 0:
            target, m = hex_lab(s["hair_color"]), hair * on("hair_tint")
            core = hair > .7
            mean = L[..., 0][core].mean() if core.any() else L[..., 0].mean()
            weight = np.clip(.35 + L[..., 0] / 60, 0, 1.2)
            L[..., 0] += np.clip(target[0] - mean, -30, 30) * .55 * m
            L[..., 1:] += (target[1:] * weight[..., None] - L[..., 1:]) * (.85 * m)[..., None]
        if s["hair_shine"] > 0:
            band = blur(L[..., 0], .004 * fw) - mblur(L[..., 0], (hair > .5).astype(np.float32), .09 * fw)
            L[..., 0] += (np.clip(band, 0, 14) * .75 + np.clip(band, -10, 0) * .25) * hair * on("hair_shine")
        crop = rgb(L)
    img[view] = crop
    return img


def _flyaway(crop, hair, matte, fw):
    """Thin strands in a band around the hair are replaced by the background behind them."""
    k = min(1., 1400 / max(crop.shape[:2]))
    w, h = round(crop.shape[1] * k), round(crop.shape[0] * k)
    work, f = resize(crop, w, h), fw * k
    solid = (resize(hair, w, h) > .5).astype(np.uint8)
    person = resize(matte, w, h) > .5
    r = lambda x: 2 * max(1, round(x * f)) + 1
    disk = lambda x: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r(x),) * 2)
    core = cv2.morphologyEx(solid, cv2.MORPH_OPEN, disk(.03))
    band = cv2.dilate(core, disk(.16)) - cv2.dilate(core, disk(.008))
    body = cv2.morphologyEx((person & (solid == 0)).astype(np.uint8), cv2.MORPH_OPEN, disk(.05))
    band = band & (1 - cv2.dilate(body, disk(.01)))
    gray = lab(work)[..., 0]
    line = np.maximum(cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, disk(.015)),
                      cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, disk(.015)))
    m = ((line > 2.5) & (band > 0)).astype(np.float32)
    if m.sum() < 8:
        return crop
    m = resize(cv2.dilate(m, np.ones((3, 3))), crop.shape[1], crop.shape[0])
    return inpaint_crop(crop, m, .004 * fw)


def _fill_parting(crop, hair, fw, amount):
    """Blend scalp showing inside the hair and along its lower edge with nearby hair."""
    h, w = crop.shape[:2]
    m = resize(hair, w, h)
    solid = (hair > .5).astype(np.uint8)
    k = hair.shape[1] / w
    r = 2 * max(1, round(.09 * fw * k)) + 1
    closed = cv2.morphologyEx(solid, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r)))
    zone = resize(blur(closed.astype(np.float32), .012 * fw * k), w, h)
    L = lab(crop)
    core = m > .85
    if core.sum() < 50:
        return crop
    med = np.median(L[core], 0)
    spread = np.abs(L[core] - med).mean(0) + 1
    skinlike = smoothstep((L[..., 0] - med[0]) / (spread[0] * 1.5 + 4), 1., 2.4)       # brighter than the hair
    fill = mblur(L, (m > .8).astype(np.float32) * (1 - skinlike), .05 * fw)
    grain = L[..., 0] - blur(L[..., 0], .012 * fw)
    fill[..., 0] += grain * .8
    return rgb(mix(L, fill, blur(zone * skinlike, .004 * fw) * amount * .85))


def volume_warp(warp, a, s):
    """Lift the crown up and outwards; the face below the hairline does not move."""
    if s["hair_volume"] <= 0:
        return
    for f in a.faces:
        p = f.n * (a.w, a.h)
        fw, fh = f.fw * a.w, f.fh * a.w
        up = (p[10] - p[152]) / (np.linalg.norm(p[10] - p[152]) + 1e-6)
        right = np.array([-up[1], up[0]])
        c = p[168]
        box = (c[0] - 1.9 * fh, c[1] - 1.9 * fh, c[0] + 1.9 * fh, c[1] + 1.9 * fh)
        n = 72
        gx, gy = np.meshgrid(np.linspace(box[0], box[2], n), np.linspace(box[1], box[3], n))
        rel = np.stack([gx, gy], -1) - c
        v, u = rel @ up, rel @ right
        hair = cv2.remap(blur(a.hair, .05 * fw), gx.astype(np.float32), gy.astype(np.float32), cv2.INTER_LINEAR)
        lift = smoothstep(v, .35 * fh, .85 * fh) * (1 - smoothstep(v, 1.0 * fh, 1.75 * fh))
        sides = smoothstep(np.abs(u), .45 * fw, .8 * fw) * (1 - smoothstep(np.abs(u), .95 * fw, 1.5 * fw))
        sides = sides * smoothstep(v, -.2 * fh, .4 * fh) * (1 - smoothstep(v, .9 * fh, 1.6 * fh))
        near = smoothstep(blur(np.float32(hair), 3), .02, .3)
        top = np.nonzero((a.hair > .5).any(1))[0]
        room = top[0] if len(top) else 0            # do not push hair out of the frame
        amt = s["hair_volume"] / 100 * np.clip(.35 + room / (.13 * fh), 0, 1)
        d = -(up * (lift * near)[..., None] * .13 * fh + right * (np.sign(u) * sides * near)[..., None] * .06 * fw) * amt
        warp.add((box[0] / a.w, box[1] / a.h, box[2] / a.w, box[3] / a.h), d / (a.w, a.h))
