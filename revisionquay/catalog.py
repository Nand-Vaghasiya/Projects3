"""Immutable issue history. The latest release wins independently for each family."""

import io
import re
import sqlite3

from localapp import database

DB = "revisionquay"
SEED = [
    (
        "DOC-17",
        1,
        "Document control",
        "released",
        [
            "1.1 Drawing transmittals require form DC-11. Submit one PDF copy to document control.",
            "1.2 Retain the superseded revision for 30 days in the project archive.",
            "2.1 The package owner signs the issue register before release.",
        ],
    ),
    (
        "DOC-17",
        2,
        "Document control",
        "released",
        [
            "1.1 Drawing transmittals require form DC-24. Attach the signed revision register.",
            "1.2 Retain the superseded revision for 90 days in the project archive.",
            "2.1 The package owner signs the issue register before release.",
            "2.2 Record the drawing number, revision and discipline in each file name.",
        ],
    ),
    (
        "DOC-17",
        3,
        "Document control",
        "draft",
        ["1.1 Drawing transmittals require form DC-99. Submit a second copy."],
    ),
    (
        "MAT-08",
        1,
        "Material register",
        "released",
        [
            "3.1 Procurement returns incomplete material lists to the piping lead.",
            "3.2 A valve register entry must include its equipment tag, nominal size and material code.",
            "3.3 Attach a supplier certificate to each material substitution request.",
        ],
    ),
    (
        "INS-41",
        1,
        "Inspection records",
        "released",
        [
            "5.1 Inspection photographs require a visible asset tag and a date stamp.",
            "5.2 Upload the inspection report to the turnover folder within five working days.",
            "5.3 The quality lead reviews missing or duplicate asset tags.",
        ],
    ),
    (
        "PKG-20",
        1,
        "Vendor handover",
        "released",
        [
            "4.1 Vendor handover packages must include the approved index and a signed cover sheet.",
            "4.2 Route missing vendor drawings to the package coordinator.",
        ],
    ),
]


def add(db, code, rev, title, state, pages):
    clauses = []
    for page, body in enumerate(pages, 1):
        for line in body.splitlines():
            line = " ".join(line.split())
            if not line:
                continue
            m = re.fullmatch(r"([0-9]+(?:\.[0-9]+)*)[.)]?\s+(.+)", line)
            ref, text = m.groups() if m else (f"p{page}-{len(clauses) + 1}", line)
            if len(text) > 900 or any(c[0] == ref for c in clauses):
                raise ValueError(
                    "Use unique clause numbers and lines under 900 characters."
                )
            clauses.append((ref, page, text))
    if not 1 <= len(clauses) <= 150:
        raise ValueError("Supply 1–150 nonempty lines.")
    if not db.in_transaction:
        db.execute("BEGIN IMMEDIATE")
    if db.execute("SELECT COUNT(*) FROM clauses").fetchone()[0] + len(clauses) > 1400:
        raise ValueError("Local index full.")
    try:
        db.execute("INSERT INTO issues VALUES(?,?,?,?)", (code, rev, title, state))
        db.executemany(
            "INSERT INTO clauses VALUES(?,?,?,?,?)",
            [(code, rev, *row) for row in clauses],
        )
    except sqlite3.IntegrityError as exc:
        raise ValueError(
            "This issue already exists. Use a different revision."
        ) from exc


def init():
    with database(DB) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS issues(code TEXT, rev INT, title TEXT, state TEXT, PRIMARY KEY(code,rev));
        CREATE TABLE IF NOT EXISTS clauses(code TEXT, rev INT, ref TEXT, page INT, body TEXT, PRIMARY KEY(code,rev,ref));
        CREATE VIEW IF NOT EXISTS current_issues AS SELECT code,MAX(rev) AS rev
          FROM issues WHERE state='released' GROUP BY code;
        """)
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM issues").fetchone():
            for code, rev, title, state, lines in SEED:
                add(db, code, rev, title, state, ["\n".join(lines)])


def parse(name, data):
    if name.lower().endswith(".pdf"):
        from pypdf import PdfReader

        try:
            pdf = PdfReader(io.BytesIO(data))
            if pdf.is_encrypted or len(pdf.pages) > 20:
                raise ValueError()
            return [p.extract_text() for p in pdf.pages]
        except Exception as exc:
            raise ValueError("Use an unencrypted text PDF of up to 20 pages.") from exc
    if not name.lower().endswith((".md", ".txt")):
        raise ValueError("Use TXT, Markdown or text PDF.")
    return [data.decode("utf-8-sig")]


def index():
    with database(DB) as db:
        return [
            dict(r)
            for r in db.execute("""
          SELECT i.*, c.rev IS NOT NULL AS active,
           (SELECT COUNT(*) FROM clauses s WHERE s.code=i.code AND s.rev=i.rev) AS total
          FROM issues i LEFT JOIN current_issues c USING(code,rev) ORDER BY code,rev DESC""")
        ]


def passages(code="", rev=None):
    with database(DB) as db:
        where = (
            " JOIN current_issues USING(code,rev)" if rev is None else " WHERE rev=?"
        )
        rows = db.execute(
            "SELECT * FROM clauses JOIN issues USING(code,rev)"
            + where
            + " ORDER BY code,clauses.rowid",
            () if rev is None else (rev,),
        )
        return [dict(r) for r in rows if not code or r["code"] == code]


def diff(code, old, new):
    a, b = [{c["ref"]: c["body"] for c in passages(code, r)} for r in (old, new)]
    if not a or not b or old >= new:
        raise ValueError("Select two issues in ascending order.")
    return [
        dict(
            ref=k,
            before=a.get(k),
            after=b.get(k),
            change="Added" if k not in a else "Removed" if k not in b else "Changed",
        )
        for k in dict.fromkeys([*a, *b])
        if a.get(k) != b.get(k)
    ]
