"""Optional second detector for people. Keep gear observations from the PPE model."""

import os
from functools import lru_cache

import numpy as np


@lru_cache
def session():
    import onnxruntime as ort

    settings = ort.SessionOptions()
    settings.intra_op_num_threads = 2
    return ort.InferenceSession(
        os.environ["PERSON_ONNX"], settings, providers=["CPUExecutionProvider"]
    )


def people(rgb, threshold=0.38):
    import cv2

    h, w = rgb.shape[:2]
    ratio = 640 / max(w, h)
    a, b = int(w * ratio), int(h * ratio)
    frame = np.full((640, 640, 3), 114, np.float32)
    frame[:b, :a] = cv2.resize(rgb[:, :, ::-1], (a, b))
    model = session()
    data = frame.transpose(2, 0, 1)[None].copy()
    raw = model.run(None, {model.get_inputs()[0].name: data})[0][0]
    if raw.shape != (8400, 85):
        raise ValueError("Expected a 640px raw COCO YOLOX model.")
    boxes = []
    scores = []
    start = 0
    for step in (8, 16, 32):
        width = 640 // step
        subset = raw[start : start + width**2]
        start += width**2
        probability = subset[:, 4] * subset[:, 5]
        for n in np.flatnonzero(probability >= threshold):
            x, y = (subset[n, :2] + [n % width, n // width]) * step / ratio
            dx, dy = np.exp(subset[n, 2:4]) * step / ratio
            boxes.append([float(x - dx / 2), float(y - dy / 2), float(dx), float(dy)])
            scores.append(float(probability[n]))
    output = []
    if boxes:
        for i in np.asarray(cv2.dnn.NMSBoxes(boxes, scores, threshold, 0.5)).flatten():
            l, t, dx, dy = boxes[i]
            clipped = [max(0, l), max(0, t), min(w, l + dx), min(h, t + dy)]
            if clipped[0] < clipped[2] and clipped[1] < clipped[3]:
                output.append(("person", clipped, scores[i]))
    return output
