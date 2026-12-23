"""Applies a complete edit state to an image. Preview and export both call `render`."""
import numpy as np

from . import clothing_bg, color_grading, eyes_teeth_hair, face_body_reshape, makeup, skin_blemish
from .common import Patch, Warp
from .params import DEFAULTS, MAKEUP, for_face

FACE_WORK = ("acne", "freckles", "dark_circles", "wrinkles", "restore", "smooth_low", "smooth_high", "dodge_burn",
             "sculpt", "finish_amount", "tone_unify", "radiance", "rosy", "iris", "sclera", "catchlight", "glare",
             "teeth_white", "teeth_bright", "double_chin") + tuple(f"mk_{k}" for k, _, _ in MAKEUP)


def render(img, a, state, cache=None):
    """`cache` keeps the expensive healed layers between slider moves (preview only)."""
    out = np.array(img, np.float32)
    s = {**DEFAULTS, **state["global"]}
    for i, face in enumerate(a.faces):
        fs = for_face(state, i)
        if any(fs[k] > 0 for k in FACE_WORK):
            p = Patch(out, face, i)
            if min(p.shape) < 16:
                continue
            skin_blemish.apply(p, fs, cache)
            face_body_reshape.soften_under_chin(p, fs)
            eyes_teeth_hair.apply(p, fs, {} if cache is None else cache)
            makeup.apply(p, fs)
            p.paste(out)
    out = eyes_teeth_hair.apply_hair(out, a, s, cache)

    warp = Warp()
    for i, face in enumerate(a.faces):
        face_body_reshape.face_warp(warp, face, i, for_face(state, i), a.w, a.h)
    face_body_reshape.body_warp(warp, a, s)
    eyes_teeth_hair.volume_warp(warp, a, s)
    out = warp.apply(out)
    if clothing_bg.active(s):       # masks follow the reshaped silhouette
        out = clothing_bg.apply(out, warp.apply(a.small, True), warp.apply(a.matte, True),
                                lambda: warp.apply(a.hair, True), a.faces, s, cache,
                                tuple(g.tobytes() for _, g in warp.grids))
    return np.clip(color_grading.apply(out, s), 0, 1)
