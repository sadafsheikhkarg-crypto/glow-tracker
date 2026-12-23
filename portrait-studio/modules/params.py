"""Single source of truth for every control: the UI, presets and tests are built from it."""
from collections import namedtuple

Param = namedtuple("Param", "key label lo hi default tab group scope kind", defaults=("slider",))
F, G = "face", "global"          # "face" parameters can be overridden per detected face
HSL_BANDS = ["Orange", "Red", "Yellow", "Green", "Blue", "Purple"]
PARAMS = []


def _add(tab, group, scope, *rows):
    for key, label, lo, hi, default, *kind in rows:
        PARAMS.append(Param(key, label, lo, hi, default, tab, group, scope, *kind))


def _choice(key, label, options):
    return key, label, options, None, options[0], "choice"


def _color(key, label, value):
    return key, label, None, None, value, "color"


_add("Skin", "Blemishes & healing", F,
     ("acne", "Fade Acne / Blemishes", 0, 100, 0), ("freckles", "Fade Freckles", 0, 100, 0),
     ("dark_circles", "Dark Circles", 0, 100, 0), ("wrinkles", "Wrinkles", 0, 100, 0),
     ("restore", "AI Face Restore (GFPGAN)", 0, 100, 0))
_add("Skin", "Texture & light", F,
     ("smooth_low", "Smooth Tone (Low)", 0, 100, 0), ("smooth_high", "Soften Texture (High)", 0, 100, 0),
     ("dodge_burn", "Micro Dodge & Burn", 0, 100, 0), ("sculpt", "Sculpt Contour", 0, 100, 0),
     _choice("finish", "Skin Finish", ["Matte", "Satin", "Dewy"]), ("finish_amount", "Finish Amount", 0, 100, 0))
_add("Skin", "Skin colour", F,
     ("tone_unify", "Unify Skin Tone", 0, 100, 0), ("radiance", "Radiance", 0, 100, 0),
     ("rosy", "Rosy Complexion", 0, 100, 0))
_add("Face & Body", "Face shape", F,
     ("face_width", "Face Slim", -100, 100, 0), ("v_shape", "V-Shape Jawline", 0, 100, 0),
     ("chin", "Chin Length", -100, 100, 0), ("nose", "Nose Slim", -100, 100, 0),
     ("eyes", "Eye Size", -100, 100, 0), ("brows", "Eyebrow Lift", -100, 100, 0),
     ("lips", "Lip Plump", 0, 100, 0), ("smile", "Smile Lift", 0, 100, 0),
     ("double_chin", "Double Chin Removal", 0, 100, 0))
_add("Face & Body", "Body & posture (largest person)", G,
     ("waist", "Waist Slim", 0, 100, 0), ("arms", "Arm Slim", 0, 100, 0),
     ("shoulders", "Shoulder Narrow", 0, 100, 0), ("head", "Head Size", -50, 50, 0),
     ("neck", "Neck Elongate", 0, 100, 0), ("legs", "Leg Lengthen / Height", 0, 100, 0))
_add("Eyes, Teeth & Hair", "Eyes", F,
     ("iris", "Iris Brightness", 0, 100, 0), ("sclera", "Red Vein Removal", 0, 100, 0),
     ("catchlight", "Catchlights", 0, 100, 0), ("glare", "Glasses Glare Removal", 0, 100, 0))
_add("Eyes, Teeth & Hair", "Teeth", F,
     ("teeth_white", "Teeth Whitening", 0, 100, 0), ("teeth_bright", "Teeth Brightness", 0, 100, 0))
_add("Eyes, Teeth & Hair", "Hair", G,
     _color("hair_color", "Hair Color", "#5a3320"), ("hair_tint", "Hair Color Amount", 0, 100, 0),
     ("hair_shine", "Hair Shine", 0, 100, 0), ("flyaway", "Flyaway Cleanup", 0, 100, 0),
     ("hair_volume", "Hair Volume (Crown Lift)", 0, 100, 0),
     ("hairline", "Hairline / Parting Fill", 0, 100, 0))
MAKEUP = [("foundation", "Foundation", "#e0b698"), ("contour", "Contour", "#8c5f48"),
          ("blush", "Blush", "#e0787c"), ("brow", "Eyebrows", "#3c2a20"),
          ("shadow", "Eyeshadow", "#8a5a66"), ("liner", "Eyeliner", "#1a1210"),
          ("lipstick", "Lipstick", "#b0303c")]
for _k, _l, _c in MAKEUP:
    _add("Makeup", _l, F, (f"mk_{_k}", f"{_l} Intensity", 0, 100, 0), _color(f"mk_{_k}_color", f"{_l} Color", _c))
_add("Clothing & Background", "Clothing", G,
     ("cloth_smooth", "Clothing Wrinkles", 0, 100, 0), ("lint", "Lint Removal", 0, 100, 0))
_add("Clothing & Background", "Background", G,
     _choice("bg_mode", "Background", ["Original", "Studio backdrop", "Image"]),
     _color("bg_color", "Backdrop Color", "#c9c9cc"), ("bg_falloff", "Backdrop Light Falloff", 0, 100, 35),
     ("bg_image", "Background Image", None, None, "", "file"),
     ("bg_shadow", "Preserve Shadows", 0, 100, 50), ("bg_blur", "Background Blur / Bokeh", 0, 100, 0),
     ("backdrop", "Studio Backdrop Smooth / De-band", 0, 100, 0),
     ("uniform", "Lighting Uniformity", 0, 100, 0))
_add("Color", "Basic tone", G,
     ("exposure", "Exposure", -100, 100, 0), ("contrast", "Contrast", -100, 100, 0),
     ("highlights", "Highlights", -100, 100, 0), ("shadows", "Shadows", -100, 100, 0),
     ("whites", "Whites", -100, 100, 0), ("blacks", "Blacks", -100, 100, 0))
_add("Color", "Color", G,
     ("temperature", "Temperature (Cool / Warm)", -100, 100, 0), ("tint", "Tint (Green / Magenta)", -100, 100, 0),
     ("vibrance", "Vibrance", -100, 100, 0), ("saturation", "Saturation", -100, 100, 0),
     ("dehaze", "Dehaze", 0, 100, 0), ("denoise", "Denoise", 0, 100, 0))
for _b in HSL_BANDS:
    _name = "Skin / Orange" if _b == "Orange" else _b
    _add("Color", f"HSL: {_name}", G, *[(f"hsl_{_b.lower()}_{c}", f"{_name} {n}", -100, 100, 0)
         for c, n in (("h", "Hue"), ("s", "Saturation"), ("l", "Luminance"))])
_add("Color", "LUT & reference match", G,
     ("lut", "3D LUT", None, None, "None", "lut"), ("lut_amount", "LUT Intensity", 0, 100, 100),
     ("ref_image", "Reference Image", None, None, "", "file"),
     _choice("ref_method", "Match Method", ["Optimal transport", "Reinhard LAB"]),
     ("ref_amount", "Match Amount", 0, 100, 0))

BY_KEY = {p.key: p for p in PARAMS}
DEFAULTS = {p.key: p.default for p in PARAMS}


def clean(values, scope=None):
    """Validate untrusted values (e.g. a preset file): unknown keys dropped, numbers clamped."""
    out = {}
    for k, v in (values or {}).items():
        p = BY_KEY.get(k)
        if p is None or (scope and p.scope != scope):
            continue
        if p.kind == "slider":
            try:
                v = min(p.hi, max(p.lo, float(v)))
            except (TypeError, ValueError):
                continue
            if v != v:
                continue
        elif p.kind == "choice" and v not in p.lo:
            continue
        elif p.kind == "color":
            v = str(v)
            if len(v) != 7 or v[0] != "#" or any(c not in "0123456789abcdefABCDEF" for c in v[1:]):
                continue
        else:
            v = str(v or p.default)
        out[k] = v
    return out


def new_state():
    return {"version": 1, "global": dict(DEFAULTS), "faces": {}, "source": ""}


def clean_state(raw):
    state = new_state()
    if isinstance(raw, dict):
        state["global"].update(clean(raw.get("global")))
        faces = raw.get("faces") if isinstance(raw.get("faces"), dict) else {}
        state["faces"] = {str(int(i)): clean(v, F) for i, v in faces.items() if str(i).isdigit()}
        state["source"] = str(raw.get("source") or "")
    return state


def for_photo(state, path):
    """Individual face edits belong to one photo; every other photo gets the global edit."""
    return state if state["source"] == str(path) else {**state, "faces": {}}


def for_face(state, index):
    return {**DEFAULTS, **state["global"], **state["faces"].get(str(index), {})}
