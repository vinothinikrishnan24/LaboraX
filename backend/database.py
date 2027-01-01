"""SQLAlchemy 2.0 database engine, session management, and health check."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import get_settings


class Base(DeclarativeBase):
    """Base class for all LaboraX SQLAlchemy ORM models."""


settings = get_settings()

connect_args: dict[str, Any] = {
    "connect_timeout": 10 if settings.ssl_enabled else 3,
}
if settings.ssl_connect_args is not None:
    connect_args["ssl"] = settings.ssl_connect_args

# Engine creation does NOT open a TCP connection immediately, so importing this
# module or starting FastAPI succeeds cleanly even when MySQL is not installed.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=1800,
    future=True,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """Yield a scoped SQLAlchemy session and always close it cleanly."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connection() -> dict[str, Any]:
    """Verify MySQL connectivity without raising or leaking credentials.

    Returns:
        {"connected": bool, "message": str, "version": str | None}
    """
    try:
        with engine.connect() as conn:
            row = conn.execute(text("SELECT VERSION()")).fetchone()
            version = str(row[0]) if row and row[0] is not None else None
            return {
                "connected": True,
                "message": "Connected to MySQL database successfully.",
                "version": version,
            }
    except (OperationalError, InterfaceError):
        return {
            "connected": False,
            "message": "Database unavailable. Offline mode is active.",
            "version": None,
        }
    except SQLAlchemyError:
        return {
            "connected": False,
            "message": "Database check failed. Verify MySQL setup and backend/.env.",
            "version": None,
        }
    except Exception:
        return {
            "connected": False,
            "message": "Database unavailable. Offline mode is active.",
            "version": None,
        }
