"""Clothing cleanup, matting-based backgrounds, backdrop smoothing and even lighting."""
import cv2
import numpy as np

from .common import blur, hex_rgb, inpaint_crop, lab, mblur, mix, refine, resize, rgb, smoothstep
from .imageio import load

KEYS = ("cloth_smooth", "lint", "bg_blur", "backdrop", "uniform")


def active(s):
    return s["bg_mode"] != "Original" or any(s[k] > 0 for k in KEYS)


def clothing_mask(small, matte, hair, faces):
    """Person minus face, hair, neck and anything with the colour of this person's skin."""
    h, w = matte.shape
    m = smoothstep(matte, .5, .95) * (1 - np.clip(hair * 1.6, 0, 1))
    if not faces:
        return m
    L = lab(small)
    skin_like, below = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    for f in faces:
        x0, y0, x1, y1 = f.roi((h, w))
        parse = lambda *c: resize(f.parse[list(c)].sum(0), x1 - x0, y1 - y0)
        known = parse(1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13)
        core = L[y0:y1, x0:x1][known > .9]
        if len(core) > 50:
            med = np.median(core, 0)
            d = np.hypot(L[..., 1] - med[1], L[..., 2] - med[2]) + .15 * np.abs(L[..., 0] - med[0])
            skin_like = np.maximum(skin_like, 1 - smoothstep(d, 7, 14))
        head = np.zeros((h, w), np.float32)
        head[y0:y1, x0:x1] = np.maximum(known, parse(14, 17))
        m = m * (1 - smoothstep(head, .15, .6))
        chin = f.n[152, 1] * h
        below = np.maximum(below, smoothstep(np.arange(h, dtype=np.float32)[:, None], chin, chin + .15 * f.fh * w).repeat(w, 1))
    skin_like = cv2.morphologyEx(skin_like, cv2.MORPH_OPEN, np.ones((5, 5)))
    return m * (1 - skin_like) * below


def _lint(crop, cloth, unit):
    """Mask of tiny light or dark specks on cloth."""
    g = lab(crop)[..., 0]
    r = 2 * max(1, round(.004 * unit)) + 1
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r))
    hat = np.maximum(cv2.morphologyEx(g, cv2.MORPH_TOPHAT, k), cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, k))
    inside = cloth > .7
    if not inside.any():
        return np.zeros_like(cloth)
    limit = max(7., np.percentile(hat[inside], 99.2))      # woven patterns raise the threshold
    n, lbl, st, _ = cv2.connectedComponentsWithStats(((hat > limit) & inside).astype(np.uint8))
    keep = (st[:, 4] >= 2) & (np.maximum(st[:, 2], st[:, 3]) < 2.5 * r)
    keep[0] = False
    return cv2.dilate(keep[lbl].astype(np.float32), np.ones((3, 3)))


def _clothing(img, cloth_s, s, cache, shape_key):
    ys, xs = np.nonzero(cloth_s > .3)
    if len(ys) < 100:
        return img
    h, w = img.shape[:2]
    k = w / cloth_s.shape[1]
    v = np.s_[int(ys.min() * k):int((ys.max() + 1) * k), int(xs.min() * k):int((xs.max() + 1) * k)]
    unit = max(h, w)
    crop = img[v].copy()
    cloth = resize(cloth_s, w, h)[v]
    if s["lint"] > 0:
        z = min(1., 1600 / max(crop.shape[:2]))
        cw, ch = round(crop.shape[1] * z), round(crop.shape[0] * z)
        spots = resize(_lint(resize(crop, cw, ch), resize(cloth, cw, ch), unit * z), crop.shape[1], crop.shape[0])
        if spots.max() > .05:
            cache = {} if cache is None else cache
            if cache.get("lint", (None,))[0] != shape_key or "lint" not in cache:
                cache["lint"] = shape_key, inpaint_crop(crop, spots, .0008 * unit) - crop
            crop = np.clip(crop + cache["lint"][1] * s["lint"] / 100, 0, 1)
    if s["cloth_smooth"] > 0:
        solid = (cloth > .5).astype(np.float32)
        fine, base = mblur(crop, solid, .0025 * unit), mblur(crop, solid, .022 * unit)
        band = fine - base
        keep = smoothstep(np.abs(band).max(2), .12, .3)[..., None]      # seams, buttons and prints stay
        crop = mix(crop, crop - band * (1 - keep) * .85, cloth * s["cloth_smooth"] / 100)
    img[v] = crop
    return img


def _studio(shape, color, falloff):
    """Seamless paper backdrop with a soft light pool behind the subject."""
    h, w = shape[:2]
    yy, xx = np.mgrid[0:180, 0:180].astype(np.float32) / 179
    d = np.sqrt((xx - .5) ** 2 * 1.1 + (yy - .42) ** 2)
    light = 1 + falloff * (.12 - .75 * smoothstep(d, .1, .85))
    base = np.clip(hex_rgb(color) * light[..., None], 0, 1).astype(np.float32)
    out = cv2.resize(base, (w, h), interpolation=cv2.INTER_CUBIC)
    return out + np.random.default_rng(0).normal(0, .003, (h, w, 1)).astype(np.float32)


def _cover(bg, w, h):
    k = max(w / bg.shape[1], h / bg.shape[0])
    bg = resize(bg, max(w, round(bg.shape[1] * k)), max(h, round(bg.shape[0] * k)))
    y, x = (bg.shape[0] - h) // 2, (bg.shape[1] - w) // 2
    return bg[y:y + h, x:x + w]


def _bokeh(img, inv, radius):
    """Lens-like disc blur of the background only; bright points bloom."""
    h, w = img.shape[:2]
    k = max(1., radius / 12)
    sw, sh = round(w / k), round(h / k)
    lin, m = resize(img, sw, sh) ** 2.2, resize(inv, sw, sh)
    lin = lin * (1 + 2 * smoothstep(lin.max(2), .75, 1)[..., None])
    r = max(1, round(radius / k))
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2).astype(np.float32)
    disc /= disc.sum()
    f = lambda x: cv2.filter2D(x, -1, disc, borderType=cv2.BORDER_REFLECT)
    out = (f(lin * m[..., None]) + 1e-4 * lin) / (f(m) + 1e-4)[..., None]
    return resize(np.clip(out, 0, 1) ** (1 / 2.2), w, h)


def _contact(matte_s, w, h):
    """Zone around the subject's lowest part, where ground shadows live."""
    rows = np.nonzero((matte_s > .5).any(1))[0]
    H, W = matte_s.shape
    if not len(rows) or rows[-1] > .985 * H:
        return np.zeros((h, w), np.float32)
    foot, tall = rows[-1], rows[-1] - rows[0] + 1
    part = matte_s.copy()
    part[:max(0, int(foot - .12 * tall))] = 0
    return np.clip(resize(blur(part, .05 * tall), w, h) * 5, 0, 1)


def apply(img, small, matte_s, hair_s, faces, s, cache=None, shape_key=None):
    if not active(s):
        return img
    h, w = img.shape[:2]
    if s["cloth_smooth"] > 0 or s["lint"] > 0:
        img = _clothing(img, clothing_mask(small, matte_s, hair_s(), faces), s, cache, shape_key)
    if s["uniform"] > 0:
        L = lab(img)
        solid = resize((matte_s > .5).astype(np.float32), w, h)
        low = mblur(L[..., 0], solid, .1 * max(h, w))
        inside = solid > .5
        if inside.any():
            L[..., 0] += np.clip(low[inside].mean() - low, -14, 14) * solid * .7 * s["uniform"] / 100
        img = rgb(L)
    mode = s["bg_mode"] if s["bg_mode"] != "Image" or s["bg_image"] else "Original"
    if mode == "Original" and s["bg_blur"] <= 0 and s["backdrop"] <= 0:
        return img

    alpha = refine(matte_s, img, 6, 5e-4)
    alpha = smoothstep(alpha, .04, .96)
    inv = 1 - alpha
    clean = (blur(alpha, .004 * w) < .02).astype(np.float32)       # surely background
    if s["backdrop"] > 0 and mode == "Original":
        flat = mblur(img, clean, .045 * max(h, w))
        dither = np.random.default_rng(1).normal(0, .0035, (h, w, 1)).astype(np.float32)
        contact = _contact(matte_s, w, h) * smoothstep(flat.mean(2) - mblur(img, clean, .006 * w).mean(2), .01, .05)
        img = mix(img, flat + dither, inv * (1 - contact) * s["backdrop"] / 100)
    if mode == "Original" and s["bg_blur"] <= 0:
        return np.clip(img, 0, 1)
    if mode == "Studio backdrop":
        bg = _studio(img.shape, s["bg_color"], s["bg_falloff"] / 100)
    elif mode == "Image":
        bg = _cover(load(s["bg_image"])[0], w, h)
    else:
        bg = img
    if s["bg_blur"] > 0:
        bg = _bokeh(bg, clean if mode == "Original" else np.ones((h, w), np.float32),
                    s["bg_blur"] / 100 * .022 * max(h, w) + 1)
    if mode != "Original" and s["bg_shadow"] > 0:
        g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
        near, wide = mblur(g, clean, .006 * w), mblur(g, clean, .12 * max(h, w))
        shade = np.clip(near / (wide + .02), .35, 1)
        bg = bg * (1 - (1 - shade) * _contact(matte_s, w, h) * s["bg_shadow"] / 100)[..., None]
    # Remove the old background's colour from semi-transparent edge pixels.
    solid = (alpha > .95).astype(np.float32)
    edge = smoothstep(inv, .02, .3) * smoothstep(blur(solid, .004 * w), .01, .1)
    fg = mix(img, mblur(img, solid, .004 * w), edge * .8)
    return np.clip(fg * alpha[..., None] + bg * inv[..., None], 0, 1)
