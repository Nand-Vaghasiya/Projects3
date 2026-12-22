"""One inspection per immutable drawing. Updates append versioned snapshots."""

import csv
import io
import json
import re
import subprocess
import uuid
from collections import Counter

import xlsxwriter
from fastapi import HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image
from pydantic import BaseModel, Field

from localapp import database, site, upload

from .sheets import KINDS, register, sheet
from .vision import inspect

app = site("ValveLoom", "valveloom")
DB = "valveloom"
with database(DB) as db:
    db.execute(
        "CREATE TABLE IF NOT EXISTS drawings(id TEXT PRIMARY KEY, image BLOB, payload TEXT)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS changes(id TEXT, rev INT, state TEXT, PRIMARY KEY(id,rev))"
    )


def read_register(text):
    src = csv.DictReader(io.StringIO(text))
    if src.fieldnames != ["tag", "kind"]:
        raise ValueError("CSV must start with tag,kind")
    ref = {}
    for row in src:
        tag = (row["tag"] or "").strip().upper()
        if (
            len(ref) >= 500
            or tag in ref
            or not re.fullmatch("[A-Z0-9/-]{1,32}", tag)
            or row["kind"] not in KINDS
        ):
            raise ValueError("Check for duplicate IDs, unknown kinds or invalid tags.")
        ref[tag] = row["kind"]
    return ref


def reconcile(items, reference):
    counts = Counter(i["tag"] for i in items)
    for i in items:
        tag = i["tag"]
        i["expected"] = reference.get(tag)
        if not tag:
            flag = "Read tag"
        elif counts[tag] > 1:
            flag = "Duplicate"
        elif reference and tag not in reference:
            flag = "Unlisted"
        elif reference and i["kind"] != reference[tag]:
            flag = "Type conflict"
        elif i["score"] < 0.8 and not i.get("edited"):
            flag = "Low score"
        else:
            flag = "Matched" if reference else "Unverified"
        i["status"] = flag
    return sorted(set(reference) - counts.keys())


def read(db, key):
    drawing = db.execute("SELECT payload FROM drawings WHERE id=?", (key,)).fetchone()
    if not drawing:
        raise HTTPException(404, "Unknown inspection.")
    data = json.loads(drawing[0])
    latest = db.execute(
        "SELECT rev,state FROM changes WHERE id=? ORDER BY rev DESC LIMIT 1", (key,)
    ).fetchone()
    if latest:
        data["rev"], data["items"] = latest[0], json.loads(latest[1])
    data["missing"] = reconcile(data["items"], data["reference"])
    data["counts"] = Counter(i["kind"] for i in data["items"])
    return data


def record(img, ref):
    key = uuid.uuid4().hex
    data = dict(id=key, rev=0, reference=ref, kinds=KINDS, **inspect(img))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    with database(DB) as db:
        db.execute(
            "INSERT INTO drawings VALUES(?,?,?)",
            (key, buf.getvalue(), json.dumps(data)),
        )
        return read(db, key)


@app.post("/sample")
def sample():
    return record(sheet()[0], read_register(register()))


@app.get("/example/{name}")
def example(name: str):
    if name == "register.csv":
        return Response(register(), media_type="text/csv")
    buf = io.BytesIO()
    sheet()[0].save(buf, "PNG")
    return Response(buf.getvalue(), media_type="image/png")


@app.post("/inspect")
def analyze(drawing: UploadFile, register_file: UploadFile | None = None):
    raw = upload(drawing)
    refs = (
        read_register(upload(register_file, 100000).decode("utf-8-sig"))
        if register_file
        else {}
    )
    try:
        if raw.startswith(b"%PDF"):
            raw = subprocess.run(
                ["pdftoppm", "-singlefile", "-scale-to", "1120", "-png", "-"],
                input=raw,
                capture_output=True,
                timeout=12,
                check=True,
            ).stdout
        im = Image.open(io.BytesIO(raw), formats=["PNG", "JPEG"])
        if im.width * im.height > 6_000_000:
            raise ValueError("Use a drawing under six megapixels.")
        im = im.convert("L")
    except (OSError, subprocess.SubprocessError, Image.DecompressionBombError) as exc:
        raise ValueError(
            "Cannot render sheet. Use a PNG, JPEG or first page PDF."
        ) from exc
    return record(im, refs)


@app.get("/sheet/{key}")
def image(key: str):
    with database(DB) as db:
        row = db.execute("SELECT image FROM drawings WHERE id=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404)
        return Response(row[0], media_type="image/png")


class Edit(BaseModel):
    rev: int
    index: int
    tag: str = Field(pattern=r"^[A-Z0-9/-]{1,32}$")
    kind: str
    reason: str = Field(min_length=1, max_length=150)


@app.post("/review/{key}")
def edit(key: str, change: Edit):
    with database(DB) as db:
        db.execute("BEGIN IMMEDIATE")
        current = read(db, key)
        if current["rev"] != change.rev:
            raise HTTPException(409, "Drawing changed. Reload before editing.")
        items = current["items"]
        if (
            change.kind not in KINDS
            or not 0 <= change.index < len(items)
            or not change.reason.strip()
        ):
            raise ValueError("Invalid change.")
        items[change.index].update(
            kind=change.kind, tag=change.tag, edited=True, reason=change.reason
        )
        db.execute(
            "INSERT INTO changes VALUES(?,?,?)",
            (key, change.rev + 1, json.dumps(items)),
        )
        return read(db, key)


@app.get("/result/{key}")
def result(key: str):
    with database(DB) as db:
        return read(db, key)


@app.get("/report/{key}")
def export(key: str):
    with database(DB) as db:
        r = read(db, key)
    buf = io.BytesIO()
    with xlsxwriter.Workbook(
        buf, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}
    ) as book:
        title = book.add_format(
            {"bg_color": "#14384A", "font_color": "white", "bold": True}
        )

        def table(name, header, rows):
            s = book.add_worksheet(name)
            s.freeze_panes(1, 0)
            s.set_column(0, len(header) - 1, 24)
            s.write_row(0, 0, header, title)
            for i, row in enumerate(rows, 1):
                s.write_row(i, 0, row)

        items = r["items"]
        table(
            "Preliminary MTO",
            ["Component", "Detected quantity", "Needs review"],
            [
                (k, v, sum(i["status"] != "Matched" and i["kind"] == k for i in items))
                for k, v in r["counts"].items()
            ],
        )
        table(
            "Register",
            ["Tag", "Component", "Expected", "Original score", "Status", "Last edit"],
            [
                [
                    i.get(k)
                    for k in ("tag", "kind", "expected", "score", "status", "reason")
                ]
                for i in items
            ],
        )
        table(
            "Connections",
            ["End A", "End B"],
            [(items[a]["tag"], items[b]["tag"]) for a, b in r["edges"]],
        )
        table(
            "Missing",
            ["Tag", "Expected"],
            [(tag, r["reference"][tag]) for tag in r["missing"]],
        )
    return Response(
        buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename=preliminary-r{r['rev']}.xlsx"
        },
    )
