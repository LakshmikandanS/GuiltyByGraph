"""The web service. Each area of the product lives in its own router under ``chanakya.api``."""

from __future__ import annotations

import importlib
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from chanakya import db

log = logging.getLogger("chanakya")

ROUTERS = ("players", "cases", "runs", "daily", "duels", "live", "path", "progress", "professor", "demo")
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.connect()
    for hook in app.state.startup:
        result = hook()
        if hasattr(result, "__await__"):
            await result
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="CHANAKYA", version="0.1.0", lifespan=lifespan)
    app.state.startup = []
    app.state.missing = []

    for name in ROUTERS:
        full = f"chanakya.api.{name}"
        try:
            module = importlib.import_module(full)
        except ModuleNotFoundError as exc:
            if exc.name != full:
                raise
            app.state.missing.append(name)
            log.warning("router %s is not there yet", name)
            continue
        app.include_router(module.router)
        if hasattr(module, "on_startup"):
            app.state.startup.append(module.on_startup)

    @app.get("/api/v1/health")
    def health() -> dict:
        return {"ok": True, "missing": app.state.missing}

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict) and "error" in exc.detail:
            return JSONResponse(exc.detail, status_code=exc.status_code)
        body = {"error": {"code": "http", "message": str(exc.detail), "retry": False}}
        return JSONResponse(body, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def bad_input(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(p) for p in first.get("loc", [])[1:])
        body = {"error": {"code": "bad_input", "message": f"{where}: {first.get('msg', 'not valid')}", "retry": False}}
        return JSONResponse(body, status_code=422)

    if STATIC.exists():
        assets = STATIC / "assets"
        if assets.exists():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def web(path: str) -> FileResponse:
            if path.startswith(("api/", "ws/")):
                raise HTTPException(404, "Not found")
            target = (STATIC / path).resolve()
            if path and target.is_file() and STATIC.resolve() in target.parents:
                return FileResponse(target)
            return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
