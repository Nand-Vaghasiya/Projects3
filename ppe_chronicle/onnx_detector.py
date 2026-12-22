"""Opt-in, independently implemented YOLOv8 output reader for a user-supplied ONNX file."""

import os
from functools import lru_cache
from pathlib import Path

import numpy as np

from localapp import store

NAMES = {3: "helmet", 8: "no helmet", 10: "no vest", 11: "person", 13: "vest"}


def weights():
    return Path(os.getenv("PPE_ONNX", store("ppe_chronicle") / "ppe.onnx"))


@lru_cache
def session():
    import onnxruntime as ort

    settings = ort.SessionOptions()
    settings.intra_op_num_threads = 2
    runner = ort.InferenceSession(
        str(weights()), settings, providers=["CPUExecutionProvider"]
    )
    return runner


def infer(rgb, confidence=0.38):
    import cv2

    runner = session()
    inp = runner.get_inputs()[0]
    side = inp.shape[-1] if isinstance(inp.shape[-1], int) else 640
    h, w = rgb.shape[:2]
    scale = min(side / w, side / h)
    width, height = round(w * scale), round(h * scale)
    x, y = (side - width) // 2, (side - height) // 2
    data = np.full((side, side, 3), 114, np.uint8)
    data[y : y + height, x : x + width] = cv2.resize(rgb, (width, height))
    tensor = data.transpose(2, 0, 1)[None].astype(np.float32) / 255
    raw = runner.run(None, {inp.name: tensor})[0][0]
    if raw.shape[0] != 18:
        raise ValueError("Expected a raw 14-class YOLOv8 output.")
    labels = raw[4:].argmax(axis=0)
    scores = raw[4:].max(axis=0)
    output = []
    for cls, name in NAMES.items():
        mask = (labels == cls) & (scores >= confidence)
        box = raw[:4, mask].T.copy()
        if not len(box):
            continue
        box[:, :2] -= box[:, 2:] / 2
        box[:, :2] -= [x, y]
        box /= scale
        for idx in np.asarray(
            cv2.dnn.NMSBoxes(box.tolist(), scores[mask].tolist(), confidence, 0.45)
        ).flatten():
            l, t, a, b = box[idx]
            coords = [
                max(0, float(l)),
                max(0, float(t)),
                min(w, float(l + a)),
                min(h, float(t + b)),
            ]
            if coords[2] > coords[0] and coords[3] > coords[1]:
                output.append((name, coords, float(scores[mask][idx])))
    if os.getenv("PERSON_ONNX"):
        from .person import people

        output = [d for d in output if d[0] != "person"] + people(rgb)
    return output


if __name__ == "__main__":
    print("Model classes", session().get_modelmeta().custom_metadata_map.get("names"))
    print(
        "PPE detector",
        session().get_outputs()[0].shape,
        infer(np.full((360, 640, 3), 127, np.uint8)),
    )
