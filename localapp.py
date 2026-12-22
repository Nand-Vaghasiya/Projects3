"""Loopback-only shell for three independent local workspaces."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parent


def store(name):
    root = Path(os.getenv("WORK_HOME", ROOT / ".local")) / name
    root.mkdir(exist_ok=True, parents=True)
    return root


@contextmanager
def database(name):
    db = sqlite3.connect(store(name) / "desk.sqlite", timeout=8)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def upload(file, limit=4_000_000):
    data = file.file.read(limit + 1)
    if not 0 < len(data) <= limit:
        raise HTTPException(422, f"Choose a nonempty file under {limit / 1e6:g} MB.")
    return data


def site(name, folder):
    app = FastAPI(title=name)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    @app.middleware("http")
    async def check(request, call_next):
        if request.method != "GET" and request.headers.get("x-local") != "review":
            return JSONResponse({"detail": "Use the local review client."}, 403)
        if int(request.headers.get("content-length", 0)) > 26_000_000:
            return JSONResponse({"detail": "Request too large."}, 413)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"detail": str(exc)[:220]}, 422)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(ROOT / folder / "index.html")

    @app.get("/desk.js", include_in_schema=False)
    def script():
        return FileResponse(ROOT / folder / "desk.js", media_type="text/javascript")

    @app.get("/health")
    def health():
        return {"service": name}

    app.mount("/ui", StaticFiles(directory=ROOT / "ui"))
    return app
