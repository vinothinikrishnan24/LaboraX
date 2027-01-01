"""LaboraX FastAPI application factory and static frontend server."""

from __future__ import annotations

import math
import mimetypes
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError

from backend.config import FRONTEND_DIR, get_settings
from backend.routers import ai, calculators, chemicals, health, history, settings as settings_router, templates
from backend.routers._db_errors import db_unavailable_response

# Ensure correct MIME types on Windows (Registry can map .js to text/plain).
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("application/json", ".json")


def _safe_frontend_file(relative_path: str) -> Path | None:
    """Resolve a path inside FRONTEND_DIR safely, preventing directory traversal."""
    root = FRONTEND_DIR.resolve()
    if not root.exists():
        return None
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    if candidate.is_file():
        return candidate
    return None


def _sanitize_validation_value(value: Any) -> Any:
    """Recursively sanitize validation error payloads for strict RFC 8259 JSON."""
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
        return value
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, dict):
        return {str(k): _sanitize_validation_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_validation_value(item) for item in value]
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    return str(value)


DEFAULT_CORS_ORIGIN_REGEX = (
    r"^https://(laborax-xi|laborax(-[a-z0-9]+)*-vinothinikrishnan24)\.vercel\.app$"
)


def create_app() -> FastAPI:
    """Create and configure the LaboraX FastAPI application."""
    cfg = get_settings()
    raw_regex = os.getenv("CORS_ORIGIN_REGEX")
    cors_origin_regex = (
        DEFAULT_CORS_ORIGIN_REGEX if raw_regex is None else (raw_regex.strip() or None)
    )

    app = FastAPI(
        title=cfg.app_name,
        description="Scientific laboratory problem-solving API and web host for LaboraX.",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_origin_regex=cors_origin_regex,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Starlette's JSONResponse encodes with allow_nan=False; sanitize non-finite
        # floats (NaN/Infinity/-Infinity), bytes, and non-JSON objects so 422 never turns into 500.
        return JSONResponse(
            status_code=422,
            content={"detail": _sanitize_validation_value(list(exc.errors()))},
        )

    @app.exception_handler(OperationalError)
    @app.exception_handler(InterfaceError)
    async def handle_db_offline(_request: Request, _exc: Exception) -> JSONResponse:
        return db_unavailable_response()

    # Register API routers under /api.
    app.include_router(health.router, prefix="/api")
    app.include_router(calculators.router, prefix="/api")
    app.include_router(chemicals.router, prefix="/api")
    app.include_router(history.router, prefix="/api")
    app.include_router(templates.router, prefix="/api")
    app.include_router(settings_router.router, prefix="/api")
    app.include_router(ai.router, prefix="/api")

    @app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        index_file = _safe_frontend_file("index.html")
        if index_file is None:
            raise HTTPException(
                status_code=404,
                detail="Frontend index.html not found.",
            )
        return FileResponse(index_file, media_type="text/html")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend_or_spa(full_path: str) -> FileResponse:
        # Never swallow unknown /api/* routes into the SPA fallback.
        normalized = full_path.lstrip("/")
        if normalized == "api" or normalized.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")

        asset_file = _safe_frontend_file(normalized)
        if asset_file is not None:
            media_type, _ = mimetypes.guess_type(str(asset_file))
            return FileResponse(asset_file, media_type=media_type)

        # Avoid serving index.html for missing static asset requests with file extensions.
        if "." in Path(normalized).name:
            raise HTTPException(status_code=404, detail="Asset not found.")

        index_file = _safe_frontend_file("index.html")
        if index_file is None:
            raise HTTPException(status_code=404, detail="Frontend index.html not found.")
        return FileResponse(index_file, media_type="text/html")

    return app


app = create_app()
