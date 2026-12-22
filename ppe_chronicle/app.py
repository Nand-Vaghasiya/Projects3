import json
import subprocess
import uuid
from typing import Literal

from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from localapp import database, site, store, upload

from .analysis import scan
from .onnx_detector import weights
from .studio import write_clip
from .track import incidents

app = site("PPE Chronicle", "ppe_chronicle")
DB = "ppe_chronicle"
with database(DB) as db:
    db.execute("CREATE TABLE IF NOT EXISTS clips(id TEXT PRIMARY KEY,scan TEXT)")
    db.execute(
        "CREATE TABLE IF NOT EXISTS reviews(clip TEXT, event TEXT, verdict TEXT, note TEXT, PRIMARY KEY(clip,event))"
    )


class Policy(BaseModel):
    zone: tuple[float, float, float, float] = (0.27, 0.48, 0.61, 0.94)
    seconds: float = 1.5


def path(key):
    try:
        name = uuid.UUID(key).hex
    except ValueError:
        raise HTTPException(404)
    return store(DB) / (name + ".mp4")


def details(key, policy):
    with database(DB) as db:
        data = db.execute("SELECT scan FROM clips WHERE id=?", (key,)).fetchone()
        if not data:
            raise HTTPException(404)
        report = json.loads(data[0])
        events = incidents(
            report["frames"],
            report["fps"],
            report["width"],
            report["height"],
            policy.zone,
            policy.seconds,
        )
        edits = {
            row["event"]: dict(row)
            for row in db.execute("SELECT * FROM reviews WHERE clip=?", (key,))
        }
    for event in events:
        code = f"{event['track']}-{event['rule']}-{event['start']}-{event['end']}"
        if event["rule"] == "Restricted zone":
            code += str(policy.zone)
        event.update(id=code, review=edits.get(code))
    return dict(
        id=key, events=events, policy=policy, external=weights().is_file(), **report
    )


@app.post("/demo")
def demo():
    key = uuid.uuid4().hex
    write_clip(path(key))
    return save(key, True)


def save(key, synthetic):
    try:
        report = scan(path(key), synthetic)
        with database(DB) as db:
            db.execute("INSERT INTO clips VALUES(?,?)", (key, json.dumps(report)))
    except Exception:
        path(key).unlink(missing_ok=True)
        raise
    return details(key, Policy())


@app.post("/upload")
def ingest(clip: UploadFile):
    if not weights().is_file():
        raise ValueError("External video requires the optional PPE detector.")
    raw = upload(clip, 24_000_000)
    if raw[4:8] != b"ftyp":
        raise ValueError("Choose an MP4 video.")
    key = uuid.uuid4().hex
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-protocol_whitelist",
                "pipe",
                "-f",
                "mov",
                "-i",
                "pipe:0",
                "-t",
                "15",
                "-vf",
                "fps=6,scale=800:450:force_original_aspect_ratio=decrease,pad=800:450:(ow-iw)/2:(oh-ih)/2",
                "-map_metadata",
                "-1",
                "-an",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(path(key)),
            ],
            input=raw,
            check=True,
            timeout=45,
        )
    except subprocess.SubprocessError as exc:
        path(key).unlink(missing_ok=True)
        raise ValueError("Cannot read video. Use a fast-start MP4.") from exc
    return save(key, False)


@app.get("/video/{key}")
def video(key: str):
    if not path(key).is_file():
        raise HTTPException(404)
    return FileResponse(path(key), media_type="video/mp4")


@app.post("/events/{key}")
def events(key: str, policy: Policy):
    return details(key, policy)


class Decision(Policy):
    event: str
    verdict: Literal["Confirmed", "False positive", "Uncertain"]
    note: str = Field(max_length=180)


@app.post("/decide/{key}")
def review(key: str, decision: Decision):
    policy = Policy(zone=decision.zone, seconds=decision.seconds)
    if not any(e["id"] == decision.event for e in details(key, policy)["events"]):
        raise ValueError("Recompute the event list.")
    with database(DB) as db:
        db.execute(
            "INSERT OR REPLACE INTO reviews VALUES(?,?,?,?)",
            (key, decision.event, decision.verdict, decision.note),
        )
    return details(key, policy)


@app.delete("/clips/{key}")
def remove(key: str):
    with database(DB) as db:
        db.execute("DELETE FROM reviews WHERE clip=?", (key,))
        db.execute("DELETE FROM clips WHERE id=?", (key,))
    path(key).unlink(missing_ok=True)
    return {"removed": True}
