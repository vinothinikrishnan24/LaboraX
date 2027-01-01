"""Health check API endpoints."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from backend.config import get_settings
from backend.database import check_db_connection
from backend.schemas.health import DbHealthResponse, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return service health status regardless of MySQL availability."""
    settings = get_settings()
    return HealthResponse(status="ok", application=settings.app_name)


@router.get(
    "/health/db",
    response_model=DbHealthResponse,
    responses={503: {"model": DbHealthResponse}},
)
def database_health_check() -> JSONResponse | DbHealthResponse:
    """Check MySQL database connectivity and return 200 (connected) or 503 (offline)."""
    settings = get_settings()
    result = check_db_connection()
    payload = DbHealthResponse(
        status="ok" if result["connected"] else "unavailable",
        application=settings.app_name,
        db_connected=bool(result["connected"]),
        message=str(result["message"]),
        version=result.get("version"),
    )
    if result["connected"]:
        return payload
    return JSONResponse(status_code=503, content=payload.model_dump())
