"""Full-resolution export of single photos, folders and a live watch folder."""
import hashlib
import json
import re
import shutil
import tempfile
import threading
import time
from pathlib import Path

from modules import imageio
from modules.common import ROOT, Analysis
from modules.params import clean_state, for_photo
from modules.pipeline import render

PRESETS = ROOT / "presets"
FORMATS = {"JPEG": ".jpg", "PNG": ".png", "TIFF (16-bit)": ".tif"}
_render_lock = threading.Lock()          # one full-size render at a time keeps memory bounded


# ----------------------------------------------------------------- presets
def _preset_path(name):
    safe = re.sub(r"[^\w\- ]+", "", name or "", flags=re.UNICODE).strip()
    if not safe:
        raise ValueError("Enter a preset name.")
    return PRESETS / f"{safe}.json"


def list_presets():
    return sorted(p.stem for p in PRESETS.glob("*.json"))


def save_preset(name, state):
    PRESETS.mkdir(exist_ok=True)
    path = _preset_path(name)
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False))
    return path.stem


def load_preset(name):
    return clean_state(json.loads(_preset_path(name).read_text()))


# --------------------------------------------------- spot-remover versions
class Cleaned:
    """Lossless results of the healing brush, kept for this session and used by every export."""

    def __init__(self):
        for old in Path(tempfile.gettempdir()).glob("portrait_studio_*"):      # left behind by a hard quit
            if old.is_dir() and time.time() - old.stat().st_mtime > 86400:
                shutil.rmtree(old, ignore_errors=True)
        self.dir = Path(tempfile.mkdtemp(prefix="portrait_studio_"))
        self.stack = {}

    def push(self, path, img):
        steps = self.stack.setdefault(str(path), [])
        name = hashlib.sha1(f"{path}{len(steps)}{time.time()}".encode()).hexdigest()
        target = self.dir / f"{name}.tif"
        imageio.save(target, img, imageio.Meta())
        steps.append(target)

    def undo(self, path, everything=False):
        steps = self.stack.get(str(path), [])
        while steps:
            steps.pop().unlink(missing_ok=True)
            if not everything:
                break

    def load(self, path):
        """(image, metadata) with any healing-brush work applied."""
        img, meta = imageio.load(path)
        steps = self.stack.get(str(path))
        return (imageio.load(steps[-1])[0] if steps else img), meta

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


CLEANED = Cleaned()


# ------------------------------------------------------------------ export
def _target(outdir, stem, ext):
    """Never overwrite anything: add a counter when the name is taken."""
    path, n = outdir / f"{stem}_retouched{ext}", 2
    while path.exists():
        path, n = outdir / f"{stem}_retouched_{n}{ext}", n + 1
    return path


def render_full(path, state):
    with _render_lock:
        img, meta = CLEANED.load(path)
        return render(img, Analysis(img), for_photo(state, path)), meta


def export(path, state, outdir, fmt="JPEG", quality=96):
    path, outdir = Path(path), Path(outdir).expanduser()
    outdir.mkdir(parents=True, exist_ok=True)
    out, meta = render_full(path, state)
    return imageio.save(_target(outdir, path.stem, FORMATS[fmt]), out, meta, quality), out, meta


def run_batch(files, state, outdir, fmt="JPEG", quality=96, stop=None):
    """Yields (done, total, message, ok). One bad file is reported and skipped."""
    files = [Path(f) for f in files]
    for i, path in enumerate(files, 1):
        if stop is not None and stop.is_set():
            yield i - 1, len(files), "Stopped.", True
            return
        start = time.time()
        try:
            target, out, _ = export(path, state, outdir, fmt, quality)
            msg = f"{path.name} → {target.name}  {out.shape[1]}×{out.shape[0]}  {time.time() - start:.1f} s"
            del out
            yield i, len(files), msg, True
        except Exception as e:
            yield i, len(files), f"{path.name}: {type(e).__name__}: {e}", False


class WatchFolder:
    """Finds photos that arrive after start-up and have finished being written."""

    def __init__(self, folder):
        self.folder = Path(folder).expanduser()
        self.seen = set(imageio.list_images(self.folder))
        self.sizes = {}

    def ready(self):
        new = []
        for p in imageio.list_images(self.folder):
            if p in self.seen:
                continue
            try:
                size = p.stat().st_size
            except FileNotFoundError:
                continue
            if size and self.sizes.get(p) == size:
                self.seen.add(p)
                self.sizes.pop(p)
                new.append(p)
            else:
                self.sizes[p] = size
        return new
