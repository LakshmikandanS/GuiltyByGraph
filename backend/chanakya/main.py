"""The web service: one process, one database file, one address for the pages, the API and the live connection."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from chanakya import db
from chanakya.api import routes, sockets
from chanakya.engine import gate, meaning, model
from chanakya.engine.guard import Leak
from chanakya.play import classroom, duels

log = logging.getLogger("chanakya")
STATIC = Path(__file__).parent / "static"


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    db.connect()
    meaning.ready()
    await gate.close_failing_cases()
    tasks = [asyncio.create_task(duels.clockwork()), asyncio.create_task(classroom.clockwork()), asyncio.create_task(model.keep_ready())]
    yield
    for task in tasks:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="CHANAKYA", version="0.2.0", lifespan=lifespan, docs_url=None, redoc_url=None)
app.include_router(routes.router)
app.include_router(sockets.router)


def _error(status: int, code: str, message: str, retry: bool = False) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message, "retry": retry}}, status_code=status)


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(exc.detail, status_code=exc.status_code)
    return _error(exc.status_code, "http", str(exc.detail))


@app.exception_handler(RequestValidationError)
async def bad_input(_: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    return _error(422, "bad_input", f"{'.'.join(str(p) for p in first.get('loc', [])[1:])}: {first.get('msg', 'not valid')}")


@app.exception_handler(Leak)
async def leak(_: Request, __: Leak) -> JSONResponse:
    return _error(500, "stopped", "The witness is thinking. Your question is saved.", True)


if (STATIC / "assets").exists():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def web(path: str) -> FileResponse:
    if path.startswith(("api/", "ws/")):
        raise HTTPException(404, "Not found")
    target = (STATIC / path).resolve()
    if path and target.is_file() and STATIC.resolve() in target.parents:
        return FileResponse(target, headers={"Cache-Control": "public, max-age=86400"})
    if not (STATIC / "index.html").exists():
        raise HTTPException(503, "The pages are not built yet. Run: npm run build, in the frontend folder.")
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})
