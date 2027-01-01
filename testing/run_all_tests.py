"""LaboraX end-to-end automated test orchestrator and report generator.

Usage (from D:\\Lab app\\LaboraX):
    .venv\\Scripts\\python.exe testing\\run_all_tests.py
    .venv\\Scripts\\python.exe testing\\run_all_tests.py --skip-e2e
    .venv\\Scripts\\python.exe testing\\run_all_tests.py --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import html
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TESTING_DIR = ROOT / "testing"
REPORT_DIR = Path(os.environ.get("LABORAX_REPORT_DIR", str(TESTING_DIR / "reports")))
VECTORS_PATH = TESTING_DIR / "test_vectors.json"
SCREENSHOT_DIR = REPORT_DIR / "screenshots"

LAYER_ORDER = [
    "smoke",
    "backend",
    "db_crud",
    "db_mysql_live",
    "android",
    "frontend",
    "e2e",
]

LAYER_LABELS = {
    "smoke": "Smoke",
    "backend": "Backend API",
    "db_crud": "DB ORM CRUD",
    "db_mysql_live": "MySQL Live",
    "android": "Android Parity",
    "frontend": "Frontend Unit",
    "e2e": "Playwright E2E",
}


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        return int(sock.getsockname()[1])


def check_tcp_open(host: str, port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def wait_for_health(base_url: str, timeout_s: float = 15.0) -> bool:
    deadline = time.monotonic() + timeout_s
    health_url = f"{base_url.rstrip('/')}/api/health"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=1.5) as resp:
                if resp.status == 200:
                    payload = json.loads(resp.read().decode("utf-8"))
                    if payload.get("status") == "ok":
                        return True
        except (urllib.error.URLError, OSError, json.JSONDecodeError, ValueError):
            pass
        time.sleep(0.25)
    return False


def run_version_cmd(cmd: list[str]) -> str | None:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
        )
        out = (proc.stdout or proc.stderr or "").strip()
        if proc.returncode == 0 and out:
            return out.splitlines()[0].strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def detect_chrome() -> str:
    candidates = [
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        candidates.append(str(Path(local_app) / r"Google\Chrome\Application\chrome.exe"))
    for path in candidates:
        if path and Path(path).exists():
            return f"Available ({path})"
    return "Not found"


def collect_environment() -> dict[str, Any]:
    mysql_bin = shutil.which("mysql")
    mysql_port = check_tcp_open("127.0.0.1", 3306)
    java_bin = shutil.which("java")
    adb_bin = shutil.which("adb")
    android_sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    return {
        "os": platform.platform(),
        "python": sys.version.split()[0],
        "python_executable": sys.executable,
        "node": run_version_cmd(["node", "-v"]) or "Not found",
        "capacitor_cli": run_version_cmd(["npx.cmd", "--no-install", "cap", "--version"]) or "Not found",
        "chrome": detect_chrome(),
        "mysql_cli": mysql_bin or "Not installed",
        "mysql_port_3306": "Listening" if mysql_port else "Closed / unreachable",
        "java": java_bin or "Not installed",
        "adb": adb_bin or "Not installed",
        "android_sdk": android_sdk or "Not configured",
    }


def start_ephemeral_server(port: int) -> subprocess.Popen[str]:
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def stop_server(proc: subprocess.Popen[str] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass


def load_vectors_index() -> dict[str, dict[str, Any]]:
    if not VECTORS_PATH.exists():
        return {}
    try:
        data = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    index: dict[str, dict[str, Any]] = {}
    for key, val in data.items():
        if isinstance(val, list):
            for item in val:
                if isinstance(item, dict) and item.get("id"):
                    index[str(item["id"])] = item
    return index


def fmt_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value)


def normalize_status(raw: Any) -> str:
    text = str(raw or "").strip().upper()
    if text in {"PASS", "PASSED", "OK"}:
        return "PASS"
    if text in {"SKIP", "SKIPPED"}:
        return "SKIP"
    return "FAIL"


def tail_text(text: str, max_chars: int = 400) -> str:
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return cleaned
    return "..." + cleaned[-max_chars:]


def execute_layer(
    layer: str,
    cmd: list[str],
    report_file: Path,
    env: dict[str, str],
) -> dict[str, Any]:
    if report_file.exists():
        try:
            report_file.unlink()
        except OSError:
            pass

    print(f"  Running [{LAYER_LABELS.get(layer, layer)}] -> {' '.join(cmd)}")
    started = time.monotonic()
    exit_code = -1
    combined_out = ""
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
        )
        exit_code = proc.returncode
        combined_out = "\n".join(part for part in (proc.stdout, proc.stderr) if part).strip()
    except subprocess.TimeoutExpired as exc:
        combined_out = f"Timed out after {exc.timeout}s"
    except OSError as exc:
        combined_out = f"Failed to launch command: {exc}"
    elapsed = round(time.monotonic() - started, 3)

    if report_file.exists():
        try:
            payload = json.loads(report_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            payload = {
                "layer": layer,
                "duration_s": elapsed,
                "cases": [
                    {
                        "id": f"{layer.upper()}-REPORT",
                        "layer": layer,
                        "feature": "Layer report JSON parse",
                        "input": str(report_file.name),
                        "expected": "Valid JSON report",
                        "actual": f"Parse error: {exc}",
                        "status": "FAIL",
                        "notes": tail_text(combined_out),
                    }
                ],
            }
    else:
        payload = {
            "layer": layer,
            "duration_s": elapsed,
            "cases": [
                {
                    "id": f"{layer.upper()}-EXEC",
                    "layer": layer,
                    "feature": "Layer execution",
                    "input": " ".join(cmd),
                    "expected": f"Emit {report_file.name} and exit 0",
                    "actual": f"exit_code={exit_code}, missing {report_file.name}",
                    "status": "FAIL",
                    "notes": tail_text(combined_out),
                }
            ],
        }

    cases: list[dict[str, Any]] = []
    for item in payload.get("cases", []):
        if not isinstance(item, dict):
            continue
        cases.append(
            {
                "id": str(item.get("id", "UNKNOWN")),
                "layer": str(item.get("layer") or layer),
                "feature": str(item.get("feature", "")),
                "input": fmt_value(item.get("input", "")),
                "expected": fmt_value(item.get("expected", "")),
                "actual": fmt_value(item.get("actual", "")),
                "status": normalize_status(item.get("status")),
                "notes": str(item.get("notes", "") or ""),
            }
        )

    if exit_code != 0 and not any(c["status"] == "FAIL" for c in cases):
        cases.append(
            {
                "id": f"{layer.upper()}-EXIT",
                "layer": layer,
                "feature": "Subprocess exit code",
                "input": " ".join(cmd),
                "expected": "exit_code=0",
                "actual": f"exit_code={exit_code}",
                "status": "FAIL",
                "notes": tail_text(combined_out),
            }
        )

    if not cases:
        cases.append(
            {
                "id": f"{layer.upper()}-EMPTY",
                "layer": layer,
                "feature": "Layer emitted cases",
                "input": str(report_file.name),
                "expected": ">= 1 test case",
                "actual": "0 cases emitted",
                "status": "FAIL" if exit_code != 0 else "SKIP",
                "notes": tail_text(combined_out),
            }
        )

    duration = payload.get("duration_s")
    if not isinstance(duration, (int, float)):
        duration = elapsed

    counts = {"pass": 0, "fail": 0, "skip": 0}
    for c in cases:
        counts[c["status"].lower()] += 1

    print(
        f"    -> {counts['pass']} pass | {counts['fail']} fail | {counts['skip']} skip "
        f"({float(duration):.2f}s, exit={exit_code})"
    )

    return {
        "layer": layer,
        "label": LAYER_LABELS.get(layer, layer),
        "command": " ".join(cmd),
        "exit_code": exit_code,
        "duration_s": round(float(duration), 3),
        "pass": counts["pass"],
        "fail": counts["fail"],
        "skip": counts["skip"],
        "total": len(cases),
        "cases": cases,
    }


def make_skipped_layer(layer: str, reason: str) -> dict[str, Any]:
    case = {
        "id": f"{layer.upper()}-SKIPPED",
        "layer": layer,
        "feature": LAYER_LABELS.get(layer, layer),
        "input": "--skip-e2e",
        "expected": "Skipped by CLI flag",
        "actual": reason,
        "status": "SKIP",
        "notes": reason,
    }
    return {
        "layer": layer,
        "label": LAYER_LABELS.get(layer, layer),
        "command": "(skipped via --skip-e2e)",
        "exit_code": 0,
        "duration_s": 0.0,
        "pass": 0,
        "fail": 0,
        "skip": 1,
        "total": 1,
        "cases": [case],
    }


def run_existing_backend_tests(env: dict[str, str]) -> dict[str, Any]:
    cmd = [sys.executable, "-m", "pytest", str(ROOT / "backend" / "tests"), "-q"]
    started = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        out = "\n".join(part for part in (proc.stdout, proc.stderr) if part).strip()
        summary_line = next(
            (ln.strip() for ln in reversed(out.splitlines()) if re.search(r"\b(passed|failed|skipped|error)\b", ln)),
            tail_text(out, 160),
        )
        return {
            "command": " ".join(cmd),
            "exit_code": proc.returncode,
            "duration_s": round(time.monotonic() - started, 3),
            "summary": summary_line,
            "passed": proc.returncode == 0,
        }
    except (OSError, subprocess.SubprocessError) as exc:
        return {
            "command": " ".join(cmd),
            "exit_code": -1,
            "duration_s": round(time.monotonic() - started, 3),
            "summary": f"Could not run backend/tests: {exc}",
            "passed": False,
        }


def natural_id_key(test_id: str) -> tuple[str, int, str]:
    match = re.match(r"^([A-Za-z_]+)-(\d+)(.*)$", test_id)
    if match:
        return (match.group(1), int(match.group(2)), match.group(3))
    return (test_id, 999999, "")


def build_cross_layer_matrix(
    cases: list[dict[str, Any]],
    vectors_index: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for c in cases:
        tid = c["id"]
        grouped.setdefault(tid, {}).setdefault(c["layer"], []).append(c)

    def combine_status(items: list[dict[str, Any]]) -> str | None:
        if not items:
            return None
        statuses = {x["status"] for x in items}
        if "FAIL" in statuses:
            return "FAIL"
        if "PASS" in statuses:
            return "PASS"
        return "SKIP"

    rows: list[dict[str, Any]] = []
    for tid in sorted(grouped.keys(), key=natural_id_key):
        by_layer = grouped[tid]
        # Include any canonical vector ID or any ID appearing across multiple layers
        if tid not in vectors_index and len(by_layer) < 2:
            continue
        vec = vectors_index.get(tid, {})
        sample = next(iter(next(iter(by_layer.values()))))
        layer_statuses = {layer: combine_status(by_layer.get(layer, [])) for layer in LAYER_ORDER}
        present_statuses = [st for st in layer_statuses.values() if st is not None]
        if "FAIL" in present_statuses:
            overall = "FAIL"
        elif "PASS" in present_statuses:
            overall = "PASS"
        else:
            overall = "SKIP"

        layer_actuals = {
            layer: "; ".join(x["actual"] for x in by_layer[layer] if x.get("actual"))
            for layer in LAYER_ORDER
            if layer in by_layer
        }
        rows.append(
            {
                "id": tid,
                "feature": str(vec.get("feature") or sample.get("feature", "")),
                "input": fmt_value(vec.get("input")) if "input" in vec else sample.get("input", ""),
                "expected": fmt_value(vec.get("expected")) if "expected" in vec else sample.get("expected", ""),
                "layers": layer_statuses,
                "actuals": layer_actuals,
                "status": overall,
                "divergence": len({st for st in present_statuses if st != "SKIP"}) > 1,
            }
        )
    return rows


def collect_screenshots() -> list[str]:
    if not SCREENSHOT_DIR.exists():
        return []
    return sorted(p.name for p in SCREENSHOT_DIR.glob("*.png") if p.is_file())


def render_markdown(report: dict[str, Any]) -> str:
    env = report["environment"]
    totals = report["summary"]
    lines: list[str] = [
        "# LaboraX Consolidated Test Report",
        "",
        f"- **Generated:** `{report['generated_at']}`",
        f"- **Target URL:** `{report['base_url']}`",
        f"- **Overall Result:** **{'PASS' if totals['fail'] == 0 else 'FAIL'}** "
        f"(`{totals['pass']}` pass, `{totals['fail']}` fail, `{totals['skip']}` skip, `{totals['duration_s']:.2f}s`)",
        f"- **Environment:** Python `{env['python']}`, Node `{env['node']}`, Capacitor `{env['capacitor_cli']}`, "
        f"Chrome `{env['chrome']}`, MySQL `{env['mysql_cli']}` ({env['mysql_port_3306']}), Android ADB `{env['adb']}`",
        "",
        "## Manual Sign-Off Sheets",
        "",
        "- [manual_test_sheet.md](../manual_test_sheet.md)",
        "- [manual_test_sheet.csv](../manual_test_sheet.csv)",
        "- [manual_android_checklist.md](../manual_android_checklist.md)",
        "- Interactive report: [test_report.html](test_report.html)",
        "",
        "## Layer Summary",
        "",
        "| Layer | Pass | Fail | Skip | Total | Duration (s) | Status |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]

    for layer in report["layers"]:
        st = "FAIL" if layer["fail"] > 0 else ("PASS" if layer["pass"] > 0 else "SKIP")
        lines.append(
            f"| {layer['label']} (`{layer['layer']}`) | {layer['pass']} | {layer['fail']} | "
            f"{layer['skip']} | {layer['total']} | {layer['duration_s']:.2f} | **{st}** |"
        )
    lines.append(
        f"| **Total** | **{totals['pass']}** | **{totals['fail']}** | **{totals['skip']}** | "
        f"**{totals['total']}** | **{totals['duration_s']:.2f}** | "
        f"**{'PASS' if totals['fail'] == 0 else 'FAIL'}** |"
    )

    bonus = report.get("existing_backend_tests")
    if bonus:
        lines.extend(
            [
                "",
                f"> **Bonus check (`backend/tests/`):** {bonus['summary']} (`{bonus['duration_s']:.2f}s`, exit `{bonus['exit_code']}`)",
            ]
        )

    lines.extend(
        [
            "",
            "## Cross-Layer Parity Matrix",
            "",
            "| Test ID | Feature | Input | Expected | Smoke | Backend | Frontend | E2E | DB / Android | Status |",
            "| --- | --- | --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )

    def cell(val: str | None) -> str:
        return val if val else "—"

    def md_esc(text: str) -> str:
        return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()

    for row in report["cross_layer_matrix"]:
        ly = row["layers"]
        other_parts = []
        for k, tag in (("db_crud", "ORM"), ("db_mysql_live", "MySQL"), ("android", "AND")):
            if ly.get(k):
                other_parts.append(f"{tag}:{ly[k]}")
        other_txt = ", ".join(other_parts) if other_parts else "—"
        lines.append(
            f"| `{row['id']}` | {md_esc(row['feature'])} | `{md_esc(row['input'])[:100]}` | "
            f"`{md_esc(row['expected'])[:100]}` | {cell(ly.get('smoke'))} | {cell(ly.get('backend'))} | "
            f"{cell(ly.get('frontend'))} | {cell(ly.get('e2e'))} | {other_txt} | **{row['status']}** |"
        )

    lines.extend(["", "## Defects & Discrepancies", ""])
    defects = report["defects"]
    if not defects:
        lines.append("No FAIL cases or cross-layer status divergences detected.")
    else:
        for d in defects:
            lines.append(
                f"- **`{d['id']}` ({d['layer']} — {d['status']})**: {md_esc(d['feature'])} — "
                f"Expected `{md_esc(d['expected'])}`, Actual `{md_esc(d['actual'])}`"
                + (f" — {md_esc(d['notes'])}" if d.get("notes") else "")
            )

    lines.extend(
        [
            "",
            "## Full Detailed Results",
            "",
            "| ID | Layer | Feature | Input | Expected | Actual | Status | Notes |",
            "| --- | --- | --- | --- | --- | --- | :---: | --- |",
        ]
    )
    for c in report["cases"]:
        lines.append(
            f"| `{c['id']}` | `{c['layer']}` | {md_esc(c['feature'])} | "
            f"{md_esc(c['input'])[:90]} | {md_esc(c['expected'])[:90]} | "
            f"{md_esc(c['actual'])[:110]} | **{c['status']}** | {md_esc(c['notes'])[:120]} |"
        )

    shots = report.get("screenshots", [])
    lines.extend(["", "## E2E Screenshots", ""])
    if shots:
        for name in shots:
            lines.append(f"- [{name}](screenshots/{name})")
    else:
        lines.append("No screenshots captured in this run.")

    lines.append("")
    return "\n".join(lines)


def render_html(report: dict[str, Any]) -> str:
    esc = html.escape
    env = report["environment"]
    totals = report["summary"]
    overall_cls = "status-pass" if totals["fail"] == 0 else "status-fail"
    overall_label = "ALL EXECUTED CHECKS PASSED" if totals["fail"] == 0 else f"{totals['fail']} CHECK(S) FAILED"

    layer_cards_html = []
    for layer in report["layers"]:
        st = "FAIL" if layer["fail"] > 0 else ("PASS" if layer["pass"] > 0 else "SKIP")
        layer_cards_html.append(
            f"""<tr>
              <td><strong>{esc(layer['label'])}</strong> <span class="mono muted">({esc(layer['layer'])})</span></td>
              <td class="num pass-txt">{layer['pass']}</td>
              <td class="num {'fail-txt' if layer['fail'] else ''}">{layer['fail']}</td>
              <td class="num {'skip-txt' if layer['skip'] else ''}">{layer['skip']}</td>
              <td class="num">{layer['total']}</td>
              <td class="num mono">{layer['duration_s']:.2f}s</td>
              <td><span class="badge badge-{st.lower()}">{st}</span></td>
            </tr>"""
        )

    matrix_rows_html = []
    for row in report["cross_layer_matrix"]:
        ly = row["layers"]

        def badge(st: str | None) -> str:
            if not st:
                return '<span class="muted">—</span>'
            return f'<span class="badge badge-{st.lower()}">{st}</span>'

        actual_parts = []
        for lkey in ("backend", "frontend", "e2e", "smoke", "db_crud", "db_mysql_live", "android"):
            if lkey in row["actuals"]:
                actual_parts.append(
                    f"<div><span class=\"mono tag\">{esc(lkey)}:</span> {esc(row['actuals'][lkey])}</div>"
                )
        div_flag = ' <span class="badge badge-warn">DIFF</span>' if row.get("divergence") else ""
        matrix_rows_html.append(
            f"""<tr>
              <td class="mono nowrap"><strong>{esc(row['id'])}</strong>{div_flag}</td>
              <td>{esc(row['feature'])}</td>
              <td class="mono small">{esc(row['input'])}</td>
              <td class="mono small">{esc(row['expected'])}</td>
              <td class="small">{''.join(actual_parts) or '<span class="muted">—</span>'}</td>
              <td class="center">{badge(ly.get('backend'))}</td>
              <td class="center">{badge(ly.get('frontend'))}</td>
              <td class="center">{badge(ly.get('e2e'))}</td>
              <td class="center"><span class="badge badge-{row['status'].lower()}">{row['status']}</span></td>
            </tr>"""
        )

    defects = report["defects"]
    if defects:
        defects_html = (
            '<ul class="defect-list">'
            + "".join(
                f"<li><span class=\"badge badge-{d['status'].lower()}\">{esc(d['status'])}</span> "
                f"<strong class=\"mono\">{esc(d['id'])}</strong> "
                f"<span class=\"muted\">({esc(d['layer'])})</span> — {esc(d['feature'])}. "
                f"<strong>Expected:</strong> <span class=\"mono\">{esc(d['expected'])}</span> | "
                f"<strong>Actual:</strong> <span class=\"mono\">{esc(d['actual'])}</span>"
                + (f" — <em>{esc(d['notes'])}</em>" if d.get("notes") else "")
                + "</li>"
                for d in defects
            )
            + "</ul>"
        )
    else:
        defects_html = '<div class="callout-ok">Zero FAIL cases and zero cross-layer status divergences detected.</div>'

    layer_options = "".join(
        f'<option value="{esc(layer["layer"])}">{esc(layer["label"])} ({layer["total"]})</option>'
        for layer in report["layers"]
    )

    detail_rows_html = []
    for c in report["cases"]:
        search_blob = f"{c['id']} {c['layer']} {c['feature']} {c['input']} {c['expected']} {c['actual']} {c['notes']}".lower()
        detail_rows_html.append(
            f"""<tr class="case-row" data-status="{esc(c['status'])}" data-layer="{esc(c['layer'])}" data-search="{esc(search_blob)}">
              <td class="mono nowrap"><strong>{esc(c['id'])}</strong></td>
              <td class="mono small nowrap">{esc(c['layer'])}</td>
              <td>{esc(c['feature'])}</td>
              <td class="mono small">{esc(c['input'])}</td>
              <td class="mono small">{esc(c['expected'])}</td>
              <td class="mono small">{esc(c['actual'])}</td>
              <td class="center"><span class="badge badge-{c['status'].lower()}">{esc(c['status'])}</span></td>
              <td class="small muted">{esc(c['notes'])}</td>
            </tr>"""
        )

    shots = report.get("screenshots", [])
    if shots:
        shots_html = '<div class="shot-grid">' + "".join(
            f"""<a class="shot-card" href="screenshots/{esc(name)}" target="_blank" rel="noopener">
              <img src="screenshots/{esc(name)}" alt="{esc(name)}" loading="lazy" />
              <span class="mono small">{esc(name)}</span>
            </a>"""
            for name in shots
        ) + "</div>"
    else:
        shots_html = '<p class="muted">No screenshots were captured in this run.</p>'

    bonus = report.get("existing_backend_tests")
    bonus_html = ""
    if bonus:
        bonus_cls = "badge-pass" if bonus["passed"] else "badge-fail"
        bonus_html = (
            f'<div class="bonus-strip"><span class="badge {bonus_cls}">backend/tests</span> '
            f'<span class="mono small">{esc(bonus["summary"])}</span> '
            f'<span class="muted small">({bonus["duration_s"]:.2f}s)</span></div>'
        )

    env_items = [
        ("OS", env["os"]),
        ("Python", env["python"]),
        ("Node.js", env["node"]),
        ("Capacitor CLI", env["capacitor_cli"]),
        ("Chrome", env["chrome"]),
        ("MySQL CLI", env["mysql_cli"]),
        ("MySQL :3306", env["mysql_port_3306"]),
        ("Java", env["java"]),
        ("ADB", env["adb"]),
        ("Android SDK", env["android_sdk"]),
    ]
    env_html = "".join(
        f'<div class="env-item"><span class="env-k">{esc(k)}</span><span class="env-v mono">{esc(str(v))}</span></div>'
        for k, v in env_items
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>LaboraX Consolidated Test Report</title>
  <style>
    :root {{
      --bg: #F5F8F6;
      --surface: #FFFFFF;
      --border: #E2EAE5;
      --primary: #145A32;
      --primary-soft: #E8F5EE;
      --primary-border: #CBE6D6;
      --text: #102018;
      --text-sec: #4E6358;
      --muted: #6C8075;
      --pass-bg: #E8F5EE;
      --pass-fg: #145A32;
      --fail-bg: #FDF0EF;
      --fail-fg: #B42318;
      --skip-bg: #FFF7EC;
      --skip-fg: #7A4608;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
      font-size: 14px;
    }}
    .wrap {{ max-width: 1360px; margin: 0 auto; padding: 24px 20px 56px; }}
    .hero {{
      background: var(--primary);
      color: #FFFFFF;
      border-radius: 16px;
      padding: 22px 26px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 14px;
      box-shadow: 0 2px 10px rgba(20, 90, 50, 0.14);
    }}
    .hero h1 {{ margin: 0; font-size: 24px; letter-spacing: -0.02em; }}
    .hero-sub {{ margin: 4px 0 0; opacity: 0.88; font-size: 13px; }}
    .hero-pill {{
      padding: 7px 14px;
      border-radius: 999px;
      font-weight: 700;
      font-size: 12px;
      letter-spacing: 0.04em;
      background: #FFFFFF;
      color: var(--primary);
    }}
    .hero-pill.status-fail {{ background: #FEE4E2; color: #B42318; }}
    .kpis {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 14px;
      margin: 18px 0;
    }}
    .kpi {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px 18px;
    }}
    .kpi-label {{ color: var(--text-sec); font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; }}
    .kpi-value {{ margin-top: 6px; font-size: 28px; font-weight: 700; font-variant-numeric: tabular-nums; }}
    .kpi-pass {{ color: var(--pass-fg); }}
    .kpi-fail {{ color: var(--fail-fg); }}
    .kpi-skip {{ color: var(--skip-fg); }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 18px 20px;
      margin-bottom: 18px;
      box-shadow: 0 1px 3px rgba(15, 42, 28, 0.04);
    }}
    .card h2 {{ margin: 0 0 12px; font-size: 17px; color: var(--primary); }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }}
    th {{ background: var(--primary-soft); color: var(--primary); font-weight: 600; white-space: nowrap; }}
    tbody tr:hover {{ background: #F9FCFA; }}
    .mono {{ font-family: 'Cascadia Mono', 'Consolas', ui-monospace, Menlo, monospace; }}
    .small {{ font-size: 12px; word-break: break-word; }}
    .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .center {{ text-align: center; }}
    .nowrap {{ white-space: nowrap; }}
    .muted {{ color: var(--muted); }}
    .pass-txt {{ color: var(--pass-fg); font-weight: 600; }}
    .fail-txt {{ color: var(--fail-fg); font-weight: 700; }}
    .skip-txt {{ color: var(--skip-fg); font-weight: 600; }}
    .badge {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.03em;
      white-space: nowrap;
    }}
    .badge-pass {{ background: var(--pass-bg); color: var(--pass-fg); border: 1px solid var(--primary-border); }}
    .badge-fail {{ background: var(--fail-bg); color: var(--fail-fg); border: 1px solid #F5C7C3; }}
    .badge-skip {{ background: var(--skip-bg); color: var(--skip-fg); border: 1px solid #F0C68C; }}
    .badge-warn {{ background: #FFF7EC; color: #9A3412; border: 1px solid #F59E0B; }}
    .tag {{ color: var(--primary); font-weight: 600; }}
    .controls {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 12px; }}
    .chip {{
      border: 1px solid var(--border);
      background: #FFFFFF;
      color: var(--text-sec);
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }}
    .chip.active {{ background: var(--primary); color: #FFFFFF; border-color: var(--primary); }}
    .input, .select {{
      padding: 6px 10px;
      border: 1px solid var(--border);
      border-radius: 10px;
      font-size: 13px;
      background: #FFFFFF;
      color: var(--text);
    }}
    .input {{ min-width: 240px; flex: 1; }}
    .callout-ok {{
      background: var(--primary-soft);
      border: 1px solid var(--primary-border);
      color: var(--primary);
      padding: 10px 14px;
      border-radius: 10px;
      font-weight: 600;
    }}
    .defect-list {{ margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 8px; }}
    .bonus-strip {{ margin-top: 12px; padding-top: 10px; border-top: 1px dashed var(--border); display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }}
    .env-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 8px; }}
    .env-item {{ background: var(--bg); border: 1px solid var(--border); border-radius: 10px; padding: 8px 10px; display: flex; flex-direction: column; gap: 2px; }}
    .env-k {{ font-size: 11px; color: var(--muted); text-transform: uppercase; font-weight: 600; }}
    .env-v {{ font-size: 12px; color: var(--text); word-break: break-word; }}
    .shot-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; }}
    .shot-card {{
      display: flex; flex-direction: column; gap: 8px; text-decoration: none; color: var(--text);
      border: 1px solid var(--border); border-radius: 12px; padding: 10px; background: var(--bg);
    }}
    .shot-card:hover {{ border-color: var(--primary); }}
    .shot-card img {{ width: 100%; height: 150px; object-fit: cover; border-radius: 8px; border: 1px solid var(--border); background: #FFFFFF; }}
    .links a {{ color: var(--primary); font-weight: 600; margin-right: 16px; text-decoration: none; }}
    .links a:hover {{ text-decoration: underline; }}
    .hidden {{ display: none; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="hero">
      <div>
        <h1>LaboraX Consolidated Test Report</h1>
        <p class="hero-sub">Generated {esc(report['generated_at'])} · Target <span class="mono">{esc(report['base_url'])}</span> · Offline self-contained report</p>
      </div>
      <div class="hero-pill {overall_cls}">{esc(overall_label)}</div>
    </header>

    <section class="kpis">
      <div class="kpi"><div class="kpi-label">Passed</div><div class="kpi-value kpi-pass">{totals['pass']}</div></div>
      <div class="kpi"><div class="kpi-label">Failed</div><div class="kpi-value kpi-fail">{totals['fail']}</div></div>
      <div class="kpi"><div class="kpi-label">Skipped</div><div class="kpi-value kpi-skip">{totals['skip']}</div></div>
      <div class="kpi"><div class="kpi-label">Total Cases</div><div class="kpi-value">{totals['total']}</div></div>
      <div class="kpi"><div class="kpi-label">Duration</div><div class="kpi-value mono">{totals['duration_s']:.2f}s</div></div>
    </section>

    <section class="card">
      <h2>Manual Sign-Off Sheets &amp; Raw Artifacts</h2>
      <div class="links">
        <a href="../manual_test_sheet.md">manual_test_sheet.md</a>
        <a href="../manual_test_sheet.csv">manual_test_sheet.csv</a>
        <a href="../manual_android_checklist.md">manual_android_checklist.md</a>
        <a href="test_report.md">test_report.md</a>
        <a href="results.json">results.json</a>
      </div>
    </section>

    <section class="card">
      <h2>Layer Summary</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Layer</th><th class="num">Pass</th><th class="num">Fail</th><th class="num">Skip</th><th class="num">Total</th><th class="num">Duration</th><th>Status</th></tr></thead>
          <tbody>{''.join(layer_cards_html)}</tbody>
        </table>
      </div>
      {bonus_html}
    </section>

    <section class="card">
      <h2>Defects &amp; Cross-Layer Discrepancies</h2>
      {defects_html}
    </section>

    <section class="card">
      <h2>Cross-Layer Parity Matrix (Input &rarr; Expected &rarr; Actual)</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Test ID</th><th>Feature</th><th>Input</th><th>Expected</th><th>Actuals</th>
              <th class="center">Backend</th><th class="center">Frontend</th><th class="center">E2E</th><th class="center">Overall</th>
            </tr>
          </thead>
          <tbody>{''.join(matrix_rows_html)}</tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>All Test Cases (<span id="visible-count">{len(report['cases'])}</span> / {len(report['cases'])})</h2>
      <div class="controls">
        <button class="chip active" type="button" data-status-filter="ALL">All</button>
        <button class="chip" type="button" data-status-filter="PASS">Pass</button>
        <button class="chip" type="button" data-status-filter="FAIL">Fail</button>
        <button class="chip" type="button" data-status-filter="SKIP">Skip</button>
        <select id="layer-filter" class="select" aria-label="Filter by layer">
          <option value="ALL">All layers</option>
          {layer_options}
        </select>
        <input id="search-filter" class="input" type="search" placeholder="Search ID, feature, input, or notes..." />
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>ID</th><th>Layer</th><th>Feature</th><th>Input</th><th>Expected</th><th>Actual</th><th class="center">Status</th><th>Notes</th></tr>
          </thead>
          <tbody id="cases-body">{''.join(detail_rows_html)}</tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>E2E Screenshots</h2>
      {shots_html}
    </section>

    <section class="card">
      <h2>Environment Snapshot</h2>
      <div class="env-grid">{env_html}</div>
    </section>
  </div>

  <script>
    (() => {{
      let activeStatus = 'ALL';
      const rows = Array.from(document.querySelectorAll('.case-row'));
      const chips = Array.from(document.querySelectorAll('[data-status-filter]'));
      const layerSel = document.getElementById('layer-filter');
      const searchBox = document.getElementById('search-filter');
      const countEl = document.getElementById('visible-count');
      function applyFilters() {{
        const layer = layerSel.value;
        const q = searchBox.value.trim().toLowerCase();
        let shown = 0;
        for (const row of rows) {{
          const okStatus = activeStatus === 'ALL' || row.dataset.status === activeStatus;
          const okLayer = layer === 'ALL' || row.dataset.layer === layer;
          const okSearch = !q || row.dataset.search.includes(q);
          const visible = okStatus && okLayer && okSearch;
          row.classList.toggle('hidden', !visible);
          if (visible) shown++;
        }}
        countEl.textContent = String(shown);
      }}
      for (const chip of chips) {{
        chip.addEventListener('click', () => {{
          activeStatus = chip.dataset.statusFilter;
          for (const c of chips) c.classList.toggle('active', c === chip);
          applyFilters();
        }});
      }}
      layerSel.addEventListener('change', applyFilters);
      searchBox.addEventListener('input', applyFilters);
    }})();
  </script>
</body>
</html>
"""


def print_console_summary(report: dict[str, Any], out_paths: dict[str, Path]) -> None:
    print("\n" + "=" * 72)
    print("LaboraX Consolidated Test Summary")
    print("=" * 72)
    print(f"{'Layer':<20} {'Pass':>6} {'Fail':>6} {'Skip':>6} {'Total':>6} {'Time':>9}  Status")
    print("-" * 72)
    for layer in report["layers"]:
        st = "FAIL" if layer["fail"] > 0 else ("PASS" if layer["pass"] > 0 else "SKIP")
        print(
            f"{layer['label']:<20} {layer['pass']:>6} {layer['fail']:>6} "
            f"{layer['skip']:>6} {layer['total']:>6} {layer['duration_s']:>8.2f}s  {st}"
        )
    totals = report["summary"]
    overall = "PASS" if totals["fail"] == 0 else "FAIL"
    print("-" * 72)
    print(
        f"{'TOTAL':<20} {totals['pass']:>6} {totals['fail']:>6} "
        f"{totals['skip']:>6} {totals['total']:>6} {totals['duration_s']:>8.2f}s  {overall}"
    )
    bonus = report.get("existing_backend_tests")
    if bonus:
        print(f"Bonus backend/tests: {bonus['summary']} ({bonus['duration_s']:.2f}s)")
    print("-" * 72)
    for label, path in out_paths.items():
        print(f"  {label:<6}: {path}")
    print("=" * 72)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run all LaboraX automated test layers and generate reports.")
    parser.add_argument("--skip-e2e", action="store_true", help="Skip Playwright browser E2E layer.")
    parser.add_argument("--base-url", default=None, help="Existing LaboraX server URL (spawns ephemeral server if omitted).")
    args = parser.parse_args()

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    run_env = os.environ.copy()
    run_env["LABORAX_REPORT_DIR"] = str(REPORT_DIR)
    run_env["PYTHONIOENCODING"] = "utf-8"

    server_proc: subprocess.Popen[str] | None = None
    base_url = (args.base_url or "").rstrip("/")
    layers: list[dict[str, Any]] = []
    overall_start = time.monotonic()

    try:
        if not base_url:
            port = find_free_port()
            base_url = f"http://127.0.0.1:{port}"
            print(f"Starting ephemeral uvicorn server at {base_url} ...")
            server_proc = start_ephemeral_server(port)
            if not wait_for_health(base_url, timeout_s=15.0):
                stderr = ""
                if server_proc.poll() is not None and server_proc.stderr:
                    stderr = server_proc.stderr.read()
                raise RuntimeError(f"Ephemeral server failed health check at {base_url}/api/health. {tail_text(stderr)}")
            print(f"Ephemeral server ready at {base_url}.")
        else:
            print(f"Using supplied --base-url: {base_url}")

        specs: list[tuple[str, list[str], str]] = [
            ("smoke", [sys.executable, str(TESTING_DIR / "smoke_test.py"), "--base-url", base_url], "layer_smoke.json"),
            ("backend", [sys.executable, "-m", "pytest", str(TESTING_DIR / "test_backend_suite.py"), "-q"], "layer_backend.json"),
            ("db_crud", [sys.executable, "-m", "pytest", str(TESTING_DIR / "test_db_crud.py"), "-q"], "layer_db_crud.json"),
            ("db_mysql_live", [sys.executable, "-m", "pytest", str(TESTING_DIR / "test_db_mysql_live.py"), "-q"], "layer_db_mysql_live.json"),
            ("android", [sys.executable, "-m", "pytest", str(TESTING_DIR / "test_android_parity.py"), "-q"], "layer_android.json"),
            ("frontend", ["node", "--test", str(TESTING_DIR / "test_frontend.mjs")], "layer_frontend.json"),
        ]

        for layer_name, cmd, filename in specs:
            layers.append(execute_layer(layer_name, cmd, REPORT_DIR / filename, run_env))

        if args.skip_e2e:
            print("  Skipping [Playwright E2E] (--skip-e2e specified)")
            layers.append(make_skipped_layer("e2e", "Skipped via --skip-e2e flag."))
        else:
            layers.append(
                execute_layer(
                    "e2e",
                    [sys.executable, str(TESTING_DIR / "test_e2e_playwright.py"), "--base-url", base_url],
                    REPORT_DIR / "layer_e2e.json",
                    run_env,
                )
            )

        print("  Running bonus [backend/tests] suite ...")
        bonus = run_existing_backend_tests(run_env)
        print(f"    -> {bonus['summary']} ({bonus['duration_s']:.2f}s)")
    finally:
        if server_proc is not None:
            print("Stopping ephemeral uvicorn server ...")
            stop_server(server_proc)

    all_cases = [c for layer in layers for c in layer["cases"]]
    vectors_index = load_vectors_index()
    matrix = build_cross_layer_matrix(all_cases, vectors_index)
    defects = [c for c in all_cases if c["status"] == "FAIL"]
    seen_div_ids = {d["id"] for d in defects}
    for row in matrix:
        if row.get("divergence") and row["id"] not in seen_div_ids:
            defects.append(
                {
                    "id": row["id"],
                    "layer": "cross-layer",
                    "feature": row["feature"],
                    "expected": row["expected"],
                    "actual": json.dumps(row["layers"], ensure_ascii=False),
                    "status": "FAIL",
                    "notes": "Cross-layer PASS/FAIL divergence detected.",
                }
            )

    totals = {
        "pass": sum(l["pass"] for l in layers),
        "fail": sum(l["fail"] for l in layers),
        "skip": sum(l["skip"] for l in layers),
        "total": sum(l["total"] for l in layers),
        "duration_s": round(time.monotonic() - overall_start, 3),
    }

    report: dict[str, Any] = {
        "application": "LaboraX",
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "base_url": base_url,
        "environment": collect_environment(),
        "summary": totals,
        "layers": layers,
        "existing_backend_tests": bonus,
        "cross_layer_matrix": matrix,
        "defects": defects,
        "cases": all_cases,
        "screenshots": collect_screenshots(),
    }

    results_json_path = REPORT_DIR / "results.json"
    report_md_path = REPORT_DIR / "test_report.md"
    report_html_path = REPORT_DIR / "test_report.html"

    results_json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    report_md_path.write_text(render_markdown(report), encoding="utf-8")
    report_html_path.write_text(render_html(report), encoding="utf-8")

    print_console_summary(
        report,
        {"JSON": results_json_path, "MD": report_md_path, "HTML": report_html_path},
    )
    return 0 if totals["fail"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
