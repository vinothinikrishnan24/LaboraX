# LaboraX

**Accurate Calculations. Smarter Research.**

LaboraX is an offline-first scientific laboratory problem-solving application built as both a **desktop/mobile web app** and a **native Android app (via Capacitor)** backed by a **Python FastAPI + SQLAlchemy + MySQL 8.x** service.

- **Single-user workspace** — opens directly into your lab workbench (no login screen required).
- **Offline-first calculators** — Molarity, Normality (with `n`-factor & equivalent weight), Mass conversion (`µg`, `mg`, `g`, `kg`), and Liquid Volume conversion (`µL`, `mL`, `L`) run instantaneously in the browser and Android WebView using a bundled verified chemical catalog, even when MySQL or the API server is offline.
- **Zero frontend frameworks or CDNs** — pure HTML5, CSS3, and ES6+ modules with system fonts and local SVG assets for complete offline reliability.
- **Database persistence when online** — stores calculation history, saved templates, custom chemicals, favorites, and researcher settings in MySQL 8.x / TiDB Cloud.

---

## Live Demo & Public URLs

- **Public Web App (Vercel):** https://laborax-xi.vercel.app *(no login required — open to all users)*
- **API Health Check (Render):** https://laborax-api.onrender.com/api/health
- **Database Health (TiDB Cloud Starter):** https://laborax-api.onrender.com/api/health/db
- **Source Code (GitHub):** https://github.com/vinothinikrishnan24/LaboraX

> **Open-source hosting note:** Always share the permanent production URL (`https://laborax-xi.vercel.app`), not one-off Vercel preview hashes (`*-vinothinikrishnan24.vercel.app`). In Vercel, **Deployment Protection / Vercel Authentication** should remain **Disabled** for `laborax` so external visitors never see a `"Log in to Vercel"` screen.

---

## Project Folder Structure

```text
D:\Lab app\LaboraX\
├── .gitignore                      # Ignores .venv, node_modules, backend/.env, Gradle/Android build files
├── package.json                    # npm manifest & Capacitor / backend helper scripts
├── package-lock.json               # Locked Node.js dependency tree
├── capacitor.config.json           # Capacitor app config (com.laborax.app, webDir: frontend)
├── README.md                       # Setup, usage, Android workflow, and troubleshooting guide
├── .venv\                          # Local Python virtual environment (git-ignored)
├── node_modules\                   # Local Node.js / Capacitor packages (git-ignored)
│
├── backend\                        # Python FastAPI REST API + static frontend host
│   ├── __init__.py
│   ├── main.py                     # FastAPI app entrypoint, CORS, API routers, static frontend serving
│   ├── config.py                   # Loads settings from backend/.env via python-dotenv
│   ├── database.py                 # SQLAlchemy 2.0 MySQL engine, SessionLocal, get_db(), health check
│   ├── .env                        # Local secrets & DB config (git-ignored — NEVER commit)
│   ├── .env.example                # Safe template documenting every environment variable
│   ├── requirements.txt            # Pinned core runtime Python packages (pip freeze)
│   ├── requirements-dev.txt        # Dev/test packages (pytest, httpx)
│   ├── models\                     # SQLAlchemy ORM models matching database/schema.sql
│   │   ├── __init__.py
│   │   ├── chemical.py             # chemicals table
│   │   ├── history.py              # calculation_history table
│   │   ├── template.py             # saved_templates table
│   │   └── settings.py             # user_settings table
│   ├── schemas\                    # Pydantic v2 request/response validation schemas
│   │   ├── __init__.py
│   │   ├── health.py               # HealthResponse, DbHealthResponse
│   │   ├── calculators.py          # Molarity, Normality, Mass & Volume schemas
│   │   └── records.py              # Chemicals, history, templates & settings CRUD schemas
│   ├── routers\                    # FastAPI route handlers mounted under /api
│   │   ├── __init__.py
│   │   ├── _db_errors.py           # Clean HTTP 503 mapping when MySQL is unavailable
│   │   ├── health.py               # GET /api/health, GET /api/health/db
│   │   ├── calculators.py          # POST /api/calculate/{molarity,normality,mass,volume}
│   │   ├── chemicals.py            # Chemical search, details, custom entries, favorites
│   │   ├── history.py              # Calculation history CRUD
│   │   ├── templates.py            # Saved templates CRUD
│   │   └── settings.py             # Workspace profile & preferences
│   ├── services\
│   │   ├── __init__.py
│   │   ├── seed_loader.py          # Read-only loader for database/seed_chemicals.json
│   │   └── calculators\            # Pure calculation modules (zero DB dependency)
│   │       ├── __init__.py
│   │       ├── molarity.py         # Molarity mass & step-by-step derivation
│   │       ├── normality.py        # Normality equivalent weight, mass & derivation
│   │       └── conversions.py      # Mass & liquid volume unit conversions
│   └── tests\                      # Automated pytest suite
│       ├── __init__.py
│       ├── test_api.py             # Health, offline 503, static serving, 404/422 tests
│       └── test_calculators.py     # Scientific accuracy verification tests
│
├── database\                       # MySQL 8.x schema, seed catalog, and connection test
│   ├── schema.sql                  # Creates `laborax` DB, 4 tables, FKs, indexes & idempotent seeds
│   ├── seed_chemicals.json         # 36 verified IUPAC / PubChem reagents
│   └── test_connection.py          # Safe DB connectivity probe reading backend/.env
│
├── frontend\                       # Pure HTML5 / CSS3 / ES6+ web app (also Capacitor webDir)
│   ├── index.html                  # App shell entrypoint (viewport-fit=cover, no CDN links)
│   ├── css\
│   │   ├── style.css               # Design tokens (light & dark mode), components, print styles
│   │   └── responsive.css          # Desktop sidebar, tablet grid, mobile bottom-nav layout
│   ├── js\
│   │   ├── app.js                  # Hash router, event delegation, search dropdown, startup sync
│   │   ├── api.js                  # Smart API client (auto-detects Web vs Capacitor Android URL)
│   │   └── modules\
│   │       ├── icons.js            # Clean inline SVG icon library
│   │       ├── math.js             # Offline calculation engine matching backend 1:1
│   │       ├── pdf.js              # Native print-to-PDF scientific report letterhead helper
│   │       ├── store.js            # State, localStorage persistence & bundled catalog loader
│   │       ├── utils.js            # HTML escaping, formula subscripts, clipboard & formatters
│   │       └── views.js            # All 12 LaboraX views (Home, Calculators, DB, History, etc.)
│   └── assets\
│       ├── data\
│       │   └── chemicals.json      # Offline bundled copy of database/seed_chemicals.json (36 reagents)
│       ├── images\
│       │   ├── laborax-logo.svg    # Forest-green rounded Erlenmeyer flask brand mark
│       │   └── laborax-favicon.svg # Compact SVG favicon
│       └── icons\                  # 9 standalone SVG icon assets (flask, calculator, scale, etc.)
│
└── android\                        # Generated Capacitor Android Studio native project
    ├── variables.gradle            # SDK versions (minSdkVersion = 26, compile/targetSdk = 37)
    └── app\src\main\
        ├── AndroidManifest.xml     # INTERNET permission & networkSecurityConfig reference
        ├── res\xml\
        │   └── network_security_config.xml  # Allows local-dev HTTP only to emulator/localhost
        └── assets\public\          # Synced copy of frontend\ bundled inside the APK
```

---

## Windows Environment Setup

### Current Laptop Tool Status

| Tool | Required | Current Status | Notes |
| --- | --- | --- | --- |
| **VS Code** | Recommended | Installed (`1.147.0`) | `code --version` |
| **Python** | `>= 3.11` | Installed (`3.14.8`) | Virtual env created at `.venv\` |
| **Node.js / npm** | LTS / `>= 20` | Installed (`v24.20.0` / npm `11.19.0`) | Use `npm.cmd` and `npx.cmd` in PowerShell |
| **Git** | Recommended | Installed (`2.55.0.windows.5`) | `git --version` |
| **MySQL Server 8.x** | For persistent DB | **Not installed yet** | App works offline without it; install when ready |
| **MySQL Workbench** | Optional GUI | **Not installed yet** | Convenient for importing `database\schema.sql` |
| **Android Studio + JDK + SDK (API 26+)** | For Android APK/emulator | **Not installed yet** | `android\` project is already generated and synced (Capacitor `9.2.1`, `minSdkVersion = 26`) |

### Quick Verification Commands (PowerShell)

```powershell
code --version
python --version
node -v
npm.cmd -v
git --version
Get-ExecutionPolicy -List

# Verify optional tools once installed later:
mysql --version
java -version
adb version
```

### Installing the Missing Tools Later (Optional)

Using `winget` in PowerShell (or download the official installers directly):

```powershell
# MySQL Server 8.0 & MySQL Workbench
winget install Oracle.MySQL
winget install Oracle.MySQLWorkbench

# Android Studio (bundles JetBrains JDK & SDK Manager — install Android SDK Platform API 26+)
winget install Google.AndroidStudio
```

> **Tip:** After installing Android Studio, open **Settings → Languages & Frameworks → Android SDK**, install the **Android SDK Platform** matching `compileSdkVersion` / `targetSdkVersion` (API 37, or follow Android Studio's SDK prompt) along with **Android SDK Platform-Tools** so `adb` works. Restart PowerShell after installing new tools so `PATH` refreshes.

---

## Important Note on PowerShell Execution Policy

On this machine, PowerShell's `ExecutionPolicy` is currently `Undefined` (effectively `Restricted` on Windows PowerShell 5.1). As a result:

- `npm` / `npx` try to launch `npm.ps1` / `npx.ps1` and fail with `PSSecurityException`.
- `.venv\Scripts\Activate.ps1` is also blocked from running.

**Recommended (no policy change needed):**
- Always use **`npm.cmd`** and **`npx.cmd`** instead of `npm` and `npx`.
- Always invoke Python inside the venv directly via **`.\.venv\Scripts\python.exe`** instead of activating `.venv`.

**Optional (if you prefer typing `npm`, `npx`, and `Activate.ps1` normally):**

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

This only allows local scripts (and signed remote scripts) for your Windows user account.

---

## Python Backend Setup & API Reference

From `D:\Lab app\LaboraX`:

```powershell
# 1. Create the virtual environment (already created if .venv\ exists)
python -m venv .venv

# 2. Upgrade pip & install runtime + dev packages
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt

# 3. Run the automated test suite
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```

### FastAPI Endpoints

All API routes are mounted under `/api`. Unknown `/api/*` paths return HTTP `404` JSON (never `index.html`). When MySQL is stopped or not installed, database-backed endpoints return a clean HTTP **`503`** JSON response (`{"detail": "Database unavailable. Offline mode is active.", "db_connected": false}`) instead of crashing or leaking secrets.

| Method | Endpoint | Purpose / Notes |
| --- | --- | --- |
| `GET` | `/api/health` | Always HTTP `200` even if MySQL is down. Returns exact JSON: `{"status": "ok", "application": "LaboraX"}` |
| `GET` | `/api/health/db` | Tests MySQL connectivity (`200` if connected, `503` if unavailable) |
| `POST` | `/api/calculate/molarity` | Computes required mass (`g`, `mg`, `µg`), volumes, formula & 5 derivation steps (no DB required) |
| `POST` | `/api/calculate/normality` | Computes equivalent weight, required mass, volumes & derivation steps (no DB required) |
| `POST` | `/api/calculate/mass` | Converts mass across `µg`, `mg`, `g`, `kg` (no DB required) |
| `POST` | `/api/calculate/volume` | Converts liquid volume across `µL`, `mL`, `L` (no DB required) |
| `GET` | `/api/chemicals` | List/search chemicals (`?q=&category=&favorites=`) |
| `GET` | `/api/chemicals/{id}` | Fetch one chemical record |
| `POST` | `/api/chemicals` | Add a custom reagent |
| `PATCH` | `/api/chemicals/{id}/favorite` | Toggle favorite star |
| `GET` | `/api/history` | List/filter history (`?q=&calc_type=`) |
| `POST` | `/api/history` | Save a calculation result |
| `GET` | `/api/history/{id}` | Read a saved history record |
| `PUT` | `/api/history/{id}` | Update title/notes/details of a history record |
| `DELETE` | `/api/history/{id}` | Delete one history entry |
| `DELETE` | `/api/history` | Clear all calculation history |
| `GET` | `/api/templates` | List saved calculation templates |
| `POST` | `/api/templates` | Save a reusable template |
| `DELETE` | `/api/templates/{id}` | Delete a template |
| `GET` | `/api/settings` | Fetch researcher workspace settings |
| `PUT` | `/api/settings` | Update researcher name, role, dark mode, default units, API URL |

Interactive API documentation is available automatically at `http://127.0.0.1:8000/docs` while the server is running.

---

## MySQL 8.x Setup (When Ready)

1. **Install & start MySQL 8.x** (ensure the Windows service, e.g. `MySQL80`, is running in `services.msc`).
2. **Create the database and import `schema.sql`:**
   - **Option A — MySQL Workbench:**
     1. Connect to your local MySQL 8.x instance.
     2. Open **File → Open SQL Script…** and select `D:\Lab app\LaboraX\database\schema.sql`.
     3. Click the lightning bolt (**Execute**) button.
     4. Refresh **Schemas** — you should see `laborax` with 4 tables: `chemicals`, `calculation_history`, `saved_templates`, and `user_settings`.
   - **Option B — MySQL CLI (UTF-8 safe):**
     ```powershell
     & "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe" -u root -p --default-character-set=utf8mb4 -e "source D:/Lab app/LaboraX/database/schema.sql"
     ```
     > **Warning (Windows PowerShell 5.1):** Do **NOT** import `schema.sql` using `Get-Content ... | mysql.exe`. PowerShell 5.1 re-encodes piped text as ANSI/ASCII and silently corrupts UTF-8 scientific symbols (`H₂SO₄`, `C₁₀H₉NO₂`, `·`, `µg`) into literal `?` characters. Always use **MySQL Workbench** or `mysql.exe --default-character-set=utf8mb4 -e "source ..."` with forward slashes!
   (`database\schema.sql` itself starts with `CREATE DATABASE IF NOT EXISTS laborax` and uses idempotent seed statements, so it is safe to re-run.)
3. **Configure `backend\.env` safely:**
   - If `backend\.env` does not exist yet, copy `backend\.env.example` to `backend\.env`.
   - Set your local `DB_USER` and `DB_PASSWORD` (replacing `CHANGE_ME_LOCALLY`).
   - **`backend\.env` is listed in `.gitignore`** — never commit real passwords or share `backend\.env` in screenshots or repositories.
4. **Verify connectivity:**
   ```powershell
   cd "D:\Lab app\LaboraX"
   .\.venv\Scripts\python.exe database\test_connection.py
   ```
   A successful check prints the MySQL server version and lists the 4 tables.

---

## Running the Website & Offline Mode

Start the FastAPI server (it serves both the API and the `frontend\` web app):

```powershell
cd "D:\Lab app\LaboraX"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Open your browser to:
- **LaboraX Web App:** `http://127.0.0.1:8000`
- **Health Check:** `http://127.0.0.1:8000/api/health`
- **DB Health Check:** `http://127.0.0.1:8000/api/health/db`
- **API Docs (Swagger):** `http://127.0.0.1:8000/docs`

### How Offline Mode Works

- LaboraX bundles `frontend\assets\data\chemicals.json` (identical copy of `database\seed_chemicals.json`) and pure JavaScript calculation engines (`frontend\js\modules\math.js`) mirroring the backend formulas 1:1.
- If MySQL is not installed yet or the backend server is unreachable:
  - All 4 calculators, the full verified reagent catalog, step-by-step derivations, dark mode, search, and PDF printing continue to work immediately.
  - History, templates, custom chemicals, and workspace settings persist locally in `localStorage`.
  - When MySQL and FastAPI are available, open **Profile & Settings → Test Backend Connection** to verify live API + database status.

---

## Android Studio & Capacitor Workflow

LaboraX uses **Capacitor `^9.2.1`** (`appId: "com.laborax.app"`, `appName: "LaboraX"`, `webDir: "frontend"`) with `minSdkVersion = 26` (Android 8.0+, meeting the API 24+ requirement), `compileSdkVersion = 37`, and `targetSdkVersion = 37`.

### Syncing Web Changes to Android

Whenever you edit anything inside `frontend\`, copy & sync it into the Android project:

```powershell
cd "D:\Lab app\LaboraX"
npx.cmd cap sync android
```

Or use the npm scripts from `package.json`:

```powershell
npm.cmd run cap:sync    # runs: cap sync android
npm.cmd run cap:open    # opens D:\Lab app\LaboraX\android in Android Studio
npm.cmd run cap:android # syncs then opens Android Studio
```

### Building & Running in Android Studio

1. Open `D:\Lab app\LaboraX\android` in **Android Studio** (or run `npx.cmd cap open android`).
2. Wait for **Gradle Sync** to finish downloading dependencies on the first open (requires internet access).
3. Choose either an **Android Emulator** (API 24+) or a connected **physical Android phone** with USB Debugging enabled, then press **Run ▶**.

### Connecting the Android App to Your FastAPI Backend

> Even without connecting to FastAPI, the Android app works 100% offline using its bundled `chemicals.json` and local calculation engine!

1. **Android Emulator (`10.0.2.2`):**
   - On the Android Emulator, `127.0.0.1` refers to the emulator itself. Your Windows laptop's localhost is mapped to **`http://10.0.2.2:8000`**.
   - LaboraX automatically defaults to `http://10.0.2.2:8000` when running inside Capacitor native Android.
   - Keep FastAPI running on your laptop (`--host 127.0.0.1 --port 8000`).
2. **Physical Android Phone (same Wi-Fi LAN):**
   - Find your laptop's Wi-Fi IPv4 address using `ipconfig` in PowerShell (e.g. `192.168.1.42`).
   - Run FastAPI bound to all interfaces so the phone can reach it:
     ```powershell
     .\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
     ```
   - Add a **Windows Defender Firewall** inbound rule allowing TCP port `8000` on your **Private** network.
   - Add your laptop's LAN IP (`192.168.1.42`) to `android\app\src\main\res\xml\network_security_config.xml` (inside `<domain-config cleartextTrafficPermitted="true">`), re-run `npx.cmd cap sync android`, and rebuild.
   - In the LaboraX Android app, open **Profile & Settings → API Server URL** and enter `http://192.168.1.42:8000`.
   - Also include `http://192.168.1.42:8000` (if needed) in `CORS_ORIGINS` in `backend\.env` (note `http://localhost` is already included for Capacitor).

### Network Security (`network_security_config.xml` & Production HTTPS)

For local development, `capacitor.config.json` sets `"server": { "androidScheme": "http" }` and `android\app\src\main\res\xml\network_security_config.xml` allows cleartext HTTP **only** for `10.0.2.2`, `127.0.0.1`, and `localhost` — all other domains remain HTTPS-only.

**Before shipping a production APK/AAB:**
1. Host the FastAPI backend behind **HTTPS** (valid TLS certificate).
2. Change `"androidScheme"` in `capacitor.config.json` from `"http"` to `"https"`.
3. Remove `cleartextTrafficPermitted="true"` entries (or remove the dev `network_security_config` override) so all production traffic is strictly encrypted over HTTPS.

---

## Step-by-Step Verification Checklist

- [ ] `.\.venv\Scripts\python.exe -m pytest backend\tests -v` passes all tests.
- [ ] `GET http://127.0.0.1:8000/api/health` returns `{"status":"ok","application":"LaboraX"}` with HTTP `200`.
- [ ] Opening `http://127.0.0.1:8000` loads LaboraX with zero browser console errors and zero failed network requests.
- [ ] Molarity check: `NaCl` (MW `58.44`), `0.1 M`, `500 mL` → **`2.9220 g`** (`2,922.0 mg`).
- [ ] Normality check: `H₂SO₄` (MW `98.08`), `0.5 N`, `n = 2`, `250 mL` → Eq. Wt. **`49.04`**, **`6.1300 g`** (`6,130.0 mg`).
- [ ] Mass check: `250 mg` → `250,000 µg`, `250 mg`, `0.25 g`, `0.00025 kg`.
- [ ] Volume check: `50 mL` → `50,000 µL`, `50 mL`, `0.05 L`.
- [ ] Dark Mode toggle persists across page reloads.
- [ ] `database\test_connection.py` passes (once MySQL 8.x is installed & configured).
- [ ] `android\app\src\main\assets\public\index.html` and `assets\data\chemicals.json` exist after `npx.cmd cap sync android`.
- [ ] Android Studio opens `android\`, completes Gradle sync, and launches LaboraX cleanly on Emulator / device (once Android Studio is installed).

---

## Common Windows Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `npm.ps1 cannot be loaded because running scripts is disabled` | PowerShell `ExecutionPolicy` is `Undefined`/`Restricted` | Use **`npm.cmd`**, **`npx.cmd`**, and **`.\.venv\Scripts\python.exe`**, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `OSError: [Errno 10048]` / port `8000` already in use | Another uvicorn process is running | Find PID with `netstat -ano \| findstr :8000`, stop it with `Stop-Process -Id <PID> -Force`, or run on `--port 8001` |
| `/api/health/db` returns `503` | MySQL is not installed, service is stopped, or `backend\.env` password is wrong | Start `MySQL80` in `services.msc`, verify `DB_USER` / `DB_PASSWORD` in `backend\.env`, and run `database\test_connection.py` |
| Android app gets `ERR_CLEARTEXT_NOT_PERMITTED` | Requesting plain HTTP to a LAN IP not listed in `network_security_config.xml` | Add your laptop's LAN IP to `android\app\src\main\res\xml\network_security_config.xml`, run `npx.cmd cap sync android`, and rebuild (or use HTTPS) |
| Physical phone cannot reach laptop's port `8000` | Backend bound to `127.0.0.1` or Windows Firewall blocking port `8000` | Run uvicorn with `--host 0.0.0.0 --port 8000` and allow TCP `8000` on Private networks in Windows Defender Firewall |
| Gradle sync fails on first Android Studio open | Missing SDK/JDK or blocked network | In Android Studio check **Settings → Build Tools → Gradle** (use bundled JDK) and install Android SDK Platform + Build-Tools via **SDK Manager** |

---

## Cloud Deployment (TiDB Cloud Starter + Render + Vercel)

LaboraX deploys cleanly with zero code changes across three managed services:

1. **Database — TiDB Cloud Starter (MySQL-compatible, TLS required):**
   - Create a Starter cluster and copy the PyMySQL/MySQL connection URL.
   - Import `database/schema.sql` using a UTF-8 client (MySQL Workbench or `mysql --default-character-set=utf8mb4`).
   - Backend auto-normalizes `mysql://` → `mysql+pymysql://`, enforces `charset=utf8mb4`, and enables TLS via `certifi` when `DB_SSL=true` or the host contains `tidbcloud.com` (local `127.0.0.1` MySQL stays non-TLS).
2. **Backend API — Render (`render.yaml` Blueprint):**
   - Connect your GitHub repo in Render and deploy the `laborax-api` web service (`runtime: python`, `plan: free`, `buildCommand: pip install -r backend/requirements.txt`, `startCommand: uvicorn backend.main:app --host 0.0.0.0 --port $PORT`, `healthCheckPath: /api/health`).
   - Set secret env vars in the Render dashboard (`sync: false`):
     - `DATABASE_URL` — your TiDB Cloud connection string (never commit it!)
     - `CORS_ORIGINS` — exact Vercel HTTPS origin (e.g. `https://laborax.vercel.app`, plus any Capacitor/dev origins)
   - `PYTHON_VERSION=3.12.8`, `APP_ENV=production`, and `DB_SSL=true` are pre-set in `render.yaml`.
3. **Frontend — Vercel (Static Hosting):**
   - Import the repo with **Root Directory** set to `frontend` (uses `frontend/vercel.json` for security headers, caching, and SPA rewrites).
   - Set `window.LABORAX_CONFIG.apiBaseUrl` in `frontend/js/config.js` to your Render HTTPS origin (no trailing slash) before deploying — leave it `''` for local same-origin FastAPI dev.
   - Note: Vercel/Render free tier may take a few seconds to wake on first request; `api.js` automatically uses a `10000ms` timeout for remote HTTPS hosts while keeping `2500ms` locally.
4. **Android Release Check:**
   - Before building a production APK/AAB, update `capacitor.config.json` `"androidScheme"` to `"https"`, remove dev cleartext entries from `android/app/src/main/res/xml/network_security_config.xml`, set `apiBaseUrl` to your Render HTTPS URL, and re-run `npx.cmd cap sync android`.

---

## Git Commit Convention

Use **Conventional Commits** with scopes so website, backend, Android, test, and deployment history stays consistent:

| Prefix | Use for |
| --- | --- |
| `feat(backend):` | FastAPI endpoints, calculators, models, TLS/config features |
| `feat(frontend):` | HTML/CSS/ES6+ UI views, offline engine, visual features |
| `feat(android):` | Capacitor config, `AndroidManifest.xml`, `network_security_config.xml`, native sync |
| `fix(<scope>):` | Bug fixes (e.g. `fix(backend): sanitize NaN/Infinity in 422 handler`) |
| `test(suite):` | Automated tests, `test_vectors.json`, manual sheets, `run_all_tests.py` |
| `chore(deploy):` | `render.yaml`, `vercel.json`, `.gitignore`, dependency pins |
| `docs:` | `README.md`, `PRACTICE_GUIDE.md`, setup/troubleshooting updates |

Examples: `feat(frontend): add cloud API config loader`, `chore(deploy): add Render blueprint and Vercel config`, `fix(android): tighten cleartext allowlist`.

---

## AI Lab Assistant (Dual-Mode: Zero-Key Built-in + Optional Gemini 2.5 Flash)

LaboraX includes 6 deterministic-safe AI features accessible from **`#/ai`**, Home, Normality, Chemical Details, Calculation Results, Add Custom Chemical, and History:

1. **Natural-Language Problem Solver** (`/api/ai/parse`) — parses prompts like *"Make 250 mL of 0.1 M NaCl"* and computes exact mass via Decimal calculators.
2. **Context-Aware Lab Chat** (`/api/ai/chat`) — device-local `localStorage` chat (`laborax_ai_chat`, never stored in the shared public database).
3. **n-Factor & Reagent Safety Explainer** (`/api/ai/explain-reagent`) — stoichiometry, override warnings, and SDS handling reminders.
4. **Printable Bench SOP Generator** (`/api/ai/protocol`) — turns any calculation result into a ready-to-print SOP.
5. **Smart Formula MW Estimator** (`/api/ai/estimate-formula`) — exact IUPAC parser supporting parentheses (`Ca(OH)2`, `(NH4)2SO4`) and hydrates (`MgSO4·7H2O`).
6. **History & Experiment Insights** (`/api/ai/insights`) — summarizes runs, flags high concentrations / large batches / micro-weigh risks, and suggests templates.

**Security & rate limiting:** Per-IP sliding-window limiter (`AI_RATE_LIMIT_PER_MIN=30`), strict input caps, XSS escaping, and offline fallback (`frontend/js/modules/ai.js`).

**Optional Gemini 2.5 Flash upgrade ($0 free tier):**
1. Generate a free API key in Google AI Studio.
2. In **Render Dashboard → `laborax-api` → Environment**, add `GEMINI_API_KEY` *(never paste keys in chat or Git)*.
3. Save — LaboraX automatically switches from **`AI: Built-in Demo`** to **`AI: Gemini 2.5 Flash`** (with automatic fallback to Built-in Demo on errors/timeouts).
