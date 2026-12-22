"""Pixel analysis. The diagram renderer never passes labels to the detector."""

import os
import subprocess
import time

import numpy as np
from scipy import ndimage as ndi

from localapp import store

from .onnx_detector import infer, weights
from .studio import FPS, H, W, baseline, features
from .track import track


def decode(path):
    # Transcode to a bounded, constant-rate RGB timeline before doing any tracking.
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(path),
        "-t",
        "15",
        "-an",
        "-vf",
        f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2",
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    try:
        raw = subprocess.run(cmd, capture_output=True, check=True, timeout=35).stdout
    except subprocess.SubprocessError as exc:
        raise ValueError("Cannot decode clip.") from exc
    if len(raw) < W * H * 3 * 3:
        raise ValueError("Clip is too short.")
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, H, W, 3)


def segment(frame, background):
    diff = np.max(np.abs(frame.astype(np.int16) - background), axis=2) > 36
    mask = ndi.binary_closing(ndi.binary_opening(diff, iterations=2), iterations=4)
    boxes = []
    for a, b in ndi.find_objects(ndi.label(mask)[0]):
        if a.stop - a.start > 115 and 44 < b.stop - b.start < 126:
            boxes.append([b.start, a.start, b.stop, a.stop])
    return boxes


def demo_detect(video):
    bg = np.median(video[::5], axis=0).astype(np.int16)
    boxes = [segment(im, bg) for im in video]
    tiles = [features(im, b) for im, seq in zip(video, boxes) for b in seq]
    if not tiles:
        raise ValueError("No illustrative workers located.")
    a = np.stack(tiles)
    if (store("ppe_chronicle") / "gear.pt").exists():
        from .train import predict

        scores = predict(a)
        name = "Illustration CNN"
    else:
        scores = np.stack(
            [clf.predict_proba(a.reshape(len(a), -1))[:, 1] for clf in baseline()],
            axis=1,
        )
        name = "Illustration baseline"

    def status(prob):
        return "present" if prob > 0.65 else "absent" if prob < 0.35 else "uncertain"

    pairs = iter(scores)
    frames = []
    for seq in boxes:
        rows = []
        for b in seq:
            h, v = next(pairs)
            rows.append(dict(box=b, helmet=status(h), vest=status(v)))
        frames.append(rows)
    return frames, name


def assign(detections):
    people = [
        dict(box=b, helmet="uncertain", vest="uncertain")
        for k, b, s in detections
        if k == "person"
    ]
    used = set()
    for k, b, s in sorted(detections, key=lambda d: -d[2]):
        if k == "person":
            continue
        part = k.split()[-1]
        x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        candidates = []
        for i, p in enumerate(people):
            l, t, r, base = p["box"]
            rel = (y - t) / (base - t)
            if l <= x <= r and (
                -0.12 <= rel <= 0.38 if part == "helmet" else 0.15 <= rel <= 0.85
            ):
                candidates.append((abs(x - (l + r) / 2) / (r - l), i))
        if candidates:
            _, i = min(candidates)
            if (i, part) not in used:
                people[i][part] = "absent" if k.startswith("no ") else "present"
                used.add((i, part))
    return people


def scan(path, synthetic):
    video = decode(path)
    then = time.perf_counter()
    if synthetic:
        frames, model = demo_detect(video)
    else:
        if not weights().exists():
            raise ValueError(
                "Install compatible PPE_ONNX weights to process external footage."
            )
        frames = [assign(infer(im)) for im in video]
        if os.getenv("CROP_MODEL"):
            from .crops import annotate

            for im, rows in zip(video, frames):
                annotate(im, rows)
        model = "YOLOv8m + YOLOX" if os.getenv("PERSON_ONNX") else "YOLOv8m · ONNX"
    track(frames, FPS)
    return dict(
        frames=frames,
        model=model,
        fps=FPS,
        width=W,
        height=H,
        analysis_fps=round(len(video) / (time.perf_counter() - then), 1),
        synthetic=synthetic,
    )
