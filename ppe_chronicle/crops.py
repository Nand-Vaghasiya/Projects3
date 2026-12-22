"""Additional camera experiment trained from explicit Construction-PPE annotations.

No absence by default: a missing annotation has zero loss weight. This model is
independent of the illustration classifier. Crops use normalized person boxes.
"""

import argparse
import io
import os
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import torch
from PIL import Image
from torch import nn

from .analysis import assign
from .benchmark import NAMES


def crop(image, box):
    l, t, r, b = box
    h = b - t
    region = image.crop(
        (
            int(l),
            int(t - 0.07 * h),
            max(int(l) + 1, int(r)),
            max(int(t) + 1, int(t + 0.76 * h)),
        )
    )
    return (
        np.asarray(region.resize((48, 80)), dtype=np.float32).transpose(2, 0, 1) / 255
    )


def labeled(archive, split):
    rows = []
    with ZipFile(archive) as z:
        names = set(z.namelist())
        for path in sorted(names):
            if f"images/{split}/" not in path or not path.lower().endswith(
                (".jpg", ".png", ".jpeg")
            ):
                continue
            source = path.replace("images/", "labels/").rsplit(".", 1)[0] + ".txt"
            if source not in names:
                continue
            img = Image.open(io.BytesIO(z.read(path))).convert("RGB")
            w, h = img.size
            boxes = []
            for row in z.read(source).decode().splitlines():
                if not row.strip():
                    continue
                k, x, y, a, b = map(float, row.split())
                if k in NAMES:
                    box = [
                        (x - a / 2) * w,
                        (y - b / 2) * h,
                        (x + a / 2) * w,
                        (y + b / 2) * h,
                    ]
                    boxes.append((NAMES[k], box, 1.0))
            for person in assign(boxes):
                bits = [
                    {"absent": 1, "present": 0, "uncertain": -1}[person[k]]
                    for k in ("helmet", "vest")
                ]
                if max(bits) >= 0:
                    rows.append((crop(img, person["box"]), bits))
    if not rows:
        raise ValueError("No labeled torso or head crops.")
    return [torch.tensor(np.stack(col), dtype=torch.float32) for col in zip(*rows)]


def net():
    layers = []
    c = 3
    for out in (16, 32, 48):
        layers.extend(
            (
                nn.Conv2d(c, out, 3, padding=1),
                nn.BatchNorm2d(out),
                nn.ReLU(),
                nn.MaxPool2d(2),
            )
        )
        c = out
    return nn.Sequential(
        *layers,
        nn.AdaptiveAvgPool2d((5, 3)),
        nn.Flatten(),
        nn.Dropout(0.25),
        nn.Linear(720, 2),
    )


def train(archive, output):
    torch.set_num_threads(2)
    torch.manual_seed(813)
    x, y = labeled(archive, "train")
    xt, yt = labeled(archive, "val")
    print("Crop rows train / val", len(y), len(yt))
    model = net()
    opt = torch.optim.AdamW(model.parameters(), lr=0.001)
    weight = (y == 0).sum(0) / (y == 1).sum(0).clamp(min=1)
    for epoch in range(8):
        for batch in torch.randperm(len(y)).split(48):
            a = x[batch]
            if torch.rand(()) < 0.5:
                a = a.flip(-1)
            a = (a * (0.85 + 0.3 * torch.rand(len(a), 1, 1, 1))).clamp(0, 1)
            targets = y[batch]
            raw = nn.functional.binary_cross_entropy_with_logits(
                model(a), targets.clamp(0, 1), pos_weight=weight, reduction="none"
            )
            loss = raw[targets >= 0].mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), output)
    with torch.inference_mode():
        scores = torch.cat([model.eval()(b).sigmoid() for b in xt.split(48)])
    for j, part in enumerate(["helmet", "vest"]):
        valid = yt[:, j] >= 0
        gold = yt[valid, j] == 1
        pred = scores[valid, j] >= 0.5
        print(
            "Crop absence",
            part,
            "valid",
            len(gold),
            "positive",
            int(gold.sum()),
            "tp",
            int((pred & gold).sum()),
            "fp",
            int((pred & ~gold).sum()),
            "tn",
            int((~pred & ~gold).sum()),
            "fn",
            int((~pred & gold).sum()),
        )


@lru_cache
def trained():
    model = net()
    model.load_state_dict(
        torch.load(os.environ["CROP_MODEL"], map_location="cpu", weights_only=True)
    )
    return model.eval()


def annotate(rgb, people):
    if people:
        img = Image.fromarray(rgb)
        a = np.stack([crop(img, p["box"]) for p in people])
        with torch.inference_mode():
            scores = trained()(torch.tensor(a)).sigmoid().numpy()
        for person, row in zip(people, scores):
            person["absence_scores"] = {
                k: round(float(v), 3) for k, v in zip(("helmet", "vest"), row)
            }
    return people


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive")
    parser.add_argument("checkpoint", type=Path)
    opts = parser.parse_args()
    train(opts.archive, opts.checkpoint)
