"""Global motion assignment and per-track evidence windows."""

from collections import defaultdict

import numpy as np
from scipy.optimize import linear_sum_assignment

RULES = ("No helmet", "No vest", "Restricted zone")


def center(box):
    return np.array([(box[0] + box[2]) / 2, box[3]])


def track(frames, fps):
    live = {}
    serial = 0
    for i, people in enumerate(frames):
        live = {k: v for k, v in live.items() if i - v[0] <= max(1, round(0.55 * fps))}
        keys = list(live)
        if keys and people:
            costs = []
            for key in keys:
                last, pos, velocity = live[key]
                pred = pos + velocity * (i - last)
                costs.append([np.linalg.norm(center(p["box"]) - pred) for p in people])
            costs = np.asarray(costs)
            for a, b in zip(*linear_sum_assignment(np.where(costs > 75, 1e5, costs))):
                if costs[a, b] <= 75:
                    people[b]["id"] = keys[a]
        for p in people:
            if "id" not in p:
                serial += 1
                p["id"] = serial
            key = p["id"]
            pos = center(p["box"])
            last, old, vel = live.get(key, (i - 1, pos, np.zeros(2)))
            live[key] = (i, pos, 0.35 * vel + 0.65 * (pos - old) / (i - last))
    return frames


def incidents(frames, fps, width, height, zone, seconds):
    x1, y1, x2, y2 = zone
    if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1 and 0.25 <= seconds <= 10):
        raise ValueError("Invalid review zone or duration.")
    intervals = defaultdict(list)
    for i, persons in enumerate(frames):
        for p in persons:
            x, y = center(p["box"]) / [width, height]
            for rule, active in zip(
                RULES,
                [
                    p["helmet"] == "absent",
                    p["vest"] == "absent",
                    x1 <= x <= x2 and y1 <= y <= y2,
                ],
            ):
                if not active:
                    continue
                blocks = intervals[(p["id"], rule)]
                if blocks and blocks[-1][1] == i - 1:
                    blocks[-1][1] = i
                else:
                    blocks.append([i, i])
    out = []
    for (key, rule), spans in intervals.items():
        for a, b in spans:
            if (b - a + 1) / fps >= seconds:
                out.append(
                    dict(
                        track=key,
                        rule=rule,
                        start=a,
                        end=b,
                        seconds=round((b - a + 1) / fps, 2),
                    )
                )
    return sorted(out, key=lambda e: e["start"])
