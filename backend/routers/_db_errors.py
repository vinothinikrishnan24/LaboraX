"""Shared database error response helpers."""

from __future__ import annotations

from fastapi.responses import JSONResponse

OFFLINE_DB_PAYLOAD = {
    "detail": "Database unavailable. Offline mode is active.",
    "db_connected": False,
}


def db_unavailable_response() -> JSONResponse:
    """Return a clean HTTP 503 response without leaking secrets or tracebacks."""
    return JSONResponse(status_code=503, content=OFFLINE_DB_PAYLOAD)
