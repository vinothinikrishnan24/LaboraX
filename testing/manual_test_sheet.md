# LaboraX — Manual Verification Test Sheet

- **Application**: LaboraX (`D:\Lab app\LaboraX`)
- **Total rows**: 56 (52 automated-vector IDs + 4 human-only checks `HUM-01..HUM-04`)
- **Status values**: `NOT RUN` | `PASS` | `FAIL` | `SKIP` | `BLOCKED`
- **Spreadsheet copy**: `testing/manual_test_sheet.csv` (exact same rows & IDs, UTF-8 with BOM for clean Excel display of `µ`)
- **Android follow-up checklist**: `testing/manual_android_checklist.md`

> **Scientific rounding note (`NRM-03`)**: `database/seed_chemicals.json` stores Sodium Carbonate (`Na2CO3`, MW `105.99`, `n=2`) `eq_weight = 52.99` (matching Python `round(105.99 / 2, 2)` and unrounded IUPAC `105.988 / 2 = 52.994`), whereas exact unrounded division inside the Molarity/Normality calculators yields `52.995 g/eq` and `13.24875 g` for `0.25 N` in `1.0 L`.

| Test ID | Feature | Preconditions | Steps | Exact Input | Expected Output | Actual Output | Status | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SMK-01 | Smoke: API Health | Backend running on 127.0.0.1:8000 | Open or GET /api/health | GET /api/health | HTTP 200 {"status":"ok","application":"LaboraX"} |  | NOT RUN | Must succeed even without MySQL. |
| SMK-02 | Smoke: DB Health Offline | MySQL stopped / not installed | GET /api/health/db | GET /api/health/db | HTTP 503 with db_connected:false; no password/DSN/traceback |  | NOT RUN | Expect PASS when DB absent returns clean 503. |
| SMK-03 | Smoke: Unknown API 404 | Backend running | GET /api/unknown-route | GET /api/unknown-route | HTTP 404 JSON (not HTML index.html) |  | NOT RUN |  |
| SMK-04 | Smoke: Static Assets & Brand | Backend running | Load /, CSS, JS, chemicals.json | GET /, /css/style.css, /css/responsive.css, /js/app.js, /assets/data/chemicals.json | All HTTP 200 with valid MIME types; 0 occurrences of 'LabMate' |  | NOT RUN |  |
| SMK-05 | Smoke: DB Route Offline | MySQL stopped / not installed | GET /api/chemicals | GET /api/chemicals | HTTP 503 clean offline JSON (never HTTP 500) |  | NOT RUN |  |
| MOL-01 | Molarity: NaCl 0.1 M | App open on #/molarity | Enter fields and click Calculate | NaCl, MW=58.44, M=0.1, V=500 mL | 2.9220 g \| 2,922.0 mg \| 2.922e+6 µg \| 500 mL (0.5 L) \| 5 steps |  | NOT RUN | Primary saline benchmark. |
| MOL-02 | Molarity: IAA 1.0 mM | App open on #/molarity | Enter fields and click Calculate | IAA (C10H9NO2), MW=175.18, M=0.001, V=100 mL | 0.017518 g \| 17.518 mg \| 17,518 µg \| 100 mL (0.1 L) \| 5 steps |  | NOT RUN | Matches starter IAA template. |
| MOL-03 | Molarity: Tris 1.0 M | App open on #/molarity | Enter fields, select unit L, click Calculate | Tris Base (C4H11NO3), MW=121.14, M=1.0, V=1.0 L | 121.1400 g \| 121,140.0 mg \| 1000 mL (1 L) \| 5 steps |  | NOT RUN | Matches starter Tris template. |
| MOL-04 | Molarity: Micro-scale uL | App open on #/molarity | Enter fields, select unit µL, click Calculate | NaCl, MW=58.44, M=0.5, V=500 µL | 0.01461 g \| 14.61 mg \| 14,610 µg \| 0.5 mL (0.0005 L) \| 5 steps |  | NOT RUN | Verifies µL unit scaling. |
| MOL-05 | Molarity: Invalid Inputs | App open on #/molarity | Test molarity=0, -1, and MW=0; submit | M=0; M=-1; MW=0 (V=500 mL) | API returns 422; UI shows inline validation error, no NaN/crash |  | NOT RUN |  |
| NRM-01 | Normality: H2SO4 0.5 N | App open on #/normality | Verify amber warning, enter fields, calculate | H2SO4, MW=98.08, N=0.5, n=2, V=250 mL | Eq. Wt. 49.04 g/eq \| 6.1300 g \| 6,130.0 mg \| 250 mL \| 5 steps |  | NOT RUN | Check diprotic amber hint. |
| NRM-02 | Normality: NaOH 1.0 N | App open on #/normality | Enter fields and click Calculate | NaOH, MW=40.0, N=1.0, n=1, V=500 mL | Eq. Wt. 40 g/eq \| 20.0000 g \| 20,000.0 mg \| 500 mL \| 5 steps |  | NOT RUN |  |
| NRM-03 | Normality: Na2CO3 0.25 N | App open on #/normality | Enter fields and click Calculate | Na2CO3, MW=105.99, N=0.25, n=2, V=1.0 L | Exact math: Eq. Wt. 52.995 g/eq \| 13.24875 g \| 13,248.75 mg |  | NOT RUN | Note: seed_chemicals.json stores eq_weight=52.99 (rounded 2 dp). |
| NRM-04 | Normality: Invalid n-factor | App open on #/normality | Enter n=0 and n=-2; submit | n_factor=0; n_factor=-2 (H2SO4, 0.5 N, 250 mL) | API returns 422; UI rejects with clear inline error |  | NOT RUN |  |
| MAS-01 | Mass Conv: 250 mg | App open on #/mass | Enter 250, select mg, convert | 250 mg | 250,000 µg \| 250 mg \| 0.25 g \| 0.00025 kg |  | NOT RUN | Active mg tile highlighted. |
| MAS-02 | Mass Conv: 1.5 kg | App open on #/mass | Enter 1.5, select kg, convert | 1.5 kg | 1.5e+9 µg \| 1,500,000 mg \| 1,500 g \| 1.5 kg |  | NOT RUN |  |
| MAS-03 | Mass Conv: 0 g boundary | App open on #/mass | Enter 0, select g, convert | 0 g | 0 µg \| 0 mg \| 0 g \| 0 kg |  | NOT RUN | Non-negative boundary allowed. |
| MAS-04 | Mass Conv: Invalid -5 mg | App open on #/mass | Enter -5, select mg, convert | -5 mg | API returns 422; UI shows validation error |  | NOT RUN |  |
| VOL-01 | Volume Conv: 50 mL | App open on #/volume | Enter 50, select mL, convert | 50 mL | 50,000 µL \| 50 mL \| 0.05 L |  | NOT RUN | Active mL tile highlighted. |
| VOL-02 | Volume Conv: 2500 uL | App open on #/volume | Enter 2500, select µL, convert | 2500 µL | 2,500 µL \| 2.5 mL \| 0.0025 L |  | NOT RUN |  |
| VOL-03 | Volume Conv: 0 L boundary | App open on #/volume | Enter 0, select L, convert | 0 L | 0 µL \| 0 mL \| 0 L |  | NOT RUN | Non-negative boundary allowed. |
| VOL-04 | Volume Conv: Invalid -10 mL | App open on #/volume | Enter -10, select mL, convert | -10 mL | API returns 422; UI shows validation error |  | NOT RUN |  |
| CHM-01 | Chemicals: Offline Load | Open #/database (offline OK) | Count displayed reagents and favorites on Home | frontend/assets/data/chemicals.json | 36 verified reagents loaded; NaCl & IAA favorited |  | NOT RUN |  |
| CHM-02 | Chemicals: Search & Filter | Open #/database | Search 'NaCl'; clear and select 'Acids' chip | q=NaCl; category=Acids | Search returns 1 (Sodium Chloride); Acids returns 5 reagents |  | NOT RUN | H2SO4, HCl, Citric, Acetic, Boric. |
| CHM-03 | Chemicals: Favorite Toggle | Open Tris Base detail page | Click star toggle, reload browser | Tris Base (Tromethamine) | Star turns active and stays favorited after reload |  | NOT RUN |  |
| CHM-04 | Chemicals: Session MW Override | Open NaCl detail page | Change MW to 60.0, use in Molarity, then reload | NaCl override MW=60.0 | Amber override warning shown; calc uses 60.0; reload keeps 58.44 |  | NOT RUN | Never mutates verified record. |
| CHM-05 | Chemicals: Add Custom Reagent | Open #/database | Click + Add Custom Chemical, fill form, save | Sodium Acetate, C2H3NaO2, MW=82.03, Buffers | Appears in list with Custom badge (count 37); searchable |  | NOT RUN |  |
| HIS-01 | History: Starter Seed Rows | Fresh localStorage; open #/history | Inspect initial history rows | #/history | 2 starter rows present: NaCl 0.1 M and Sulfuric Acid 0.5 N |  | NOT RUN |  |
| HIS-02 | History: Save Calculation | Complete MOL-01 on #/molarity | Click Save Calculation, check #/history | MOL-01 result | History count increments by 1; NaCl run visible |  | NOT RUN |  |
| HIS-03 | History: Filter Chips | Multiple calc types in history | Click All, Molarity, Normality, Mass & Volume chips | All / Molarity / Normality / Mass & Volume | Each chip filters list accurately |  | NOT RUN |  |
| HIS-04 | History: View / Reuse / Edit | Open #/history with >=1 row | Test View, Reuse, and Edit title/notes | Title='Edited PBS Stock', Notes='Updated bench note' | View opens report; Reuse pre-fills calc; Edit saves title & notes |  | NOT RUN |  |
| HIS-05 | History: Delete Modal | Open #/history with >=1 row | Click Delete History -> Cancel, then Delete History -> Confirm | Cancel then Confirm | In-app modal used (no window.confirm); Cancel keeps, Confirm clears |  | NOT RUN |  |
| TPL-01 | Templates: Starter Presets | Open #/templates | Inspect initial bookmarked templates | #/templates | 2 presets: IAA Plant Growth Stock (1.0 mM) & Tris-HCl Buffer Base (1.0 M) |  | NOT RUN |  |
| TPL-02 | Templates: Load Template | Open #/templates | Click Load Template on IAA 1.0 mM | IAA Plant Growth Stock (1.0 mM) | Navigates to #/molarity pre-filled; calculates 17.518 mg in 100 mL |  | NOT RUN |  |
| TPL-03 | Templates: Save & Delete | Open #/molarity then #/templates | Save custom template, confirm listed, then delete | Custom Saline Test Template | Added to list and cleanly deleted |  | NOT RUN |  |
| SET-01 | Settings: Researcher Profile | Open #/profile | Update name & role, save, reload | Dr. Ananya Rao / Plant Biotech Lab | Header profile chip updates and persists after reload |  | NOT RUN |  |
| SET-02 | Settings: Dark Mode Toggle | Open #/profile | Toggle Dark Mode ON, reload, toggle OFF | true -> reload -> false | data-theme='dark' persists after reload; toggles back to light |  | NOT RUN |  |
| SET-03 | Settings: Default Volume Unit | Open #/profile | Set Default Volume Unit to L, visit #/molarity | default_volume_unit=L | Molarity Calculator volume unit selector defaults to L |  | NOT RUN |  |
| SET-04 | Settings: API URL & Test Conn | Open #/profile (MySQL absent) | Click Test Backend Connection | action=test_connection | Honest offline DB feedback displayed cleanly; no crash |  | NOT RUN |  |
| UI-01 | UI: Desktop 1280x800 | Chrome viewport 1280x800 | Check sidebar width, select carets, scrollWidth | 1280x800 | Sidebar >=248px; single <select> chevron; zero horizontal overflow |  | NOT RUN | Visual check on desktop_molarity.png. |
| UI-02 | UI: Tablet & Mobile Layout | Test 900x800 & 390x844 viewports | Check compact sidebar, Offline card, bottom nav | 900x800; 390x844 | No word-wrap card on tablet; bottom nav on mobile; 0 overflow |  | NOT RUN | Visual check tablet/mobile screenshots. |
| UI-03 | UI: Export PDF Container | Run MOL-01 and open report | Click Export PDF and inspect #print-report | MOL-01 report | #print-report populated with LaboraX letterhead & 2.9220 g |  | NOT RUN |  |
| UI-04 | UI: XSS Escaping Safety | Open Add Chemical or Edit History | Enter script tag payload, save, view DOM | <script>alert(1)</script> | Rendered strictly as harmless text; 0 alert dialogs or script tags |  | NOT RUN |  |
| DB-01 | DB: 4-Table ORM CRUD | Isolated SQLite in-memory engine | Run CRUD on all 4 SQLAlchemy models | chemicals, calculation_history, saved_templates, user_settings | Create/Read/Update/Delete pass on all 4 tables |  | NOT RUN | Automated via test_db_crud.py. |
| DB-02 | DB: FK ON DELETE SET NULL | Linked chemical + history + template | Delete chemical and query child rows | DELETE referenced chemical | History & template survive with chemical_id=NULL |  | NOT RUN |  |
| DB-03 | DB: Singleton user_settings | SQLite CHECK constraint enabled | Insert id=1 then attempt id=2 | user_settings.id=2 | id=1 succeeds; id=2 rejected by constraint |  | NOT RUN |  |
| DB-04 | DB: Unique CAS Constraint | chemicals table seeded | Insert duplicate CAS 7647-14-5 | cas_number='7647-14-5' | Raises IntegrityError |  | NOT RUN |  |
| DB-05 | DB: Live MySQL 8.x Test | MySQL 8.x optional (not installed) | Run test_db_mysql_live.py | backend/.env credentials | Clean SKIP until MySQL installed; PASS after schema.sql imported |  | NOT RUN |  |
| AND-01 | Android: Capacitor Config | Project root exists | Inspect capacitor.config.json | capacitor.config.json | appId=com.laborax.app, appName=LaboraX, webDir=frontend |  | NOT RUN |  |
| AND-02 | Android: minSdkVersion | android/ folder synced | Inspect android/variables.gradle | android/variables.gradle | minSdkVersion >= 24 (configured 26) |  | NOT RUN |  |
| AND-03 | Android: Manifest & Net Sec | android/ folder synced | Inspect AndroidManifest.xml & network_security_config.xml | Manifest + XML | INTERNET permission + base cleartext=false + dev allowlist |  | NOT RUN |  |
| AND-04 | Android: 3-Way Asset Parity | android/ synced with frontend/ | Compare SHA-256 of chemicals.json & synced web files | database/, frontend/, android/.../public/ | 100% byte-identical SHA-256 and synced CSS/JS/HTML |  | NOT RUN |  |
| HUM-01 | Human: Keyboard Tab Order | Chrome open on #/molarity | Press Tab through inputs & buttons, Shift+Tab back, Enter to submit | Keyboard only | Logical focus order, crisp visible focus rings, no focus trap |  | NOT RUN | Manual human check. |
| HUM-02 | Human: Clipboard Paste | Run MOL-01, click Copy Result | Paste into Notepad and Excel | MOL-01 report copy button | Clean formatted LaboraX text with g/mg/µg and 5 steps pasted |  | NOT RUN | Manual human check. |
| HUM-03 | Human: Real OS Print Preview | Run MOL-01, click Export PDF | Inspect Windows/Chrome Print Preview dialog | Export PDF -> Print Preview | Clean single/two-page white report; sidebar/nav/buttons hidden |  | NOT RUN | Manual human check. |
| HUM-04 | Human: Offline Hard Reload | DevTools Network -> Offline (or stop server) | Hard reload browser tab, run MOL-01 & search chemicals | Offline mode | App loads offline, 36 chemicals searchable, calculations succeed |  | NOT RUN | Manual human check. |

## Quick Human-Only Sign-Off Summary

- [ ] **Keyboard Tab order (`HUM-01`)** — all calculator forms, chips, and modals reachable with visible focus rings.
- [ ] **Clipboard copy & paste (`HUM-02`)** — pasted report in Notepad/Excel preserves `µ` units and clean formatting.
- [ ] **Real OS Print Preview (`HUM-03`)** — Export PDF shows crisp letterhead & steps with nav/buttons hidden.
- [ ] **Offline hard reload (`HUM-04`)** — calculators and 36-chemical database work cleanly with server/network off.

Tester: ____________________   Date: ____________________   Build/Commit: ____________________
