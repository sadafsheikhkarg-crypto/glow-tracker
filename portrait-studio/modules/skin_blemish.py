"""Skin retouching on one face patch: healing, frequency separation, light and colour."""
import cv2
import numpy as np

from .common import (EYE_L, EYE_R, _nchw, blur, ellipse, lab, lama_fill, mblur, mix, poly, resize, rgb, session, smoothstep,
                     soft_edge)

WORK = 640      # detection runs at this patch size, so results match between preview and export


def _work(p):
    k = WORK / max(p.shape)
    w, h = max(1, round(p.shape[1] * k)), max(1, round(p.shape[0] * k))
    return resize(p.img, w, h), resize(p.skin(neck=True), w, h), p.fw * k


def _components(score, skin, fw, limit, lo=.006, hi=.075):
    """Keep compact spots of plausible size; drop lines, large areas and noise.

    A strong peak starts a spot, which then grows to 45 % of that peak's own strength."""
    inside = np.where(skin > .6, score, -99).astype(np.float32)
    n, lbl, st, _ = cv2.connectedComponentsWithStats((inside > limit).astype(np.uint8))
    out, r = np.zeros(score.shape, np.float32), int(np.ceil(hi * fw))
    for i in range(1, min(n, 500)):
        x, y, w, h = st[i, :4]
        if max(w, h) > 2 * r:
            continue
        v = np.s_[max(0, y - r):y + h + r, max(0, x - r):x + w + r]
        local = np.where(lbl[v] == i, inside[v], -99)
        top = np.unravel_index(local.argmax(), local.shape)
        _, grown = cv2.connectedComponents((inside[v] > .45 * local[top]).astype(np.uint8))
        spot = grown == grown[top]
        ys, xs = np.nonzero(spot)
        w, h, area = np.ptp(xs) + 1, np.ptp(ys) + 1, len(xs)
        if (max(w, h) <= hi * fw and area >= max(2, (lo * fw) ** 2) and max(w, h) <= 2.8 * min(w, h)
                and area > .35 * w * h):
            out[v][spot] = 1
    return out


def blemish_masks(p):
    """(acne, freckles) masks from multi-scale redness and darkness in LAB."""
    img, skin, fw = _work(p)
    L = lab(img)
    red, dark, brown = (np.full(skin.shape, -99, np.float32) for _ in range(3))
    for s in (.006, .011, .018, .026):
        s *= fw
        d = mblur(L, (skin > .5).astype(np.float32), 2.6 * s) - blur(L, s)
        red, dark, brown = np.maximum(red, -d[..., 1]), np.maximum(dark, d[..., 0]), np.maximum(brown, -d[..., 2])
    inside = skin > .6
    if inside.sum() < 50:
        z = np.zeros(p.shape, np.float32)
        return z, z
    unit = lambda x: (x - np.median(x[inside])) / (1.48 * np.median(np.abs(x[inside] - np.median(x[inside]))) + .35)
    r, d, b = unit(red), unit(dark), unit(brown)
    acne = _components(np.maximum.reduce([r, .55 * r + .55 * d, .75 * d]), skin, fw, 3.0)
    freckle = _components(.6 * d + .6 * b, skin, fw, 2.4, hi=.035)
    grow = lambda m: cv2.dilate(m, cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (2 * max(1, round(.008 * fw)) + 1,) * 2))
    return tuple(resize(grow(m), p.shape[1], p.shape[0]) for m in (acne, freckle))


def _heal(p):
    """One LaMa pass for all marked areas: (view, healed minus original, mask per slider).

    Strengths can then change without running the model again."""
    acne, freckles = blemish_masks(p)
    masks = {"acne": acne, "freckles": freckles, "wrinkles": wrinkle_mask(p)}
    union = (np.maximum.reduce(list(masks.values())) > .05).astype(np.float32)
    if not union.any():
        return None
    ys, xs = np.nonzero(union)
    pad = int(.25 * p.fw)
    v = np.s_[max(0, ys.min() - pad):ys.max() + pad, max(0, xs.min() - pad):xs.max() + pad]
    delta = lama_fill(p.img[v], union[v]) - p.img[v]
    return v, delta, {k: soft_edge((m[v] > .05).astype(np.float32), .006 * p.fw) for k, m in masks.items()}


def wrinkle_mask(p):
    img, skin, fw = _work(p)
    gray = lab(img)[..., 0]
    hat = np.zeros_like(gray)
    for s in (.02, .035):
        k = 2 * max(1, round(s * fw)) + 1
        hat = np.maximum(hat, cv2.morphologyEx(blur(gray, .5), cv2.MORPH_BLACKHAT,
                                               cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))))
    kx, ky = img.shape[1] / p.shape[1], img.shape[0] / p.shape[0]
    pts = p.pts * (kx, ky)
    zone = np.zeros(gray.shape, np.float32)
    for ids in ([54, 103, 67, 109, 10, 338, 297, 332, 284, 293, 334, 296, 336, 9, 107, 66, 105, 63],      # forehead
                [226, 31, 228, 229, 230, 231, 232, 121, 120, 119, 118, 117, 111, 143, 156],               # under eye
                [446, 261, 448, 449, 450, 451, 452, 350, 349, 348, 347, 346, 340, 372, 383],
                [129, 203, 206, 216, 212, 214, 207, 205, 36, 142], [358, 423, 426, 436, 432, 434, 427, 425, 266, 371],
                [130, 226, 143, 34, 227, 116, 111, 35, 31], [359, 446, 372, 264, 447, 345, 340, 265, 261]):
        zone = np.maximum(zone, poly(cv2.convexHull(np.float32(pts[ids]))[:, 0], gray.shape, .01 * fw))
    m = (hat > 3.2) & (zone * skin > .4)
    n, lbl, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8))
    keep = np.maximum(st[:, 2], st[:, 3]) > .05 * fw
    keep[0] = False
    out = cv2.dilate(keep[lbl].astype(np.float32), np.ones((3, 3)))
    return resize(out, p.shape[1], p.shape[0])


TEMPLATE = np.float32([[192.98, 239.95], [318.90, 240.19], [256.63, 314.02], [201.26, 371.41], [313.09, 371.15]])


def _restore(p):
    """GFPGAN correction, added to the native pixels so real skin texture stays."""
    m, _ = cv2.estimateAffinePartial2D(np.float32(p.pts[[468, 473, 4, 61, 291]]), TEMPLATE, method=cv2.LMEDS)
    if m is None:
        return None
    k = np.hypot(m[0, 0], m[1, 0])
    face = cv2.warpAffine(blur(p.img, max(0, .45 / k - .45)), m, (512, 512), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT)
    s = session("gfpgan.onnx")
    feed = {s.get_inputs()[0].name: _nchw(face, (.5,) * 3, (.5,) * 3)}
    for extra in s.get_inputs()[1:]:
        feed[extra.name] = np.array([1.], np.float64 if "double" in extra.type else np.float32)
    out = np.clip(s.run(None, feed)[0][0].transpose(1, 2, 0) / 2 + .5, 0, 1).astype(np.float32)
    edge = np.zeros((512, 512), np.float32)
    edge[40:-40, 40:-40] = 1
    delta = (out - face) * blur(edge, 14)[..., None]
    delta = cv2.warpAffine(delta, m, (p.shape[1], p.shape[0]), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    inside = p.region(1, 2, 3, 4, 5, 6, 10, 11, 12, 13)            # leave hair, scarves and clothes alone
    return delta * blur(inside, .01 * p.fw)[..., None]


def _sculpt(p):
    """Signed light map: positive on facial high points, negative in the hollows."""
    fw, pts, m = p.fw, p.pts, np.zeros(p.shape, np.float32)
    for i, r, a in ((151, (.2, .1), .8), (6, (.035, .1), .8), (4, (.035, .04), .6), (50, (.1, .06), .8),
                    (280, (.1, .06), .8), (199, (.07, .045), .6)):
        m += a * ellipse(pts[i], (r[0] * fw, r[1] * fw), p.shape)
    for ids, a in (([227, 123, 147, 213, 215, 177], .9), ([447, 352, 376, 433, 435, 401], .9),
                   ([172, 136, 150, 149, 170, 169, 135, 138], .7), ([397, 365, 379, 378, 395, 394, 364, 367], .7),
                   ([21, 54, 68, 71], .6), ([251, 284, 298, 301], .6)):
        m -= a * p.poly(ids, .035)
    return m


def apply(p, s, cache=None):
    on = lambda k: s[k] / 100
    cache = {} if cache is None else cache

    def layer(name, make):
        key = ("skin", p.index, name, p.shape)
        if key not in cache:
            cache[key] = make()
        return cache[key]

    # Healing layers all start from the original patch and are additive.
    source, out = p.img, p.img.copy()
    if any(s[k] > 0 for k in ("acne", "freckles", "wrinkles")):
        got = layer("heal", lambda: _heal(p))
        if got:
            v, delta, masks = got
            out[v] += delta * np.maximum.reduce([masks[k] * on(k) for k in masks])[..., None]
    if s["restore"] > 0:
        delta = layer("restore", lambda: _restore(p))
        if delta is not None:
            out += delta * on("restore")
    img = np.clip(out, 0, 1) if out is not source else source

    tonal = ("dark_circles", "smooth_low", "smooth_high", "dodge_burn", "sculpt", "finish_amount", "tone_unify",
             "radiance", "rosy")
    if any(s[k] > 0 for k in tonal):
        skin, fw = p.skin(), p.fw
        solid = (skin > .5).astype(np.float32)
        if s["dark_circles"] > 0:
            L = lab(img)
            low = mblur(L, solid, .03 * fw)
            for eye, cheek, ids in ((EYE_L, 50, [226, 31, 228, 229, 230, 231, 232, 233, 244, 112, 26, 22, 23, 24, 110, 25]),
                                    (EYE_R, 280, [446, 261, 448, 449, 450, 451, 452, 453, 464, 341, 256, 252, 253, 254, 339, 255])):
                zone = p.poly(ids, .018) * skin
                x, y = np.clip(p.pts[cheek].astype(int), 0, (p.shape[1] - 1, p.shape[0] - 1))
                gap = low[y, x] - low
                gap[..., 0] = np.clip(gap[..., 0], 0, 22)
                L += gap * (zone * on("dark_circles") * .75)[..., None]
            img = rgb(L)
        if s["smooth_low"] > 0 or s["smooth_high"] > 0:
            fine = mblur(img, solid, .005 * fw)
            base = mblur(img, solid, .028 * fw)
            new = base + (fine - base) * (1 - .8 * on("smooth_low")) + (img - fine) * (1 - .75 * on("smooth_high"))
            img = mix(img, new, skin)
        L = lab(img)
        if s["dodge_burn"] > 0:
            band = mblur(L[..., 0], solid, .012 * fw) - mblur(L[..., 0], solid, .06 * fw)
            L[..., 0] -= np.clip(band, -9, 9) * skin * on("dodge_burn") * .85
        if s["sculpt"] > 0:
            L[..., 0] += _sculpt(p) * skin * on("sculpt") * 9
        if s["finish_amount"] > 0:
            a = on("finish_amount") * skin
            low = mblur(L[..., 0], solid, .07 * fw)
            spec = np.maximum(L[..., 0] - low - 1.5, 0) * smoothstep(L[..., 0], 45, 75)
            if s["finish"] == "Matte":
                L[..., 0] -= .7 * spec * a
            elif s["finish"] == "Satin":
                L[..., 0] += (.55 * blur(spec, .012 * fw) - .6 * spec) * a
            else:
                glow = np.maximum(_sculpt(p), 0)
                L[..., 0] += (.35 * np.minimum(spec, 14) + 5 * glow) * a
        if s["tone_unify"] > 0 and (skin > .7).any():
            target = np.median(L[skin > .7][:, 1:], 0)
            low = mblur(L[..., 1:], solid, .03 * fw)
            L[..., 1:] += (target - low) * (skin * on("tone_unify") * .75)[..., None]
        if s["radiance"] > 0:
            x = np.clip(L[..., 0] / 100, 0, 1)
            L[..., 0] += 38 * x * (1 - x) * skin * on("radiance")
        if s["rosy"] > 0:
            cheeks = sum(ellipse(p.pts[i], .16 * fw, p.shape) for i in (50, 280))
            L[..., 1] += (3 + 5 * np.minimum(cheeks, 1)) * skin * on("rosy")
        img = rgb(L)
    p.img = img
