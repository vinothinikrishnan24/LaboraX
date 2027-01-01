"""Health check response schemas."""

from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    application: str


class DbHealthResponse(BaseModel):
    status: str
    application: str
    db_connected: bool
    message: str
    version: str | None = None
