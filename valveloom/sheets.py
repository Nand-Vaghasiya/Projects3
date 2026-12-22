"""Procedural, simplified symbols. Coordinates and labels are evaluation truth only."""

import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

KINDS = ["Gate valve", "Ball valve", "Check valve", "Pump", "Strainer"]
PREFIX = ["GV", "BV", "CV", "P", "ST"]


def symbol(kind, r=25, pen=3):
    img = Image.new("L", (2 * r + 1, 2 * r + 1), 255)
    d = ImageDraw.Draw(img)
    a = 2 * r
    if kind in (0, 1):
        d.line([(1, 3), (a - 1, a - 3), (a - 1, 3), (1, a - 3), (1, 3)], 0, pen)
        if kind == 1:
            d.ellipse((r - 9, r - 9, r + 9, r + 9), 255, 0, pen)
    elif kind == 2:
        d.line([(1, 3), (a - 2, r), (1, a - 3), (1, 3)], 0, pen)
        d.line((a - 2, 3, a - 2, a - 3), 0, pen)
    elif kind == 3:
        d.ellipse((0, 0, a, a), 255, 0, pen)
        d.line([(r - 7, 9), (a - 5, r), (r - 7, a - 9), (r - 7, 9)], 0, pen)
    else:
        d.polygon([(1, r), (r, 1), (a - 1, r), (r, a - 1)], 255, 0, pen)
        d.line((r, 2, r, a - 2), 0, pen)
    return img


def sheet(seed=42, degrade=False):
    rng = random.Random(seed)
    img = Image.new("L", (1120, 470), 255)
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype("DejaVuSansMono-Bold.ttf", 22)
    truth = []
    offset = rng.randrange(-10, 10)
    for row, y in enumerate([115 + offset, 320 - offset]):
        d.line((40, y, 1080, y), 0, 3)
        for i, k in enumerate(rng.sample(range(5), 5)):
            x = 132 + i * 213 + rng.randrange(-12, 12)
            r = rng.randint(22, 28)
            img.paste(symbol(k, r, rng.choice([2, 3, 4])), (x - r, y - r))
            tag = f"{PREFIX[k]}-{101 + row * 100 + i}"
            d.text((x, y - 60), tag, 0, font=font, anchor="mm")
            truth.append(dict(tag=tag, kind=KINDS[k], x=x, y=y))
    if degrade:
        a = np.asarray(img.filter(ImageFilter.GaussianBlur(0.85)), float)
        noise = np.random.default_rng(seed).normal(0, 13, a.shape)
        img = Image.fromarray(np.clip(a + noise, 0, 255).astype("uint8"))
    return img, truth


def register():
    rows = sheet()[1]
    rows[2]["kind"] = "Pump" if rows[2]["kind"] != "Pump" else "Gate valve"
    rows[-1]["tag"] = "GV-399"
    return "tag,kind\n" + "".join(r["tag"] + "," + r["kind"] + "\n" for r in rows)
