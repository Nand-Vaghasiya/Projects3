"""Cross-dataset detector check. Reads the original Construction-PPE ZIP in memory by member."""

import argparse
import hashlib
import random
from collections import Counter
from io import BytesIO
from zipfile import ZipFile

import numpy as np
from PIL import Image

from .onnx_detector import infer

NAMES = {0: "helmet", 2: "vest", 5: "person", 6: "no helmet", 11: "no vest"}


def iou(a, b):
    def area(box):
        return max(0, box[2] - box[0]) * max(0, box[3] - box[1])

    cross = area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])
    return cross / max(1e-9, area(a) + area(b) - cross)


def evaluate(archive, count):
    truth, found, hit = Counter(), Counter(), Counter()
    with ZipFile(archive) as z:
        paths = set(z.namelist())
        pairs = []
        for p in sorted(paths):
            if "images/val/" in p and p.lower().endswith((".png", ".jpg", ".jpeg")):
                label = (
                    p.replace("images/val/", "labels/val/").rsplit(".", 1)[0] + ".txt"
                )
                if label in paths:
                    pairs.append((p, label))
        if not pairs:
            raise ValueError("Expected images/val and labels/val.")
        selection = random.Random(164).sample(pairs, min(count, len(pairs)))
        print(
            "Validation sample",
            len(selection),
            "of",
            len(pairs),
            hashlib.sha256(str(selection).encode()).hexdigest(),
        )
        for path, label in selection:
            img = Image.open(BytesIO(z.read(path))).convert("RGB")
            w, h = img.size
            targets = []
            for row in z.read(label).decode().splitlines():
                if not row.strip():
                    continue
                k, x, y, a, b = map(float, row.split())
                if k in NAMES:
                    truth[NAMES[k]] += 1
                    targets.append(
                        (
                            NAMES[k],
                            [
                                (x - a / 2) * w,
                                (y - b / 2) * h,
                                (x + a / 2) * w,
                                (y + b / 2) * h,
                            ],
                        )
                    )
            for name, box, score in sorted(infer(np.asarray(img)), key=lambda x: -x[2]):
                found[name] += 1
                overlap, j = max(
                    ((iou(box, t), i) for i, (s, t) in enumerate(targets) if name == s),
                    default=(0, -1),
                )
                if overlap >= 0.5:
                    targets.pop(j)
                    hit[name] += 1
    for name in NAMES.values():
        print(
            "Detection",
            name,
            "truth",
            truth[name],
            "predictions",
            found[name],
            "hits",
            hit[name],
        )
    if not sum(truth.values()) or not sum(found.values()):
        raise ValueError("Check class mapping and model.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--count", type=int, default=40)
    args = parser.parse_args()
    evaluate(args.path, args.count)
