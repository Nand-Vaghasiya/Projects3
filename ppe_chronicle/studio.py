"""Generate a repeatable fixed-camera clip with no real worker imagery."""

import random
import subprocess
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

W, H, FPS, LENGTH = 800, 450, 6, 12


def worker(hat, vest, seed, stride=0):
    rng = random.Random(seed)
    im = Image.new("RGBA", (88, 172))
    d = ImageDraw.Draw(im)
    coat = rng.choice(["#233954", "#324d68", "#3c465c", "#475663"])
    skin = rng.choice(["#aa6648", "#df9c7c", "#804e39", "#c88762"])
    for s in (-1, 1):
        foot = 44 + 15 * s + stride * s
        d.line((44 + 12 * s, 95, foot, 161), fill="#162c3e", width=19)
        d.rounded_rectangle((foot - 9, 156, foot + 14, 169), 4, "#0b1928")
        d.line((44 + 21 * s, 52, 44 + 34 * s, 98), fill=coat, width=14)
        d.ellipse((44 + 34 * s - 6, 94, 44 + 34 * s + 6, 108), fill=skin)
    d.rounded_rectangle((18, 42, 70, 110), 9, coat)
    if vest:
        d.rounded_rectangle(
            (19, 43, 69, 105), 6, rng.choice(["#ff963c", "#cde836", "#ffbb28"])
        )
        for x in (31, 57):
            d.rectangle((x - 3, 44, x + 3, 85), fill="#f5f4d8")
        for y in (76, 90):
            d.rectangle((20, y, 68, y + 5), fill="#f9f2d8")
        d.line((44, 45, 44, 104), fill=coat, width=2)
    d.rectangle((38, 34, 50, 49), fill=skin)
    d.ellipse((27, 6, 61, 43), fill=skin)
    d.pieslice((26, 3, 62, 37), 180, 360, fill="#382f2e")
    if hat:
        color = rng.choice(["#ffba2f", "#f5f6e7", "#ffd51e"])
        d.pieslice((23, 1, 65, 38), 180, 360, fill=color)
        d.rounded_rectangle((20, 16, 68, 21), 2, color)
        d.rectangle((41, 2, 47, 15), fill="#e3a142")
    return im


def render(seed, i):
    img = Image.new("RGB", (W, H), "#aebfc4")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 152), fill="#8199a3")
    for x in range(0, W, 50):
        d.line((x, 0, x, 152), fill="#728a97", width=3)
    for y in [33, 62, 96]:
        d.rectangle((0, y, W, y + 11), fill="#516d7a")
        d.rectangle((0, y, W, y + 3), fill="#d5dfe0")
        for x in [100, 340, 580, 725]:
            d.rectangle((x, y - 3, x + 8, y + 14), fill="#364e58")
    for x in range(-500, 1200, 170):
        d.line((400 + (x - 400) * 0.65, 153, x, 450), fill="#90a5ac", width=2)
    for y in [209, 290, 400]:
        d.line((0, y, W, y), fill="#90a5ac", width=2)
    for x in range(0, W, 54):
        d.rectangle((x, 415, x + 34, 423), fill="#f8de8d")
    d.rectangle((0, 138, W, 154), fill="#405a68")
    gt = []
    for n, (cx, base, hat, vest) in enumerate(
        [(72 + 5 * i, 345, False, True), (729 - 3 * i, 400, True, i < 21 or i > 48)]
    ):
        gt.append([cx - 44, base - 172, cx + 44, base, hat, vest])
        tile = worker(hat, vest, seed + n, round(6 * np.sin(i * 0.7)))
        img.paste(tile, (cx - 44, base - 172), tile)
    return np.asarray(img), gt


def write_clip(path, seed=91):
    proc = subprocess.Popen(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{W}x{H}",
            "-r",
            str(FPS),
            "-i",
            "pipe:0",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(path),
        ],
        stdin=subprocess.PIPE,
    )
    try:
        for i in range(FPS * LENGTH):
            proc.stdin.write(render(seed, i)[0].tobytes())
    finally:
        proc.stdin.close()
        if proc.wait(timeout=30):
            raise ValueError("Could not encode demo video.")


def features(rgb, box):
    l, t, r, b = map(int, box)
    patch = Image.fromarray(rgb).crop((l, t, r, b)).resize((16, 32))
    return np.asarray(patch, dtype=np.float32).transpose(2, 0, 1) / 255


def samples(start, count):
    rng = random.Random(start)
    for n in range(start, start + count):
        hat, vest = bool(n % 2), bool(n // 2 % 2)
        bg = Image.new(
            "RGB", (112, 196), tuple(rng.randint(115, 210) for _ in range(3))
        )
        sprite = worker(hat, vest, n, rng.randint(-6, 6))
        bg.paste(sprite, (12, 12), sprite)
        box = [v + rng.randint(-4, 4) for v in [15, 14, 97, 182]]
        yield features(np.asarray(bg), box), [hat, vest]


@lru_cache
def baseline():
    from sklearn.linear_model import LogisticRegression

    x, y = map(np.array, zip(*samples(1200, 480)))
    return [LogisticRegression(C=0.5).fit(x.reshape(len(x), -1), col) for col in y.T]
