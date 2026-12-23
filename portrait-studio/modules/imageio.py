"""Read and write JPEG, PNG, TIFF and RAW at native resolution, keeping EXIF and ICC data."""
import io
import os
import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import piexif
import tifffile
from PIL import Image, ImageCms

Image.MAX_IMAGE_PIXELS = 400_000_000
RAW = {".cr2", ".cr3", ".nef", ".arw", ".dng", ".raf", ".rw2", ".orf", ".pef", ".srw"}
EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"} | RAW


@dataclass
class Meta:
    exif: dict = field(default_factory=dict)
    icc: bytes = None


def list_images(folder):
    folder = Path(folder).expanduser()
    return sorted(p for p in folder.iterdir()
                  if p.is_file() and p.suffix.lower() in EXTENSIONS and not p.name.startswith("."))


def _exif(source):
    try:
        d = piexif.load(source)
    except Exception:            # piexif raises many types on odd or absent EXIF
        return {}
    d.pop("thumbnail", None)
    d["1st"] = {}
    return d if any(d.get(k) for k in ("0th", "Exif", "GPS")) else {}


ROTATE = {2: lambda a: a[:, ::-1], 3: lambda a: a[::-1, ::-1], 4: lambda a: a[::-1],
          5: lambda a: a.swapaxes(0, 1), 6: lambda a: a.swapaxes(0, 1)[:, ::-1],
          7: lambda a: a[::-1, ::-1].swapaxes(0, 1), 8: lambda a: a.swapaxes(0, 1)[::-1]}


def _upright(arr, exif):
    o = exif.get("0th", {}).pop(piexif.ImageIFD.Orientation, 1)
    return np.ascontiguousarray(ROTATE[o](arr)) if o in ROTATE else arr


def load(path):
    path = Path(path)
    ext = path.suffix.lower()
    if ext in RAW:
        return _load_raw(path)
    if ext in (".tif", ".tiff"):
        got = _load_tiff(path)
        if got:
            return got
    with Image.open(path) as im:
        exif = _exif(im.info["exif"]) if im.info.get("exif") else (_exif(str(path)) if ext[:4] == ".tif" else {})
        icc = im.info.get("icc_profile")
        if im.mode in ("I;16", "I;16B", "I"):
            arr = np.repeat(np.asarray(im).astype(np.float32)[..., None] / 65535, 3, 2)
        else:
            if im.mode == "CMYK" and icc:
                im = ImageCms.profileToProfile(im, io.BytesIO(icc), ImageCms.createProfile("sRGB"), outputMode="RGB")
                icc = None
            if im.has_transparency_data:
                rgba = im.convert("RGBA")
                im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), rgba)
            arr = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    if icc and b"GRAY" in icc[16:20]:
        icc = None
    return _upright(arr, exif), Meta(exif, icc)


def _load_tiff(path):
    """16-bit and float TIFFs, which Pillow would reduce to 8 bits."""
    try:
        with tifffile.TiffFile(path) as tf:
            page = tf.pages[0]
            if page.dtype not in (np.uint16, np.float32) or page.photometric.name not in ("RGB", "MINISBLACK"):
                return None
            arr = page.asarray()
            icc = page.tags[34675].value if 34675 in page.tags else None
            if page.planarconfig == 2 and arr.ndim == 3:
                arr = arr.transpose(1, 2, 0)
    except (tifffile.TiffFileError, ValueError):
        return None
    scale = 65535 if arr.dtype == np.uint16 else 1
    arr = np.clip(arr.astype(np.float32) / scale, 0, 1)
    if arr.ndim == 2:
        arr, icc = np.repeat(arr[..., None], 3, 2), None
    exif = _exif(str(path))
    return _upright(arr[..., :3], exif), Meta(exif, icc)


def _load_raw(path):
    import rawpy
    with rawpy.imread(str(path)) as raw:
        arr = raw.postprocess(use_camera_wb=True, output_bps=16, gamma=(2.4, 12.92),
                              output_color=rawpy.ColorSpace.sRGB)
        exif = _exif(str(path))              # the file itself is complete, the thumbnail often is not
        try:
            thumb = raw.extract_thumb()
            if not exif.get("Exif") and thumb.format == rawpy.ThumbFormat.JPEG:
                exif = _exif(bytes(thumb.data)) or exif
        except rawpy.LibRawError:
            pass
    exif.get("0th", {}).pop(piexif.ImageIFD.Orientation, None)   # LibRaw already rotated it
    return arr.astype(np.float32) / 65535, Meta(exif, None)


def display(img, meta=None):
    """8-bit sRGB copy for the screen (converts wide-gamut files such as Display P3)."""
    out = (np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)
    if meta and meta.icc:
        try:
            return np.asarray(ImageCms.profileToProfile(
                Image.fromarray(out), io.BytesIO(meta.icc), ImageCms.createProfile("sRGB")))
        except ImageCms.PyCMSError:
            pass
    return out


KEEP_0TH = {270, 271, 272, 305, 306, 315, 33432, 18246, 40091, 40092, 40093, 40094, 40095}


def _exif_for(meta, w, h):
    src = meta.exif
    if not src:
        return None
    zeroth = {k: v for k, v in src.get("0th", {}).items() if k in KEEP_0TH}
    ex = dict(src.get("Exif", {}))
    ex.pop(piexif.ExifIFD.InteroperabilityTag, None)
    ex[piexif.ExifIFD.PixelXDimension], ex[piexif.ExifIFD.PixelYDimension] = w, h
    zeroth[piexif.ImageIFD.Orientation] = 1
    d = {"0th": zeroth, "Exif": ex, "GPS": dict(src.get("GPS", {})), "Interop": {}, "1st": {}, "thumbnail": None}
    for name in ("0th", "Exif", "GPS"):          # drop only the tags a camera wrote malformed
        for tag in list(d[name]):
            probe = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}, "thumbnail": None, name: {tag: d[name][tag]}}
            try:
                piexif.dump(probe)
            except Exception:
                del d[name][tag]
    for tag in (piexif.ExifIFD.MakerNote, piexif.ExifIFD.UserComment):
        if len(piexif.dump(d)) > 65000:          # JPEG limit; some maker notes alone exceed it
            d["Exif"].pop(tag, None)
    return d


def _ifd(entries, kind, offset):
    """Serialise one EXIF directory as little-endian TIFF, starting at `offset`."""
    size = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8}
    rows, extra = [], b""
    data_at = offset + 2 + 12 * len(entries) + 4
    for tag in sorted(entries):
        v, t = entries[tag], piexif.TAGS[kind][tag]["type"]
        if t in (1, 2, 7):
            raw = bytes(v) if not isinstance(v, int) else bytes([v])
            if t == 2 and not raw.endswith(b"\0"):
                raw += b"\0"
        elif t in (5, 10):
            pairs = [v] if isinstance(v[0], int) else v
            raw = b"".join(struct.pack("<II" if t == 5 else "<ii", *p) for p in pairs)
        else:
            vals = [v] if isinstance(v, int) else v
            raw = struct.pack(f"<{len(vals)}{ {3: 'H', 4: 'I', 9: 'i'}[t]}", *vals)
        count = len(raw) // size[t]
        if len(raw) <= 4:
            rows.append(struct.pack("<HHI", tag, t, count) + raw.ljust(4, b"\0"))
        else:
            rows.append(struct.pack("<HHII", tag, t, count, data_at + len(extra)))
            extra += raw + b"\0" * (len(raw) % 2)
    return struct.pack("<H", len(rows)) + b"".join(rows) + b"\0\0\0\0" + extra


PLACEHOLDER = {34665: 65010, 34853: 65011}      # tifffile refuses to write these two pointers itself


def _save_tiff(path, arr, meta, exif):
    tags, subs = [], []
    if exif:
        for tag, v in exif["0th"].items():
            if tag in (270, 271, 272, 306, 315, 33432):
                tags.append((tag, "s", 0, v.decode("utf-8", "replace").rstrip("\0").encode("ascii", "replace").decode(), True))
        for ptr, name in ((34665, "Exif"), (34853, "GPS")):
            if exif[name]:
                subs.append((ptr, name))
                tags.append((PLACEHOLDER[ptr], "I", 1, 0, True))
    tifffile.imwrite(path, arr, photometric="rgb", compression="deflate", predictor=True, metadata=None,
                     byteorder="<", iccprofile=meta.icc, extratags=tags, software=False)
    if not subs:
        return
    with tifffile.TiffFile(path) as tf:
        ifd = tf.pages[0].offset
    with open(path, "r+b") as f:
        at = {}
        for ptr, name in subs:
            f.seek(0, 2)
            if f.tell() % 2:
                f.write(b"\0")
            at[PLACEHOLDER[ptr]] = ptr, f.tell()
            f.write(_ifd(exif[name], name, f.tell()))
        # Same number of entries: swap in the real pointers and keep the directory sorted.
        f.seek(ifd)
        count = struct.unpack("<H", f.read(2))[0]
        rows = [struct.unpack("<HHI4s", f.read(12)) for _ in range(count)]
        rows = [(at[t][0], 4, 1, struct.pack("<I", at[t][1])) if t in at else (t, k, n, v) for t, k, n, v in rows]
        f.seek(ifd + 2)
        f.write(b"".join(struct.pack("<HHI4s", *r) for r in sorted(rows)))


def save(path, img, meta, quality=96):
    """Write via a temporary file so an interrupted export never leaves a broken image."""
    path = Path(path)
    h, w = img.shape[:2]
    exif = _exif_for(meta, w, h)
    tmp = path.with_name(f".{path.stem}.part{path.suffix}")
    try:
        if path.suffix.lower() in (".tif", ".tiff"):
            _save_tiff(tmp, (np.clip(img, 0, 1) * 65535 + .5).astype(np.uint16), meta, exif)
        else:
            extra = {"icc_profile": meta.icc} if meta.icc else {}
            if exif:
                extra["exif"] = piexif.dump(exif)
            im = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))
            if path.suffix.lower() == ".png":
                im.save(tmp, compress_level=4, **extra)
            else:
                im.save(tmp, quality=int(quality), subsampling=0, **extra)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return path
