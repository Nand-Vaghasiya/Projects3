import os
from typing import Literal

from fastapi import Form, UploadFile
from pydantic import BaseModel, Field

from localapp import database, site, upload

from .catalog import DB, add, diff, index, init, parse, passages
from .search import answer

init()
app = site("RevisionQuay", "revisionquay")


@app.get("/issues")
def issues():
    return dict(
        issues=index(),
        generator=os.getenv("GENERATOR", "extract"),
        embeddings=os.getenv("EMBEDDINGS", "lexical"),
    )


@app.get("/read/{code}/{rev}")
def read(code: str, rev: int):
    return passages(code, rev)


@app.get("/diff/{code}/{old}/{new}")
def compare(code: str, old: int, new: int):
    return diff(code, old, new)


@app.post("/issue")
def ingest(
    file: UploadFile,
    code: str = Form(pattern="^[A-Z][A-Z0-9-]{1,24}$"),
    rev: int = Form(ge=1, le=9999),
    title: str = Form(min_length=2, max_length=90),
    state: Literal["released", "draft"] = Form(),
):
    with database(DB) as db:
        add(db, code, rev, title, state, parse(file.filename, upload(file)))
    return issues()


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=400)
    code: str = Field(default="", max_length=25)


@app.post("/ask")
def ask(data: Ask):
    return answer(data.question, data.code)
