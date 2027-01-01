"""Application configuration loaded from backend/.env and environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qsl, quote_plus, urlencode, urlsplit, urlunsplit

import certifi
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"
DATABASE_DIR = PROJECT_ROOT / "database"
SEED_CHEMICALS_PATH = DATABASE_DIR / "seed_chemicals.json"
ENV_PATH = BACKEND_DIR / ".env"

# Load backend/.env without overriding explicitly set environment variables.
load_dotenv(dotenv_path=ENV_PATH, override=False)

DEFAULT_CORS_ORIGINS = (
    "http://127.0.0.1:8000,"
    "http://localhost:8000,"
    "http://localhost,"
    "https://localhost,"
    "capacitor://localhost"
)

_INCOMPATIBLE_SSL_QUERY_KEYS = frozenset(
    {"ssl", "ssl-mode", "sslmode", "sslaccept", "ssl-ca"}
)


def _parse_int(value: str | None, default: int) -> int:
    if value is None or value.strip() == "":
        return default
    try:
        return int(value.strip())
    except ValueError:
        return default


def _parse_origins(raw: str) -> list[str]:
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or [item.strip() for item in DEFAULT_CORS_ORIGINS.split(",")]


def _normalize_database_url(raw_url: str) -> tuple[str, bool]:
    """Normalize mysql:// URLs for PyMySQL, strip unsupported SSL query flags, ensure utf8mb4."""
    url = raw_url.strip()
    if url.startswith("mysql://"):
        url = "mysql+pymysql://" + url[len("mysql://") :]

    parsed = urlsplit(url)
    had_ssl_flag = False
    filtered_params: list[tuple[str, str]] = []
    has_charset = False

    for key, val in parse_qsl(parsed.query, keep_blank_values=True):
        key_lower = key.lower()
        if key_lower in _INCOMPATIBLE_SSL_QUERY_KEYS:
            had_ssl_flag = True
            continue
        if key_lower == "charset":
            has_charset = True
        filtered_params.append((key, val))

    if not has_charset:
        filtered_params.append(("charset", "utf8mb4"))

    normalized = urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, urlencode(filtered_params), parsed.fragment)
    )
    return normalized, had_ssl_flag


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings for LaboraX backend."""

    app_name: str
    app_env: str
    app_host: str
    app_port: int
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    cors_origins: list[str]
    database_url_raw: str = ""
    db_ssl: str = "auto"
    db_ssl_ca: str = ""
    ai_provider: str = "auto"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    ai_rate_limit_per_min: int = 30
    ai_timeout_seconds: int = 12

    @property
    def gemini_configured(self) -> bool:
        """True when a non-empty Gemini API key is configured server-side."""
        return bool(self.gemini_api_key.strip())

    @property
    def effective_ai_mode(self) -> str:
        """Resolve active AI mode without ever exposing credentials."""
        provider = (self.ai_provider or "auto").strip().lower()
        if provider == "demo":
            return "demo"
        if provider in ("gemini", "auto") and self.gemini_configured:
            return "gemini"
        return "demo"

    @property
    def database_url(self) -> str:
        """Build a properly URL-encoded MySQL+PyMySQL SQLAlchemy connection URL."""
        if self.database_url_raw.strip():
            normalized, _ = _normalize_database_url(self.database_url_raw)
            return normalized
        user = quote_plus(self.db_user)
        password = quote_plus(self.db_password)
        host = self.db_host
        db_name = quote_plus(self.db_name)
        return (
            f"mysql+pymysql://{user}:{password}@{host}:{self.db_port}/{db_name}"
            "?charset=utf8mb4"
        )

    @property
    def _effective_db_host(self) -> str:
        if self.database_url_raw.strip():
            normalized, _ = _normalize_database_url(self.database_url_raw)
            return (urlsplit(normalized).hostname or "").lower()
        return self.db_host.strip().lower()

    @property
    def ssl_enabled(self) -> bool:
        """Determine whether TLS should be enabled for PyMySQL connections."""
        mode = (self.db_ssl or "auto").strip().lower()
        if mode in ("true", "1", "yes", "require", "required"):
            return True
        if mode in ("false", "0", "no", "disable", "disabled"):
            return False

        # Auto mode: enable TLS for TiDB Cloud hosts or DATABASE_URLs carrying SSL flags.
        had_ssl_flag = False
        if self.database_url_raw.strip():
            _, had_ssl_flag = _normalize_database_url(self.database_url_raw)
        return ("tidbcloud.com" in self._effective_db_host) or had_ssl_flag

    @property
    def ssl_connect_args(self) -> dict[str, str] | None:
        """Return PyMySQL SSL connect_args dict when TLS is enabled, else None."""
        if not self.ssl_enabled:
            return None
        ca_path = self.db_ssl_ca.strip() or certifi.where()
        return {"ca": ca_path}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings instance."""
    return Settings(
        app_name=os.getenv("APP_NAME", "LaboraX").strip() or "LaboraX",
        app_env=os.getenv("APP_ENV", "development").strip() or "development",
        app_host=os.getenv("APP_HOST", "127.0.0.1").strip() or "127.0.0.1",
        app_port=_parse_int(os.getenv("APP_PORT"), 8000),
        db_host=os.getenv("DB_HOST", "127.0.0.1").strip() or "127.0.0.1",
        db_port=_parse_int(os.getenv("DB_PORT"), 3306),
        db_name=os.getenv("DB_NAME", "laborax").strip() or "laborax",
        db_user=os.getenv("DB_USER", "root").strip() or "root",
        db_password=os.getenv("DB_PASSWORD", ""),
        cors_origins=_parse_origins(os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)),
        database_url_raw=os.getenv("DATABASE_URL", "").strip(),
        db_ssl=os.getenv("DB_SSL", "auto").strip() or "auto",
        db_ssl_ca=os.getenv("DB_SSL_CA", "").strip(),
        ai_provider=(os.getenv("AI_PROVIDER", "auto").strip().lower() or "auto"),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash",
        ai_rate_limit_per_min=max(1, _parse_int(os.getenv("AI_RATE_LIMIT_PER_MIN"), 30)),
        ai_timeout_seconds=max(3, _parse_int(os.getenv("AI_TIMEOUT_SECONDS"), 12)),
    )
