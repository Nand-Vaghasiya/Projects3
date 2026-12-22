"""Detect horizontal inline symbols, read labels, then trace visible runs."""

import io
import re
import shutil
import subprocess
from functools import lru_cache

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi
from sklearn.linear_model import LogisticRegression

from localapp import store

from .sheets import KINDS, symbol


def crop_feature(img):
    return 1 - np.asarray(img.resize((32, 32)), dtype=np.float32) / 255


def training(seed=37, n=125):
    rng = np.random.default_rng(seed)
    samples, targets = [], []
    for k in range(len(KINDS)):
        for _ in range(n):
            r = int(rng.integers(20, 31))
            patch = symbol(k, r, int(rng.integers(2, 5)))
            patch = patch.rotate(rng.uniform(-6, 6), fillcolor=255)
            box = Image.fromarray(255 - np.asarray(patch)).getbbox()
            pad = rng.integers(0, 4, 4)
            padded = patch.crop(
                (box[0] + pad[0], box[1] + pad[1], box[2] - pad[2], box[3] - pad[3])
            )
            a = crop_feature(
                padded.filter(ImageFilter.GaussianBlur(rng.uniform(0, 1.1)))
            )
            samples.append(a + rng.normal(0, 0.045, a.shape))
            targets.append(k)
    return np.float32(samples), np.array(targets)


@lru_cache
def baseline():
    x, y = training()
    return LogisticRegression(C=0.25, max_iter=250).fit(x.reshape(len(x), -1), y)


def classify(patches):
    x = np.stack([crop_feature(p) for p in patches])
    path = store("valveloom") / "symbols.pt"
    if path.exists():
        from .train import predict

        return predict(path, x), "PyTorch CNN"
    return baseline().predict_proba(x.reshape(len(x), -1)), "Logistic regression"


def locate(ink):
    # Remove long runs, then bridge the narrow cuts through glyphs.
    lines = ndi.binary_opening(ink, structure=np.ones((1, 50)))
    parts = ndi.binary_closing(ink & ~lines, structure=np.ones((7, 3)))
    labels, _ = ndi.label(parts, np.ones((3, 3)))
    boxes = []
    for ys, xs in ndi.find_objects(labels):
        w, h = xs.stop - xs.start, ys.stop - ys.start
        if 27 <= w <= 78 and 27 <= h <= 78 and 0.69 < w / h < 1.5:
            y = (ys.start + ys.stop) // 2
            if lines[max(0, y - 6) : y + 7, max(0, xs.start - 18) : xs.stop + 18].any():
                boxes.append((xs.start, ys.start, xs.stop, ys.stop))
    boxes.sort(key=lambda b: b[1])
    rows = []
    for b in boxes:
        if not rows or abs(b[1] - rows[-1][0][1]) > 16:
            rows.append([])
        rows[-1].append(b)
    return [b for row in rows for b in sorted(row)]


def tags(img, boxes):
    if not shutil.which("tesseract"):
        return [""] * len(boxes)
    strip = Image.new("L", (420, 128 * len(boxes)), 255)
    for i, (l, t, r, b) in enumerate(boxes):
        x, y = (l + r) // 2, (t + b) // 2
        patch = img.crop((x - 70, y - 85, x + 70, y - 36))
        strip.paste(patch.resize((350, 105)), (35, i * 128 + 10))
    raw = io.BytesIO()
    strip.save(raw, "PNG")
    result = subprocess.run(
        [
            "tesseract",
            "stdin",
            "stdout",
            "--psm",
            "6",
            "-c",
            "tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-",
            "tsv",
        ],
        input=raw.getvalue(),
        capture_output=True,
        timeout=30,
        check=True,
    )
    out = [""] * len(boxes)
    for line in result.stdout.decode().splitlines()[1:]:
        fields = line.split("\t")
        if len(fields) == 12 and fields[0] == "5":
            index = (int(fields[7]) + int(fields[9]) // 2) // 128
            if index < len(out):
                out[index] += fields[11]
    return [t if re.fullmatch(r"[A-Z]{1,5}-[0-9]{2,6}", t) else "" for t in out]


def trace(ink, boxes):
    edges = []
    for i, (_, y1, right, y2) in enumerate(boxes):
        y = (y1 + y2) // 2
        for j, (left, a, _, b) in sorted(enumerate(boxes), key=lambda p: p[1][0]):
            if left < right + 8 or abs(y - (a + b) // 2) > 6:
                continue
            segment = ink[y - 4 : y + 5, right + 3 : left - 3].any(axis=0)
            if segment.size and segment.mean() >= 0.975:
                edges.append([i, j])
            break
    return edges


def inspect(img):
    img = img.convert("L")
    ink = np.asarray(img) < 145
    boxes = locate(ink)
    if not 1 <= len(boxes) <= 60:
        raise ValueError(
            "Expected 1–60 horizontal symbols of width 27–78 px. Try the sample scale."
        )
    probs, method = classify([img.crop(b) for b in boxes])
    labels = tags(img, boxes)
    items = [
        dict(tag=t, kind=KINDS[int(p.argmax())], score=round(float(p.max()), 3), box=b)
        for b, t, p in zip(boxes, labels, probs)
    ]
    return dict(items=items, edges=trace(ink, boxes), method=method, size=img.size)
