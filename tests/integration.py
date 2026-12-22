"""Opt-in model and MP4 integration check for the CPU job."""

import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from ppe_chronicle.app import app
from ppe_chronicle.crops import annotate
from ppe_chronicle.studio import render, write_clip

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        rgb, boxes = render(10, 0)
        scores = annotate(rgb, [{"box": b[:4]} for b in boxes])
        assert all(0 <= s <= 1 for p in scores for s in p["absence_scores"].values())
        path = Path(folder) / "demo.mp4"
        write_clip(path)
        client = TestClient(app, headers={"X-Local": "review"})
        data = (
            client.post("/upload", files={"clip": ("demo.mp4", path.read_bytes())})
            .raise_for_status()
            .json()
        )
        assert (
            len(data["frames"]) == 72
            and not data["synthetic"]
            and "YOLOX" in data["model"]
        )
        print("External pipeline processed 72 test frames; no accuracy estimate.")
