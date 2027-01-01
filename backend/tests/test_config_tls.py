"""Unit tests for cloud DATABASE_URL normalization and TiDB Cloud TLS settings."""

from __future__ import annotations

import certifi

from backend.config import Settings, _normalize_database_url


def _make_settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "app_name": "LaboraX",
        "app_env": "test",
        "app_host": "127.0.0.1",
        "app_port": 8000,
        "db_host": "127.0.0.1",
        "db_port": 3306,
        "db_name": "laborax",
        "db_user": "root",
        "db_password": "",
        "cors_origins": ["http://localhost:8000"],
        "database_url_raw": "",
        "db_ssl": "auto",
        "db_ssl_ca": "",
    }
    defaults.update(overrides)
    return Settings(**defaults)  # type: ignore[arg-type]


def test_mysql_scheme_normalized_to_pymysql_with_utf8mb4() -> None:
    raw = "mysql://user:p%40ss@db.example.com:4000/laborax"
    normalized, had_ssl = _normalize_database_url(raw)
    assert normalized == "mysql+pymysql://user:p%40ss@db.example.com:4000/laborax?charset=utf8mb4"
    assert had_ssl is False


def test_incompatible_ssl_query_params_stripped_and_flagged() -> None:
    raw = (
        "mysql://user:pass@db.example.com:4000/laborax"
        "?ssl=true&ssl-mode=VERIFY_IDENTITY&sslmode=require&sslaccept=strict&ssl-ca=/tmp/ca.pem&connect_timeout=5"
    )
    normalized, had_ssl = _normalize_database_url(raw)
    assert had_ssl is True
    assert normalized.startswith("mysql+pymysql://user:pass@db.example.com:4000/laborax?")
    for stripped in ("ssl=", "ssl-mode=", "sslmode=", "sslaccept=", "ssl-ca="):
        assert stripped not in normalized
    assert "connect_timeout=5" in normalized
    assert "charset=utf8mb4" in normalized


def test_tidbcloud_host_auto_enables_tls() -> None:
    cfg = _make_settings(
        db_host="gateway01.us-east-1.prod.aws.tidbcloud.com",
        db_port=4000,
        db_ssl="auto",
    )
    assert cfg.ssl_enabled is True
    assert cfg.ssl_connect_args == {"ca": certifi.where()}

    cfg_url = _make_settings(
        database_url_raw="mysql://u:p@gateway01.ap-south-1.prod.aws.tidbcloud.com:4000/laborax",
        db_ssl="auto",
    )
    assert cfg_url.ssl_enabled is True
    assert cfg_url.ssl_connect_args == {"ca": certifi.where()}
    assert cfg_url.database_url.startswith("mysql+pymysql://")


def test_ssl_flag_in_database_url_auto_enables_tls() -> None:
    cfg = _make_settings(
        database_url_raw="mysql://u:p@custom.mysql.host:3306/laborax?ssl-mode=REQUIRED",
        db_ssl="auto",
    )
    assert cfg.ssl_enabled is True
    assert "ssl-mode" not in cfg.database_url
    assert "charset=utf8mb4" in cfg.database_url


def test_localhost_and_loopback_stay_non_tls_in_auto_mode() -> None:
    for host in ("127.0.0.1", "localhost"):
        cfg = _make_settings(db_host=host, db_ssl="auto")
        assert cfg.ssl_enabled is False
        assert cfg.ssl_connect_args is None


def test_explicit_db_ssl_overrides_and_custom_ca() -> None:
    cfg_off = _make_settings(
        db_host="gateway01.us-east-1.prod.aws.tidbcloud.com",
        db_ssl="false",
    )
    assert cfg_off.ssl_enabled is False
    assert cfg_off.ssl_connect_args is None

    cfg_on = _make_settings(
        db_host="127.0.0.1",
        db_ssl="true",
        db_ssl_ca="/etc/ssl/certs/isrgrootx1.pem",
    )
    assert cfg_on.ssl_enabled is True
    assert cfg_on.ssl_connect_args == {"ca": "/etc/ssl/certs/isrgrootx1.pem"}
