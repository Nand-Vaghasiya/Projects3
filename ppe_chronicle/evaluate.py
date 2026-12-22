"""Measure on separately generated crops and an encoded clip. No real-site claims."""

import tempfile
from pathlib import Path

import numpy as np
from sklearn.metrics import precision_recall_fscore_support

from localapp import store

from .analysis import scan
from .studio import baseline, render, samples, write_clip


def run():
    a, y = [np.array(v) for v in zip(*samples(7000, 400))]
    if (store("ppe_chronicle") / "gear.pt").exists():
        from .train import predict

        pred = predict(a) > 0.5
    else:
        pred = np.array([m.predict(a.reshape(len(a), -1)) for m in baseline()]).T
    print(
        "P/R/F1 per class (helmet, vest)",
        precision_recall_fscore_support(y, pred, average=None)[:3],
    )
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "clip.mp4"
        write_clip(path, 177)
        result = scan(path, True)
        matches = correct = found = 0
        tracks = [set(), set()]
        for i, people in enumerate(result["frames"]):
            found += len(people)
            for j, (l, t, r, b, h, v) in enumerate(render(177, i)[1]):
                for person in people:
                    if np.max(np.abs(np.array(person["box"]) - [l, t, r, b])) < 18:
                        matches += 1
                        tracks[j].add(person["id"])
                        correct += int(
                            person["helmet"] == ("present" if h else "absent")
                        )
                        correct += int(person["vest"] == ("present" if v else "absent"))
                        break
        print(
            result["model"],
            "Found",
            found,
            "Matched",
            matches,
            "of 144",
            "Correct attributes",
            correct,
            "of 288",
            "Track ids",
            tracks,
            "Analysis fps",
            result["analysis_fps"],
        )


if __name__ == "__main__":
    run()
