"""
LaboraX Database Connection Test Utility.

Reads DB_* settings from D:\\Lab app\\LaboraX\\backend\\.env (zero hardcoded
passwords), connects via SQLAlchemy + PyMySQL, runs SELECT VERSION() and
SHOW TABLES, and prints clear, beginner-friendly diagnostics without raw
tracebacks.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import quote_plus

try:
    from dotenv import load_dotenv
except ImportError:
    print("[ERROR] python-dotenv is not installed in this Python environment.")
    print("        Run using LaboraX's virtual environment:")
    print(r'        "D:\Lab app\LaboraX\.venv\Scripts\python.exe" "D:\Lab app\LaboraX\database\test_connection.py"')
    sys.exit(1)

try:
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import OperationalError, InterfaceError, SQLAlchemyError
except ImportError:
    print("[ERROR] SQLAlchemy (or PyMySQL) is not installed in this Python environment.")
    print("        Run using LaboraX's virtual environment:")
    print(r'        "D:\Lab app\LaboraX\.venv\Scripts\python.exe" "D:\Lab app\LaboraX\database\test_connection.py"')
    sys.exit(1)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / "backend" / ".env"

PLACEHOLDER_PASSWORDS = {"CHANGE_ME_LOCALLY", "YOUR_PASSWORD_HERE", "change_me"}


def load_db_config() -> dict[str, str]:
    """Load DB_* variables from backend/.env without embedding secrets."""
    if not ENV_PATH.exists():
        print(f"[WARNING] Environment file not found: {ENV_PATH}")
        print("          Copy backend/.env.example to backend/.env and set your MySQL password.")
    else:
        load_dotenv(dotenv_path=ENV_PATH, override=False)

    return {
        "host": os.getenv("DB_HOST", "127.0.0.1").strip() or "127.0.0.1",
        "port": os.getenv("DB_PORT", "3306").strip() or "3306",
        "name": os.getenv("DB_NAME", "laborax").strip() or "laborax",
        "user": os.getenv("DB_USER", "root").strip() or "root",
        "password": os.getenv("DB_PASSWORD", ""),
    }


def print_setup_guidance(cfg: dict[str, str], reason: str) -> None:
    """Print clear next steps when MySQL is unavailable or misconfigured."""
    print(f"[FAIL] Could not connect to MySQL: {reason}")
    print()
    print("LaboraX MySQL troubleshooting steps:")
    print("  1. Make sure MySQL 8.x Server is installed and its Windows service is running.")
    print("     Check in PowerShell: Get-Service *mysql*")
    print(f"  2. Confirm host/port ({cfg['host']}:{cfg['port']}) and database '{cfg['name']}' exist.")
    print("     Import schema via MySQL Workbench: D:\\Lab app\\LaboraX\\database\\schema.sql")
    print(f"  3. Update DB_USER / DB_PASSWORD in: {ENV_PATH}")
    if not cfg["password"] or cfg["password"] in PLACEHOLDER_PASSWORDS:
        print("     Note: DB_PASSWORD is empty or still set to a placeholder value.")
    print("  4. Verify connectivity again with:")
    print(r'     "D:\Lab app\LaboraX\.venv\Scripts\python.exe" "D:\Lab app\LaboraX\database\test_connection.py"')
    print()
    print("Note: LaboraX's web calculators and offline chemical database still work")
    print("      in Offline Mode even while MySQL is stopped or not installed.")


def main() -> int:
    cfg = load_db_config()

    print("=== LaboraX MySQL Connection Check ===")
    print(f"Config file : {ENV_PATH} ({'found' if ENV_PATH.exists() else 'missing'})")
    print(f"Target      : {cfg['user']}@{cfg['host']}:{cfg['port']}/{cfg['name']}")
    if not cfg["password"] or cfg["password"] in PLACEHOLDER_PASSWORDS:
        print("Password    : [placeholder or empty — set DB_PASSWORD in backend/.env]")
    else:
        print("Password    : [configured]")
    print()

    try:
        port_int = int(cfg["port"])
    except ValueError:
        print(f"[FAIL] Invalid DB_PORT value '{cfg['port']}'. Expected an integer such as 3306.")
        return 1

    encoded_user = quote_plus(cfg["user"])
    encoded_password = quote_plus(cfg["password"])
    encoded_db = quote_plus(cfg["name"])
    url = (
        f"mysql+pymysql://{encoded_user}:{encoded_password}"
        f"@{cfg['host']}:{port_int}/{encoded_db}?charset=utf8mb4"
    )

    engine = None
    try:
        engine = create_engine(
            url,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 3},
        )
        with engine.connect() as conn:
            version = conn.execute(text("SELECT VERSION()")).scalar()
            tables = [row[0] for row in conn.execute(text("SHOW TABLES")).fetchall()]

            print(f"[OK] Connected to MySQL server successfully!")
            print(f"MySQL version : {version}")
            print(f"Database      : {cfg['name']}")
            if tables:
                print(f"Tables ({len(tables)})    : {', '.join(tables)}")
                expected = {"chemicals", "calculation_history", "saved_templates", "user_settings"}
                missing = sorted(expected - set(tables))
                if missing:
                    print(f"[WARN] Missing expected tables: {', '.join(missing)}")
                    print("       Import D:\\Lab app\\LaboraX\\database\\schema.sql to create them.")
                else:
                    counts = {}
                    for table in sorted(expected):
                        counts[table] = conn.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar()
                    print(
                        "Row counts    : "
                        + ", ".join(f"{name}={count}" for name, count in counts.items())
                    )
            else:
                print("Tables (0)    : none found yet.")
                print("                Import D:\\Lab app\\LaboraX\\database\\schema.sql in MySQL Workbench.")
            return 0
    except (OperationalError, InterfaceError) as exc:
        code = None
        orig = getattr(exc, "orig", None)
        if orig is not None and getattr(orig, "args", None):
            code = orig.args[0]
        if code == 1045:
            reason = "Access denied (check DB_USER and DB_PASSWORD in backend/.env)."
        elif code == 1049:
            reason = f"Unknown database '{cfg['name']}' (import database/schema.sql first)."
        elif code in (2003, 2002):
            reason = f"Server unreachable at {cfg['host']}:{port_int} (is MySQL 8.x running?)."
        else:
            reason = f"Database server error ({code or 'connection failed'}). Check service status and credentials."
        print_setup_guidance(cfg, reason)
        return 1
    except ModuleNotFoundError:
        print_setup_guidance(cfg, "PyMySQL driver is not installed. Run pip install -r backend/requirements.txt.")
        return 1
    except SQLAlchemyError:
        print_setup_guidance(cfg, "Unexpected SQLAlchemy connection failure. Verify backend/.env settings.")
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
