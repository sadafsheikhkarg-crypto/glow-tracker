#!/usr/bin/env python3
"""One-time ONLINE setup: fetch model weights into ./models and generate ./luts.

This is the only file in the project that touches the network. It uses just the
standard library so it can run before the dependencies are installed.

    python setup_offline.py                 # everything, skips what is present
    python setup_offline.py --matting hq    # also fetch the 1024 px BiRefNet (needs 16 GB RAM)
    python setup_offline.py --check         # verify only, no network
"""
import argparse
import hashlib
import json
import ssl
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS, LUTS = ROOT / "models", ROOT / "luts"
MANIFEST = MODELS / "manifest.json"
HF = "https://huggingface.co"
MP = "https://storage.googleapis.com"

def tls_context():
    """python.org builds on macOS ship without CA roots; fall back to the system bundle."""
    ctx = ssl.create_default_context()
    if not ctx.cert_store_stats()["x509_ca"] and Path("/etc/ssl/cert.pem").exists():
        ctx.load_verify_locations("/etc/ssl/cert.pem")
    return ctx


# name -> (url, expected size in bytes, target directory)
FILES = {
    "face_landmarker.task": (
        f"{MP}/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        3758596, MODELS),
    "yunet.onnx": (
        "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
        "face_detection_yunet/face_detection_yunet_2023mar.onnx", 232589, MODELS),
    "pose_landmarker.task": (
        f"{MP}/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task",
        9398198, MODELS),
    "lama.onnx": (f"{HF}/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx", 208044816, MODELS),
    "birefnet.onnx": (
        f"{HF}/studioludens/birefnet-lite-512/resolve/962e67969ec6acec9c19fab76acee4f5e22e990c/onnx/model.onnx",
        191877254, MODELS),
    "bisenet.onnx": (
        "https://github.com/yakhyo/face-parsing/releases/download/weights/resnet18.onnx",
        53205364, MODELS),
    "gfpgan.onnx": (
        f"{HF}/facefusion/models-3.0.0/resolve/main/gfpgan_1.4.onnx", 340299087, MODELS),
}
HQ = {      # 1024 px input, used automatically on machines with 16 GB of memory or more
    "birefnet_hq.onnx": (
        f"{HF}/onnx-community/BiRefNet_lite-ONNX/resolve/main/onnx/model.onnx", 224005088, MODELS),
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def fetch(name, url, size, folder):
    """Download with resume; the final name only appears once the size matches."""
    target = folder / name
    if target.exists() and target.stat().st_size == size:
        return f"  ok       {name}"
    part = target.with_name(name + ".part")
    for attempt in range(4):
        have = part.stat().st_size if part.exists() else 0
        if have > size:
            part.unlink()
            have = 0
        if have < size:
            try:
                headers = {"User-Agent": "model-setup/1.0"}
                if have:
                    headers["Range"] = f"bytes={have}-"
                with urllib.request.urlopen(
                        urllib.request.Request(url, headers=headers), timeout=60, context=tls_context()) as r:
                    with open(part, "ab" if r.status == 206 else "wb") as f:
                        while chunk := r.read(1 << 20):
                            f.write(chunk)
            except OSError as e:
                if attempt == 3:
                    raise RuntimeError(f"{name}: {e}") from e
                continue
        if part.stat().st_size == size:
            part.replace(target)
            return f"  loaded   {name} ({size / 1e6:.0f} MB)"
    raise RuntimeError(f"{name}: incomplete download")


# --------------------------------------------------------------------- LUTs
def _clip(x):
    return min(1.0, max(0.0, x))


def _scurve(x, k):
    return x + k * (x * x * (3 - 2 * x) - x)


def _split(rgb, shadow, highlight):
    lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
    return [c + s * (1 - lum) ** 2 + h * lum ** 2 for c, s, h in zip(rgb, shadow, highlight)]


def _sat(rgb, s):
    lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
    return [lum + (c - lum) * s for c in rgb]


LOOKS = {
    "Neutral": lambda c: c,
    "Warm_Portrait": lambda c: _split(_sat([_scurve(x, .25) for x in c], 1.05), (.01, 0, -.01), (.04, .015, -.03)),
    "Soft_Film": lambda c: _split(_sat([.04 + .92 * _scurve(x, .2) for x in c], .88), (0, .01, .02), (.02, .01, -.02)),
    "Teal_Orange": lambda c: _split([_scurve(x, .35) for x in c], (-.04, .01, .04), (.05, .01, -.05)),
    "Clean_Bright": lambda c: [_clip(x) ** .88 for x in _sat(c, 1.03)],
    "Cool_Editorial": lambda c: _split(_sat([_scurve(x, .3) for x in c], .85), (-.01, 0, .03), (-.02, 0, .02)),
    "Classic_BW": lambda c: _sat([_scurve(x, .4) for x in c], 0),
}


def write_luts(size=33):
    LUTS.mkdir(exist_ok=True)
    for name, fn in LOOKS.items():
        lines = [f'TITLE "{name}"', f"LUT_3D_SIZE {size}"]
        for b in range(size):
            for g in range(size):
                for r in range(size):
                    out = fn([r / (size - 1), g / (size - 1), b / (size - 1)])
                    lines.append(" ".join(f"{_clip(v):.6f}" for v in out))
        (LUTS / f"{name}.cube").write_text("\n".join(lines) + "\n")
    print(f"  ok       {len(LOOKS)} LUTs")


def check():
    if not MANIFEST.exists():
        print("models/manifest.json is missing: run setup_offline.py while online.")
        return False
    good = True
    for name, info in json.loads(MANIFEST.read_text()).items():
        path = ROOT / info["path"]
        state = "ok" if path.exists() and sha256(path) == info["sha256"] else "BAD"
        good &= state == "ok"
        print(f"  {state:8} {name}")
    return good


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--matting", choices=["lite", "hq"], default="lite")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        return 0 if check() else 1
    MODELS.mkdir(parents=True, exist_ok=True)
    files = {**FILES, **(HQ if args.matting == "hq" else {})}
    write_luts()
    failed = False
    with ThreadPoolExecutor(4) as pool:
        for job in [pool.submit(fetch, n, *spec) for n, spec in files.items()]:
            try:
                print(job.result(), flush=True)
            except RuntimeError as e:
                failed = True
                print(f"  FAILED   {e}", flush=True)
    if failed:
        return 1
    known = {**FILES, **HQ}
    MANIFEST.write_text(json.dumps({
        n: {"path": str((folder / n).relative_to(ROOT)), "sha256": sha256(folder / n), "url": url}
        for n, (url, _, folder) in known.items() if (folder / n).exists()}, indent=2))
    print("Setup complete. The studio now runs without a network connection.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
