"""Portrait Studio Pro: offline Gradio interface."""
import json
import os
import platform
import subprocess
import threading
from pathlib import Path

os.environ.update(GRADIO_ANALYTICS_ENABLED="False", HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                  DO_NOT_TRACK="1", NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
import cv2
import gradio as gr
import numpy as np

import batch_processor as batch
from modules import culling
from modules.color_grading import list_luts
from modules.common import Analysis, fit, inpaint
from modules.imageio import EXTENSIONS, display, list_images
from modules.params import BY_KEY, DEFAULTS, F, PARAMS, clean, for_face, for_photo, new_state
from modules.pipeline import render

PROXY = 1200
ALL = "All faces"
WHOLE, CLOSE = "Whole photo", "Face close-up"
REGIONS = ["Face", "Eyes/Teeth", "Hair Edge", "Full Frame"]
DEFAULT_OUT = str(Path.home() / "Pictures" / "Portrait Studio")
KEYS = [p.key for p in PARAMS]


class Studio:
    """State of the single local user."""

    def __init__(self):
        self.path = self.meta = self.full = self.proxy = self.analysis = None
        self.state, self.cache = new_state(), {}
        self.full_key = self.full_out = None
        self.zoom = None                    # index of the face shown close up, or None
        self.view = None                    # (enlarged working copy, crop) for that face
        self.watch, self.stop, self.keepers = None, threading.Event(), []
        self.lock = threading.RLock()

    def open(self, path):
        path = str(Path(path).expanduser())
        img, meta = batch.CLEANED.load(path)
        with self.lock:
            if path != self.path:
                self.state = {**self.state, "faces": {}, "source": path}
            self.path, self.meta, self.full = path, meta, img
            self.proxy, self.analysis, self.cache = fit(img, PROXY), Analysis(img), {}
            self.full_key = self.full_out = self.zoom = self.view = None

    def set_zoom(self, index):
        """Close-ups work on a copy in which the face is about 420 px wide, at most native size."""
        with self.lock:
            if self.path is None or index == self.zoom:
                return
            self.zoom, self.view, self.cache = index, None, {}
            if index is not None:
                f, (h, w) = self.analysis.faces[index], self.full.shape[:2]
                k = min(1, max(PROXY / max(h, w), 420 / (f.fw * w)), 3600 / max(h, w))
                img = fit(self.full, k * max(h, w))
                x0, y0, x1, y1 = f.roi(img.shape)
                self.view = img, np.s_[y0:y1, x0:x1]

    def preview(self):
        if self.path is None:
            return None
        with self.lock:
            img, box = self.view or (self.proxy, np.s_[:, :])
            out = render(img, self.analysis, self.state, self.cache)
            return display(np.ascontiguousarray(img[box]), self.meta), display(np.ascontiguousarray(out[box]), self.meta)

    def rendered(self):
        """Native-resolution result, exactly as exported; kept until an edit changes."""
        with self.lock:
            key = json.dumps(self.state, sort_keys=True)
            if self.full_key != key:
                self.full_out = None
                self.full_out = render(self.full, self.analysis, for_photo(self.state, self.path))
                self.full_key = key
            return self.full_out


S = Studio()


def need_photo():
    if S.path is None:
        raise gr.Error("Open a photo first.")


def user_error(fn):
    """Show expected problems as a message in the window instead of a generic error."""
    def wrapped(*a):
        try:
            return fn(*a)
        except (OSError, ValueError) as e:
            raise gr.Error(str(e)) from e
    return wrapped


# ---------------------------------------------------------------- controls
def control_values(face):
    if face == ALL:
        vals = {**DEFAULTS, **S.state["global"]}
    else:
        vals = for_face(S.state, int(face.split()[-1]) - 1)
    return [gr.update(value=(vals[k] or None) if BY_KEY[k].kind == "file" else vals[k]) for k in KEYS]


def info():
    if S.path is None:
        return "No photo open."
    h, w = S.full.shape[:2]
    n = len(S.analysis.faces)
    text = f"**{Path(S.path).name}** · {w}×{h} px · {n} face{'' if n == 1 else 's'}"
    return text if n else text + " · ⚠️ No face found: skin, makeup, eye and face-shape sliders have no effect"


def refresh():
    """Everything that depends on the open photo."""
    faces = [ALL] + [f"Face {i + 1}" for i in range(len(S.analysis.faces))]
    before = display(S.proxy, S.meta)
    return [S.preview(), info(), gr.update(choices=faces, value=ALL), before, None, WHOLE] + control_values(ALL)


@user_error
def open_photo(path):
    if not path:
        return [gr.skip()] * (6 + len(KEYS))
    path = Path(str(path).strip()).expanduser()
    if path.suffix.lower() not in EXTENSIONS:
        raise gr.Error(f"{path.suffix or 'This file type'} is not supported.")
    S.open(path)
    return refresh()


def pick(kind):
    """Native macOS file dialog, so originals are opened in place."""
    if platform.system() != "Darwin":
        raise gr.Error("Type the path instead; the picker is only available on macOS.")
    r = subprocess.run(["osascript", "-e", f'POSIX path of (choose {kind} with prompt "Portrait Studio Pro")'],
                       capture_output=True, text=True)
    return r.stdout.strip()


def warn_no_face(vals):
    """Say once per photo why face sliders do nothing."""
    if S.path and not S.analysis.faces and "warned" not in S.cache:
        if any(BY_KEY[k].scope == F and BY_KEY[k].kind == "slider" and v for k, v in vals.items()):
            S.cache["warned"] = True
            gr.Warning("No face was found in this photo, so this slider has no effect.")


@user_error
def edit(face, *values):
    vals = clean(dict(zip(KEYS, [v if v is not None else "" for v in values])))
    with S.lock:
        if face == ALL:
            S.state["global"] = {**DEFAULTS, **vals}
        else:
            base = S.state["global"]
            S.state["global"] = {**base, **{k: v for k, v in vals.items() if BY_KEY[k].scope != F}}
            S.state["faces"][str(int(face.split()[-1]) - 1)] = {
                k: v for k, v in vals.items() if BY_KEY[k].scope == F and v != base[k]}
            S.state["source"] = S.path
    warn_no_face(vals)
    return S.preview()


def change_view(zoom, face):
    """Close-up of the selected face, or of the largest one while all faces are selected."""
    if S.path is None:
        return gr.skip()
    faces = S.analysis.faces
    if zoom == CLOSE and not faces:
        raise gr.Error("No face was found in this photo.")
    index = None
    if zoom == CLOSE:
        index = max(range(len(faces)), key=lambda i: faces[i].fw) if face == ALL else int(face.split()[-1]) - 1
    S.set_zoom(index)
    return S.preview()


def reset(face):
    if face == ALL:
        S.state = {**new_state(), "source": S.path or ""}
    else:
        S.state["faces"].pop(str(int(face.split()[-1]) - 1), None)
    return [S.preview()] + control_values(face)


@user_error
def preset_save(name):
    stem = batch.save_preset(name, S.state)
    gr.Info(f"Preset “{stem}” saved.")
    return gr.update(choices=batch.list_presets(), value=stem)


@user_error
def preset_load(name):
    if not name:
        raise gr.Error("Choose a preset first.")
    S.state = batch.load_preset(name)
    if S.path and S.state["source"] != S.path:
        S.state["faces"], S.state["source"] = {}, S.path
    return [S.preview(), ALL] + control_values(ALL)


# ------------------------------------------------------------------- loupe
def region_box(name):
    h, w = S.full.shape[:2]
    side_w, side_h = min(w, 900), min(h, 680)
    cx, cy = w / 2, h / 2
    if S.analysis.faces and name != "Full Frame":
        f = max(S.analysis.faces, key=lambda f: f.fw)
        p = f.n * (w, h)
        cx, cy = {"Face": p[4], "Eyes/Teeth": (p[168] + p[13]) / 2, "Hair Edge": p[10] + (p[10] - p[152]) * .35}[name]
    x = int(np.clip(cx - side_w / 2, 0, w - side_w))
    y = int(np.clip(cy - side_h / 2, 0, h - side_h))
    return np.s_[y:y + side_h, x:x + side_w]


@user_error
def loupe(region):
    need_photo()
    out = S.rendered()
    if region == "Full Frame":
        return display(fit(S.full, 2400), S.meta), display(fit(out, 2400), S.meta)
    box = region_box(region)
    return display(S.full[box], S.meta), display(out[box], S.meta)


# ----------------------------------------------------------- healing brush
@user_error
def remove_spots(editor):
    need_photo()
    layers = (editor or {}).get("layers") or []
    mask = np.zeros(S.proxy.shape[:2], np.float32)
    for layer in layers:
        a = layer[..., 3].astype(np.float32) / 255
        mask = np.maximum(mask, cv2.resize(a, mask.shape[::-1], interpolation=cv2.INTER_LINEAR))
    if mask.max() < .1:
        raise gr.Error("Paint over something first.")
    h, w = S.full.shape[:2]
    full = inpaint(S.full, cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR), dilate=7)
    batch.CLEANED.push(S.path, full)
    S.open(S.path)
    return refresh()


def undo_spots(everything):
    need_photo()
    batch.CLEANED.undo(S.path, everything)
    S.open(S.path)
    return refresh()


# ----------------------------------------------------- export, batch, watch
@user_error
def export_current(outdir, fmt, quality):
    need_photo()
    out = Path(outdir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    target = batch._target(out, Path(S.path).stem, batch.FORMATS[fmt])
    batch.imageio.save(target, S.rendered(), S.meta, quality)
    return f"Saved `{target}`"


def folder_files(folder):
    path = Path(folder or "").expanduser()
    if not folder or not path.is_dir():
        raise gr.Error("Choose an existing input folder.")
    return list_images(path)


def run_batch(folder, outdir, fmt, quality, only_keepers, progress=gr.Progress()):
    files = folder_files(folder)
    if only_keepers:
        files = [f for f in files if str(f) in S.keepers]
    if not files:
        raise gr.Error("There are no matching photos in this folder.")
    S.stop.clear()
    log, failed = [], 0
    yield f"Starting: {len(files)} photos", ""
    for done, total, msg, ok in batch.run_batch(files, S.state, outdir, fmt, quality, S.stop):
        failed += not ok
        log.append(("✓ " if ok else "✗ ") + msg)
        progress((done, total), desc=msg)
        yield f"**{done} of {total}** done" + (f", {failed} failed" if failed else ""), "\n".join(log)


def cull_folder(folder, focus, ear, clip, progress=gr.Progress()):
    folder_files(folder)
    rows = culling.cull(folder, lambda i, n, name: progress((i, n), desc=name),
                        blur_limit=focus, ear_limit=ear, clip_limit=clip)
    S.keepers = [r["path"] for r in rows if r["keep"]]
    table = [[r["keep"], r["name"], ", ".join(r["flags"]), round(r["focus"]), r["faces"],
              None if r["ear"] is None else round(r["ear"], 2), r["group"] or None] for r in rows]
    return table, f"**{len(S.keepers)} of {len(rows)}** photos kept. Untick or tick a row to change that."


def set_keepers(folder, table):
    base = Path(folder).expanduser()
    S.keepers = [str(base / row[1]) for row in table if str(row[0]).lower() == "true"]
    return f"**{len(S.keepers)} of {len(table)}** photos kept."


@user_error
def toggle_watch(on, folder, outdir):
    if not on:
        S.watch = None
        return gr.Timer(active=False), "Watch folder is off."
    folder_files(folder)
    if Path(folder).expanduser().resolve() == Path(outdir).expanduser().resolve():
        raise gr.Error("Input and output folder must be different.")
    S.watch = batch.WatchFolder(folder)
    return gr.Timer(active=True), f"Waiting for new photos in `{S.watch.folder}`"


def watch_tick(outdir, fmt, quality, log):
    idle = [gr.skip()] * (7 + len(KEYS))
    if S.watch is None:
        return idle
    new = S.watch.ready()
    if not new:
        return idle
    lines = [log] if log else []
    last = None
    for path in new:
        try:
            S.open(path)
            lines.append("✓ " + export_current(outdir, fmt, quality).replace("`", ""))
            last = path
        except Exception as e:
            lines.append(f"✗ {path.name}: {e}")
    return ["\n".join(lines)] + (refresh() if last else idle[1:])


# -------------------------------------------------------------- appearance
THEME = gr.themes.Base(
    primary_hue=gr.themes.colors.amber, neutral_hue=gr.themes.colors.neutral,
    font=["-apple-system", "BlinkMacSystemFont", "system-ui", "sans-serif"], font_mono=["ui-monospace", "Menlo"],
    radius_size=gr.themes.sizes.radius_sm, spacing_size=gr.themes.sizes.spacing_sm, text_size=gr.themes.sizes.text_sm)
CSS = """
.gradio-container {max-width: none !important; padding: 12px 18px !important}
#title h1 {font-size: 17px; font-weight: 600; margin: 0; letter-spacing: 0}
#stage {position: sticky; top: 8px; align-self: flex-start}
#controls button[role=tab] {padding: 6px 8px; font-size: 13px}
#controls {max-height: calc(100vh - 210px); overflow-y: auto; padding-right: 6px}
#loupe {max-width: 900px}
footer {display: none !important}
"""
FORCE_DARK = "() => { document.documentElement.classList.add('dark'); document.body.classList.add('dark'); }"


def make_control(p):
    if p.kind == "slider":
        return gr.Slider(p.lo, p.hi, value=p.default, step=1, label=p.label)
    if p.kind == "choice":
        return gr.Dropdown(p.lo, value=p.default, label=p.label)
    if p.kind == "color":
        return gr.ColorPicker(value=p.default, label=p.label)
    if p.kind == "lut":
        return gr.Dropdown(list_luts(), value="None", label=p.label)
    return gr.Image(type="filepath", label=p.label, height=130, sources=["upload"])


def build():
    comps = {}
    with gr.Blocks(title="Portrait Studio Pro", analytics_enabled=False, fill_width=True) as demo:
        with gr.Row(equal_height=True):
            gr.Markdown("# Portrait Studio Pro", elem_id="title")
            status = gr.Markdown("No photo open.")
        with gr.Tabs():
            with gr.Tab("Retouch"):
                with gr.Row():
                    with gr.Column(scale=4, elem_id="stage"):
                        with gr.Row():
                            open_btn = gr.Button("Open photo…", variant="primary", size="md")
                            path_box = gr.Textbox(show_label=False, placeholder="…or paste a file path and press Return",
                                                  scale=3, container=False)
                        zoom = gr.Radio([WHOLE, CLOSE], value=WHOLE, show_label=False, container=False)
                        view = gr.ImageSlider(label="Before / After", type="numpy", height="57vh", format="jpeg",
                                              interactive=False, slider_position=8)
                        gr.Markdown("◀ **Before** is left of the divider, **After** is right of it. Drag the divider to compare.")
                        with gr.Row():
                            outdir = gr.Textbox(DEFAULT_OUT, label="Export folder", scale=3)
                            fmt = gr.Dropdown(list(batch.FORMATS), value="JPEG", label="Format")
                            quality = gr.Slider(70, 100, 96, step=1, label="JPEG quality", scale=2)
                        export_btn = gr.Button("Export this photo at full resolution", size="md")
                        export_msg = gr.Markdown()
                    with gr.Column(scale=3, min_width=470):
                        with gr.Row():
                            face = gr.Dropdown([ALL], value=ALL, label="Apply face edits to", scale=3)
                            reset_btn = gr.Button("Reset", size="sm")
                        with gr.Accordion("Presets", open=False), gr.Row():
                            presets = gr.Dropdown(batch.list_presets(), value=None, label="Preset")
                            load_btn = gr.Button("Load", size="sm")
                            preset_name = gr.Textbox(label="Save as", placeholder="Preset name")
                            save_btn = gr.Button("Save", size="sm")
                        with gr.Column(elem_id="controls"), gr.Tabs():
                            for tab in dict.fromkeys(p.tab for p in PARAMS):
                                with gr.Tab(tab):
                                    groups = list(dict.fromkeys(p.group for p in PARAMS if p.tab == tab))
                                    for i, group in enumerate(groups):
                                        with gr.Accordion(group, open=i == 0):
                                            for p in (p for p in PARAMS if p.tab == tab and p.group == group):
                                                comps[p.key] = make_control(p)
            with gr.Tab("Detail Loupe"):
                gr.Markdown("Renders the photo at native resolution. What you see here is what gets exported.")
                with gr.Row():
                    region = gr.Radio(REGIONS, value="Face", label="Area", scale=3)
                    loupe_btn = gr.Button("Show at 100%", variant="primary")
                loupe_view = gr.ImageSlider(label="Before / After, 1:1 pixels", type="numpy", format="png",
                                            interactive=False, elem_id="loupe")
            with gr.Tab("Spot & Object Remover"):
                gr.Markdown("Paint over spots, scuffs, wires or distractions, then remove them. "
                            "Repeat as often as needed; the result feeds the retouch and every export.")
                editor = gr.ImageEditor(type="numpy", image_mode="RGBA", height=640, sources=(), transforms=(),
                                        layers=False, brush=gr.Brush(default_size=22, colors=["#ff3b30"],
                                                                     color_mode="fixed"), label="Healing brush")
                with gr.Row():
                    remove_btn = gr.Button("Remove painted areas", variant="primary")
                    undo_btn = gr.Button("Undo last removal")
                    original_btn = gr.Button("Back to original")
            with gr.Tab("Culling"):
                with gr.Row():
                    cull_in = gr.Textbox(label="Folder", scale=4)
                    cull_pick = gr.Button("Choose…")
                with gr.Row():
                    focus = gr.Slider(0, 200, 16, step=1, label="Minimum sharpness")
                    ear = gr.Slider(.03, .25, .09, step=.01, label="Closed-eye threshold")
                    clip = gr.Slider(.5, 20, 2, step=.5, label="Allowed clipped highlights (%)")
                cull_btn = gr.Button("Analyse folder", variant="primary")
                cull_msg = gr.Markdown()
                table = gr.Dataframe(headers=["Keep", "File", "Flags", "Sharpness", "Faces", "Eye opening", "Duplicate group"],
                                     datatype=["bool", "str", "str", "number", "number", "number", "number"],
                                     type="array", interactive=True)
            with gr.Tab("Batch & Watch Folder"):
                gr.Markdown("Applies the current edit to every photo at native resolution. "
                            "Edits made to an individual face stay with the photo they were made on.")
                with gr.Row():
                    batch_in = gr.Textbox(label="Input folder", scale=4)
                    batch_pick = gr.Button("Choose…")
                    batch_out = gr.Textbox(DEFAULT_OUT, label="Output folder", scale=4)
                    out_pick = gr.Button("Choose…")
                with gr.Row():
                    b_fmt = gr.Dropdown(list(batch.FORMATS), value="JPEG", label="Format")
                    b_quality = gr.Slider(70, 100, 96, step=1, label="JPEG quality", scale=2)
                    keepers = gr.Checkbox(label="Only photos kept in Culling")
                    watch = gr.Checkbox(label="Watch input folder for new photos")
                with gr.Row():
                    batch_btn = gr.Button("Export all", variant="primary")
                    stop_btn = gr.Button("Stop after current photo")
                batch_msg = gr.Markdown()
                log = gr.Textbox(label="Log", lines=12, interactive=False)
                timer = gr.Timer(2, active=False)

        controls = [comps[k] for k in KEYS]
        everything = [view, status, face, editor, export_msg, zoom] + controls
        one = dict(concurrency_id="render", concurrency_limit=1)
        open_btn.click(lambda: pick("file"), None, path_box).then(open_photo, path_box, everything, **one)
        path_box.submit(open_photo, path_box, everything, **one)
        for k, c in comps.items():
            event = c.change if BY_KEY[k].kind == "file" else c.input
            event(edit, [face] + controls, view, trigger_mode="always_last", show_progress="minimal", **one)
        face.input(control_values, face, controls).then(change_view, [zoom, face], view, **one)
        zoom.input(change_view, [zoom, face], view, **one)
        reset_btn.click(reset, face, [view] + controls, **one)
        save_btn.click(preset_save, preset_name, presets)
        load_btn.click(preset_load, presets, [view, face] + controls, **one)
        export_btn.click(export_current, [outdir, fmt, quality], export_msg, **one)
        loupe_btn.click(loupe, region, loupe_view, **one)
        remove_btn.click(remove_spots, editor, everything, **one)
        undo_btn.click(lambda: undo_spots(False), None, everything, **one)
        original_btn.click(lambda: undo_spots(True), None, everything, **one)
        cull_pick.click(lambda: pick("folder"), None, cull_in)
        batch_pick.click(lambda: pick("folder"), None, batch_in)
        out_pick.click(lambda: pick("folder"), None, batch_out)
        cull_btn.click(cull_folder, [cull_in, focus, ear, clip], [table, cull_msg], **one)
        table.input(set_keepers, [cull_in, table], cull_msg)
        batch_btn.click(run_batch, [batch_in, batch_out, b_fmt, b_quality, keepers], [batch_msg, log], **one)
        stop_btn.click(lambda: S.stop.set(), None, None)
        watch.input(toggle_watch, [watch, batch_in, batch_out], [timer, batch_msg])
        timer.tick(watch_tick, [batch_out, b_fmt, b_quality, log], [log] + everything, show_progress="hidden", **one)
        demo.load(None, None, None, js=FORCE_DARK)
    return demo


def launch(port=None, block=True):
    demo = build()
    demo.queue()
    _, url, _ = demo.launch(server_name="127.0.0.1", server_port=port, share=False, quiet=True, inbrowser=False,
                            prevent_thread_lock=not block, ssr_mode=False, theme=THEME, css=CSS, enable_monitoring=False)
    return demo, url


if __name__ == "__main__":
    try:
        launch(int(os.environ.get("PORT", 7860)))
    finally:
        batch.CLEANED.close()
