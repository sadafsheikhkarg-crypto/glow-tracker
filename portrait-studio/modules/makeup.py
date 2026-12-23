"""Region-masked digital makeup on one face patch."""
import numpy as np

from .common import (BROW_L, BROW_R, EYE_L, EYE_R, INNER_LIPS, LIPS, ellipse, hex_lab, lab, mblur, mix, poly, rgb,
                     smoothstep)
from .params import MAKEUP

LID_L = [33, 246, 161, 160, 159, 158, 157, 173, 133, 243, 190, 56, 28, 27, 29, 30, 247, 130]
LID_R = [263, 466, 388, 387, 386, 385, 384, 398, 362, 463, 414, 286, 258, 257, 259, 260, 467, 359]


def _liner(p):
    """Tapered line along the upper lashes with a short outer wing."""
    m = np.zeros(p.shape, np.float32)
    for eye in (EYE_L, EYE_R):
        top = p.pts[eye[:9]]
        out = top[0] - top[8]
        tip = top[0] + out * .12 + p.up * np.linalg.norm(out) * .08
        t = np.linspace(1, .25, 9)[:, None]
        upper = top + p.up * .02 * p.fw * t
        m = np.maximum(m, poly(np.vstack([tip, upper, top[::-1] - p.up * .003 * p.fw]), p.shape, .0025 * p.fw))
    return m


def apply(p, s):
    active = [k for k, _, _ in MAKEUP if s[f"mk_{k}"] > 0]
    if not active:
        return
    fw, L = p.fw, lab(p.img)
    skin = p.skin(neck=False)

    def tint(mask, key, color, light, keep=1.):
        """Move colour towards the target; `light` controls how far lightness follows."""
        t, m = hex_lab(s[f"mk_{key}_color"]), np.clip(mask, 0, 1) * s[f"mk_{key}"] / 100
        ref = np.median(L[..., 0][mask > .5]) if (mask > .5).any() else 50
        L[..., 1:] = mix(L[..., 1:], t[1:] * keep, m * color)
        L[..., 0] += (t[0] - ref) * light * m

    if "foundation" in active:
        even = mblur(L, (skin > .5).astype(np.float32), .02 * fw)
        m = skin * s["mk_foundation"] / 100
        L = mix(L, even + (L - even) * .6, m * .6)
        tint(skin, "foundation", .45, .2)
    if "contour" in active:
        m = sum(p.poly(i, .035) for i in ([227, 123, 147, 213, 215, 177], [447, 352, 376, 433, 435, 401],
                                          [172, 136, 150, 149, 170, 169], [397, 365, 379, 378, 395, 394]))
        tint(m * skin, "contour", .4, .3)
    if "blush" in active:
        m = sum(ellipse(p.pts[a] * .6 + p.pts[b] * .4, (.15 * fw, .1 * fw), p.shape) for a, b in ((50, 117), (280, 346)))
        tint(m * skin, "blush", .5, .08)
    if "brow" in active:
        m = np.maximum(p.region(2, 3), np.maximum(p.poly(BROW_L, .008), p.poly(BROW_R, .008)) * .5)
        before = L[..., 0].copy()
        tint(m, "brow", .5, .45)
        L[..., 0] = np.minimum(L[..., 0], before)               # brows are only ever darkened
    if "shadow" in active:
        for lid, eye in ((LID_L, EYE_L), (LID_R, EYE_R)):
            q = p.pts[lid].copy()
            q[9:] += p.up * .012 * fw
            tint(poly(q, p.shape, .012 * fw) * (1 - p.poly(eye, .002)), "shadow", .65, .35)
    if "liner" in active:
        m = _liner(p) * s["mk_liner"] / 100
        L = mix(L, hex_lab(s["mk_liner_color"]), m * .9)
    if "lipstick" in active:
        lips = np.clip(p.poly(LIPS, .005) - p.poly(INNER_LIPS, .003), 0, 1)
        shine = smoothstep(L[..., 0], 78, 95)
        tint(lips * (1 - .5 * shine), "lipstick", .85, .55)
    p.img = rgb(L)
