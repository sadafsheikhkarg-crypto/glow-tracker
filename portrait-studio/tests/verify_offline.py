#!/usr/bin/env python3
"""Offline verification: every control and workflow, with the network blocked by the OS.

    .venv/bin/python tests/verify_offline.py

On macOS the tests run inside a sandbox that denies all non-local connections, so any
network call by Python or by native code fails. Three independent groups run in parallel.
The people in tests/samples are AI-generated.
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "tests" / "samples"
sys.path.insert(0, str(ROOT))
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  ' + str(detail) if detail else ''}", flush=True)


def setup():
    global np, cv2, params, render, Analysis, imageio, common
    try:
        socket.create_connection(("1.1.1.1", 443), 3).close()
        check("network is blocked", False, "a connection succeeded")
    except OSError as e:
        check("network is blocked", True, type(e).__name__)
    import cv2
    import numpy as np
    from modules import common, imageio, params
    from modules.common import Analysis
    from modules.pipeline import render


def state(faces=None, **values):
    s = params.new_state()
    s["global"].update(values)
    s["faces"] = faces or {}
    return s


def try_param(p, img, a, cache, extra=None):
    for v in ([p.lo, p.hi] if p.lo < 0 else [p.hi]):
        t = time.time()
        out = render(img, a, state(**{**(extra or {}), p.key: v}), cache)
        change = np.abs(out - img).max()
        ok = out.shape == img.shape and np.isfinite(out).all() and out.min() >= 0 and out.max() <= 1 and change > .004
        check(f"{p.tab}: {p.label} = {v}", bool(ok), f"max change {change:.3f}, {time.time() - t:.1f} s")


def faces_group():
    laugh, _ = imageio.load(SAMPLES / "laugh.jpg")
    studio, _ = imageio.load(SAMPLES / "studio.jpg")
    a, b = Analysis(laugh), Analysis(studio)
    check("one face found in each portrait", (len(a.faces), len(b.faces)) == (1, 1))
    check("neutral settings change nothing", np.array_equal(render(laugh, a, state()), laugh))
    ca, cb = {}, {}
    for p in params.PARAMS:
        if p.scope == params.F and p.kind == "slider" and p.key not in ("glare", "freckles"):
            wide_eyes = p.key in ("iris", "sclera", "catchlight")
            try_param(p, *((studio, b, cb) if wide_eyes else (laugh, a, ca)))
    for finish in ("Satin", "Dewy"):
        out = render(laugh, a, state(finish=finish, finish_amount=100))
        check(f"Skin finish {finish}", np.abs(out - laugh).max() > .004)

    # A painted pimple must fade in proportion to the slider and leave the rest alone.
    f = b.faces[0]
    h, w = studio.shape[:2]
    x, y = (f.n[205] * (w, h)).astype(int)
    spot = np.zeros((h, w), np.float32)
    cv2.circle(spot, (int(x), int(y)), max(3, int(.018 * f.fw * w)), 1, -1)
    spot = cv2.GaussianBlur(spot, (0, 0), 1)
    pimple = common.mix(studio, np.float32([.72, .25, .22]), spot * .8)
    ap, cache = Analysis(pimple), {}
    red = lambda im: float((common.lab(im)[..., 1] * spot).sum() / spot.sum())
    base, r0, r50, r100 = red(studio), red(pimple), *(red(render(pimple, ap, state(acne=v), cache)) for v in (50, 100))
    check("Fade Acne removes a red spot at 100 %", r100 < base + .25 * (r0 - base), f"a* {r0:.0f} → {r100:.0f}, skin {base:.0f}")
    check("Fade Acne is proportional at 50 %", r100 + 1 < r50 < r0 - 1, f"a* {r50:.0f}")

    dots = np.zeros((h, w), np.float32)
    for i in (50, 101, 118, 36, 205, 280, 330, 347):
        cv2.circle(dots, tuple(int(v) for v in f.n[i] * (w, h)), 2, 1, -1)
    dots = cv2.GaussianBlur(dots, (0, 0), .8)
    dotted = common.mix(studio, studio * np.float32([.62, .5, .42]), dots)
    light = lambda im: float((common.lab(im)[..., 0] * dots).sum() / dots.sum())
    out = render(dotted, Analysis(dotted), state(freckles=100))
    check("Fade Freckles lightens small brown dots", light(out) - light(dotted) > .5 * (light(studio) - light(dotted)),
          f"L {light(dotted):.0f} → {light(out):.0f}, skin {light(studio):.0f}")

    from modules.eyes_teeth_hair import teeth_mask
    p = common.Patch(laugh, a.faces[0], 0)
    m = teeth_mask(p, common.lab(p.img)) > .5
    q = common.Patch(render(laugh, a, state(teeth_white=100, teeth_bright=100)), a.faces[0], 0)
    d = (common.lab(q.img) - common.lab(p.img))[m].mean(0)
    check("teeth get less yellow and brighter", m.sum() > 100 and d[2] < -1 and d[0] > 1, f"L {d[0]:+.1f}, b* {d[2]:+.1f}")

    glasses, _ = imageio.load(SAMPLES / "glasses.jpg")
    g = Analysis(glasses).faces[0]
    h, w = glasses.shape[:2]
    c = g.n[[230, 119]].mean(0) * (w, h)
    glare = np.zeros((h, w), np.float32)
    cv2.ellipse(glare, (int(c[0]), int(c[1])), (int(.07 * g.fw * w), int(.025 * g.fw * w)), -20, 0, 360, 1, -1)
    glare = cv2.GaussianBlur(glare, (0, 0), 1)
    shiny = common.mix(glasses, np.float32([.97, .98, 1]), glare * .95)
    out = render(shiny, Analysis(shiny), state(glare=100))
    lum = lambda im: float((common.lab(im)[..., 0] * glare).sum() / glare.sum())
    check("Glasses Glare Removal heals a reflection", lum(shiny) - lum(out) > .6 * (lum(shiny) - lum(glasses)),
          f"L {lum(shiny):.0f} → {lum(out):.0f}, clean {lum(glasses):.0f}")

    pair = np.hstack([laugh, studio])
    two = Analysis(pair)
    check("two faces found in a group photo", len(two.faces) == 2)
    # Full-body framing: faces are only a few percent of the picture.
    far = np.full((2400, 1600, 3), .8, np.float32)
    for im, x in ((laugh, 350), (studio, 800)):
        far[500:850, x:x + 350] = common.resize(im, 350, 350)
    distant = Analysis(far)
    check("small, distant faces are found", len(distant.faces) == 2, len(distant.faces))
    out = render(far, distant, state(radiance=100))
    check("skin sliders work on distant faces", all(np.abs(out - far)[500:850, x:x + 350].max() > .05 for x in (350, 800)))
    out = render(pair, two, state(faces={"1": {"mk_lipstick": 100}}))
    d = np.abs(out - pair).max(2)
    check("individual edit touches only face 2", d[:, :w].max() < .004 and d[:, w:].max() > .05,
          f"face 1 {d[:, :w].max():.4f}, face 2 {d[:, w:].max():.2f}")


def figure():
    """Drawn figure with known joints, in front of a vertical-stripe wall."""
    h, w = 1200, 900
    img = np.full((h, w, 3), .75, np.float32)
    img[:, ::60] = .3
    m = np.zeros((h, w), np.uint8)
    J = {0: (450, 215), 7: (480, 210), 8: (420, 210), 11: (540, 340), 12: (360, 340), 13: (610, 480), 14: (290, 480),
         15: (650, 610), 16: (250, 610), 23: (505, 640), 24: (395, 640), 25: (505, 860), 26: (395, 860),
         27: (505, 1070), 28: (395, 1070), 29: (505, 1085), 30: (395, 1085), 31: (520, 1095), 32: (380, 1095)}
    cv2.ellipse(m, (450, 210), (55, 75), 0, 0, 360, 1, -1)
    cv2.line(m, (450, 270), (450, 340), 1, 50)
    cv2.fillPoly(m, [np.int32([(350, 320), (550, 320), (535, 480), (540, 660), (360, 660), (365, 480)])], 1)
    for i, j, t in ((11, 13, 46), (13, 15, 40), (12, 14, 46), (14, 16, 40), (23, 25, 80), (25, 27, 56), (24, 26, 80),
                    (26, 28, 56)):
        cv2.line(m, J[i], J[j], 1, t)
    img[m > 0] = (.2, .3, .55)
    a = Analysis(img)
    pose = np.zeros((33, 3), np.float32)
    for k, (x, y) in J.items():
        pose[k] = x / w, y / h, 1
    a.faces, a._matte, a._pose = [], cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1), pose
    return img, a


def globals_group():
    studio, _ = imageio.load(SAMPLES / "studio.jpg")
    a, cache = Analysis(studio), {}
    check("person matte is plausible", .3 < a.matte.mean() < .8, f"{a.matte.mean():.2f}")
    check("pose model finds the shoulders", a.pose is not None and a.pose[11, 2] > .5)
    check("hair mask is plausible", .1 < a.hair.mean() < .5, f"{a.hair.mean():.2f}")
    special = {"lut_amount": {"lut": "Teal_Orange.cube"}, "bg_shadow": {"bg_mode": "Studio backdrop"},
               "bg_falloff": {"bg_mode": "Studio backdrop"},
               "ref_amount": {"ref_image": str(SAMPLES / "closed.jpg")}}
    rainbow = studio.copy()               # guarantees every hue for the colour mixer
    hsv = np.dstack([np.tile(np.linspace(0, 359, studio.shape[1], dtype=np.float32), (40, 1))] + [np.full((40, studio.shape[1]), v, np.float32) for v in (.6, .7)])
    rainbow[:40] = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
    body = ("waist", "arms", "shoulders", "head", "neck", "legs")
    for p in params.PARAMS:
        if p.scope == params.G and p.kind == "slider" and p.key not in body:
            try_param(p, rainbow if p.tab == "Color" else studio, a, cache, special.get(p.key))
    ref = str(SAMPLES / "closed.jpg")
    out = render(studio, a, state(ref_amount=100, ref_image=ref, ref_method="Reinhard LAB"))
    check("Reference match: Reinhard LAB", np.abs(out - studio).max() > .02)
    out = render(studio, a, state(bg_mode="Image", bg_image=ref))
    check("Background image replacement", np.abs(out - studio)[:80, :80].mean() > .1
          and np.abs(out - studio)[380:420, 330:430].mean() < .02)
    from modules.color_grading import list_luts
    for name in list_luts()[1:]:
        out = render(studio, a, state(lut=name))
        neutral = np.abs(out - studio).max() < .002
        check(f"LUT {name}", neutral == (name == "Neutral.cube"))

    img, b = figure()
    mask = lambda im: (im[..., 2] - im[..., 0]) > .2
    width = lambda im, y, x0=350, x1=560: int(mask(im)[y, x0:x1].sum())
    rows = lambda im: np.nonzero(mask(im).any(1))[0]
    r = lambda **k: render(img, b, state(**k))
    base = mask(img)
    out = r(waist=100)
    check("Waist Slim narrows the waist", width(out, 540) < .92 * width(img, 540), f"{width(img, 540)} → {width(out, 540)} px")
    far = np.abs(out - img)[:, :150].max()
    check("Waist Slim keeps the distant background still", far < .02, f"{far:.3f}")
    out = r(arms=100)
    check("Arm Slim thins the arms", mask(out)[540, 560:720].sum() < .92 * base[540, 560:720].sum())
    out = r(shoulders=100)
    check("Shoulder Narrow", mask(out)[345].sum() < .97 * base[345].sum(), f"{base[345].sum()} → {mask(out)[345].sum()} px")
    head = lambda im: mask(im)[:300, 350:550].any(0).sum()
    big, small = r(head=50), r(head=-50)
    check("Head Size works both ways", head(small) < head(img) < head(big), f"{head(small)} < {head(img)} < {head(big)}")
    out = r(neck=100)
    check("Neck Elongate raises the head", rows(out)[0] < rows(img)[0] - 3, f"{rows(img)[0]} → {rows(out)[0]}")
    out = r(legs=100)
    check("Leg Lengthen makes the figure taller", np.ptp(rows(out)) > np.ptp(rows(img)) + 20,
          f"{np.ptp(rows(img))} → {np.ptp(rows(out))} px")
    check("Leg Lengthen keeps vertical lines straight", np.abs(out - img)[:, :200].max() < .02)


def workflow_group():
    import piexif

    import batch_processor as batch
    from modules import culling
    tmp = Path(tempfile.mkdtemp(prefix="verify_"))
    src, out = tmp / "in", tmp / "out"
    src.mkdir()
    laugh, _ = imageio.load(SAMPLES / "laugh.jpg")

    exif = {"0th": {271: b"TestCam", 272: b"Model X", 33432: b"(c) Test", 274: 6, 306: b"2026:01:02 03:04:05"},
            "Exif": {36867: b"2026:01:02 03:04:05", 42036: b"Test 85mm F1.8", 34855: 200, 33434: (1, 250), 33437: (18, 10)},
            "GPS": {1: b"N", 2: ((48, 1), (12, 1), (30, 1))}, "1st": {}, "thumbnail": None}
    from PIL import Image
    big = cv2.resize(laugh, (6000, 4000), interpolation=cv2.INTER_CUBIC)
    Image.fromarray((np.clip(big, 0, 1) * 255).astype(np.uint8)[::-1].swapaxes(0, 1)[:, ::1].copy()).save(
        src / "big.jpg", quality=92, exif=piexif.dump({**exif, "0th": {**exif["0th"], 274: 1}}))
    small = Image.fromarray((laugh * 255).astype(np.uint8))
    small.rotate(90, expand=True).save(src / "turned.jpg", quality=97, exif=piexif.dump(exif))
    (src / "broken.jpg").write_bytes(b"not an image")

    img, meta = imageio.load(src / "turned.jpg")
    check("EXIF orientation is applied", np.abs(img - laugh).mean() < .02)
    edit = state(radiance=60, smooth_low=40, face_width=40, exposure=20, teeth_white=50)
    log = list(batch.run_batch([src / "turned.jpg", src / "broken.jpg"], edit, out))
    check("batch continues after a broken file", [r[3] for r in log] == [True, False], log[1][2][:60])
    t = time.time()
    path, done, _ = batch.export(src / "big.jpg", edit, out)
    with Image.open(path) as im:
        check("24 MP export keeps native size", im.size == (4000, 6000), f"{im.size}, {time.time() - t:.1f} s")
    del done
    for fmt in batch.FORMATS:
        path, _, _ = batch.export(src / "turned.jpg", edit, out, fmt)
        if path.suffix == ".tif":
            e = piexif.load(str(path))
        else:
            with Image.open(path) as im:
                e = piexif.load(im.info["exif"])
        ok = (e["0th"][271].startswith(b"TestCam") and e["0th"][33432].startswith(b"(c)") and e["Exif"][42036].startswith(b"Test 85mm")
              and e["Exif"][36867].startswith(b"2026:01:02") and e["0th"].get(274, 1) == 1 and e["GPS"][1].startswith(b"N"))
        check(f"EXIF survives in {fmt}", ok)
    huge = {**exif, "Exif": {**exif["Exif"], 37500: b"x" * 90000}}
    imageio.save(tmp / "huge.jpg", laugh, imageio.Meta(huge))
    with Image.open(tmp / "huge.jpg") as im:
        e = piexif.load(im.info["exif"])["Exif"]
    check("oversized maker notes do not break the export", 37500 not in e and e[42036].startswith(b"Test 85mm"))
    grad = np.dstack([np.tile(np.linspace(0, 1, 3000, dtype=np.float32), (32, 1))] * 3)
    imageio.save(tmp / "g.tif", grad, imageio.Meta())
    check("TIFF is truly 16-bit", len(np.unique(imageio.load(tmp / "g.tif")[0])) > 2900)

    # Healing brush: a painted wire disappears and the clean version reaches the batch export.
    wire = laugh.copy()
    cv2.line(wire, (560, 90), (740, 130), (.9, .1, .1), 3)
    imageio.save(src / "wire.png", wire, imageio.Meta())
    mask = np.zeros(wire.shape[:2], np.float32)
    cv2.line(mask, (560, 90), (740, 130), 1, 5)
    healed = common.inpaint(wire, mask, 7)
    err = lambda im: np.abs(im - laugh)[mask > 0].mean()
    check("Spot & Object Remover erases a wire", err(healed) < .35 * err(wire), f"error {err(wire):.2f} → {err(healed):.2f}")
    batch.CLEANED.push(src / "wire.png", healed)
    _, got, _ = batch.export(src / "wire.png", state(), out, "PNG")
    check("healed version is used by the export", np.abs(got - healed).max() < 1e-3)
    batch.CLEANED.undo(src / "wire.png")
    check("undo restores the original", np.abs(batch.CLEANED.load(src / "wire.png")[0] - wire).max() < .01)

    edit["source"], edit["faces"] = "x", {"0": {"smile": 30}}
    old, batch.PRESETS = batch.PRESETS, tmp
    batch.save_preset("Soft Look", edit)
    check("preset round trip", batch.load_preset("Soft Look") == params.clean_state(edit))
    batch.PRESETS = old
    dirty = params.clean_state({"global": {"acne": 999, "evil": 1, "lut": None, "hair_color": "red"}, "faces": {"a": 1}})
    check("damaged presets are sanitised", dirty["global"]["acne"] == 100 and "evil" not in dirty["global"]
          and dirty["global"]["hair_color"] == params.DEFAULTS["hair_color"] and not dirty["faces"])

    cull = tmp / "cull"
    cull.mkdir()
    for n in ("laugh", "studio", "closed"):
        (cull / f"{n}.jpg").write_bytes((SAMPLES / f"{n}.jpg").read_bytes())
    im = Image.open(SAMPLES / "studio.jpg")
    im.save(cull / "studio_copy.jpg", quality=70)
    Image.fromarray(cv2.GaussianBlur((laugh * 255).astype(np.uint8), (0, 0), 6)[:, ::-1]).save(cull / "soft.jpg")
    Image.fromarray((np.clip(laugh * 2.2, 0, 1) * 255).astype(np.uint8)[::-1].copy()).save(cull / "blown.jpg")
    flags = {r["name"]: r["flags"] for r in culling.cull(cull)}
    check("culling flags closed eyes", "eyes closed" in flags["closed.jpg"] and "eyes closed" not in flags["studio.jpg"], flags)
    check("culling flags blur", "blurry" in flags["soft.jpg"] and "blurry" not in flags["studio.jpg"])
    check("culling flags clipping", "overexposed" in flags["blown.jpg"])
    check("culling groups duplicates", ("duplicate" in flags["studio_copy.jpg"]) != ("duplicate" in flags["studio.jpg"]))

    watch = batch.WatchFolder(cull)
    (cull / "new.jpg").write_bytes((SAMPLES / "glasses.jpg").read_bytes())
    first, second, third = watch.ready(), watch.ready(), watch.ready()
    check("watch folder reports a new photo once", (first, [p.name for p in second], third) == ([], ["new.jpg"], []))
    batch.CLEANED.close()
    import shutil
    shutil.rmtree(tmp)


GROUPS = {"faces": faces_group, "globals": globals_group, "workflow": workflow_group}


def main():
    if len(sys.argv) > 1:
        setup()
        GROUPS[sys.argv[1]]()
        import resource
        print(f"{sum(results)} of {len(results)} passed, peak memory "
              f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1e9 if sys.platform == 'darwin' else 1e6):.1f} GB")
        return 0 if all(results) else 1
    start = time.time()
    box = ["sandbox-exec", "-f", str(ROOT / "tests" / "offline.sb")] if sys.platform == "darwin" else []
    jobs = {g: subprocess.Popen(box + [sys.executable, __file__, g], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT)}) for g in GROUPS}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor() as pool:
        outputs = dict(zip(jobs, pool.map(lambda j: j.communicate(), jobs.values())))
    for g, (out, err) in outputs.items():
        print(f"\n=== {g} ===\n{out}", end="")
        if jobs[g].returncode:
            print("\n".join(x for x in err.splitlines() if not x.startswith(("INFO", "WARNING")))[-3000:])
    bad = [g for g in jobs if jobs[g].returncode]
    print(f"\n{'ALL GROUPS PASSED' if not bad else 'FAILED: ' + ', '.join(bad)}  ({time.time() - start:.0f} s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
