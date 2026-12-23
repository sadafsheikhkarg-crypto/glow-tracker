"""AI culling: focus, closed eyes, exposure clipping and near-duplicate groups."""
import cv2
import numpy as np
from scipy.fft import dctn

from .common import EYE_L, EYE_R, _detect_faces, fit
from .imageio import display, list_images, load


def eye_aspect_ratio(px, eye):
    gap = lambda a, b: np.linalg.norm(px[eye[a]] - px[eye[b]])
    return (gap(3, 13) + gap(5, 11)) / (2 * gap(0, 8) + 1e-6)


def phash(gray):
    low = dctn(cv2.resize(gray, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float64), norm="ortho")[:8, :8]
    return (low > np.median(low.ravel()[1:])).ravel()


def inspect(path, blur_limit=16., ear_limit=.09, clip_limit=2.):
    img, meta = load(path)
    img = fit(img, 1600)
    im8 = np.ascontiguousarray(display(img, meta))
    gray = cv2.cvtColor(im8, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    faces = _detect_faces(im8)
    ears, areas = [], []
    for f in faces:
        px = f * (w, h)
        ears.append((eye_aspect_ratio(px, EYE_L) + eye_aspect_ratio(px, EYE_R)) / 2)
        (x0, y0), (x1, y1) = np.clip(px.min(0), 0, None).astype(int), px.max(0).astype(int)
        areas.append(gray[y0:y1, x0:x1])
    # Focus is judged on faces, scaled to a common size so distance does not matter.
    norm = lambda a: cv2.resize(a, (400, max(8, round(400 * a.shape[0] / a.shape[1]))), interpolation=cv2.INTER_AREA)
    focus = max((cv2.Laplacian(norm(a), cv2.CV_64F).var() for a in areas if min(a.shape) > 8),
                default=cv2.Laplacian(gray, cv2.CV_64F).var())
    high, low = (gray >= 253).mean() * 100, (gray <= 2).mean() * 100
    flags = []
    if focus < blur_limit:
        flags.append("blurry")
    if any(e < ear_limit for e in ears):
        flags.append("eyes closed")
    if high > clip_limit:
        flags.append("overexposed")
    if low > clip_limit * 4:
        flags.append("underexposed")
    return {"path": str(path), "name": path.name, "focus": float(focus), "faces": len(faces),
            "ear": float(min(ears)) if ears else None, "high": float(high), "low": float(low),
            "flags": flags, "hash": phash(gray), "group": 0, "keep": not flags}


def cull(folder, progress=None, duplicate_distance=8, **limits):
    """Score a folder. In each duplicate group only the best frame stays marked as keep."""
    files, rows = list_images(folder), []
    for i, path in enumerate(files):
        if progress:
            progress(i, len(files), path.name)
        try:
            rows.append(inspect(path, **limits))
        except Exception as e:       # one unreadable file must not stop the folder
            rows.append({"path": str(path), "name": path.name, "focus": 0., "faces": 0, "ear": None, "high": 0.,
                         "low": 0., "flags": [f"unreadable: {e}"], "hash": None, "group": 0, "keep": False})
    group = 0
    for i, a in enumerate(rows):
        if a["group"] or a["hash"] is None:
            continue
        same = [b for b in rows[i + 1:] if b["hash"] is not None and not b["group"]
                and np.count_nonzero(a["hash"] != b["hash"]) <= duplicate_distance]
        if same:
            group += 1
            members = [a] + same
            best = max(members, key=lambda r: (not r["flags"], r["focus"]))
            for r in members:
                r["group"] = group
                if r is not best:
                    r["keep"] = False
                    r["flags"].append("duplicate")
    return rows
