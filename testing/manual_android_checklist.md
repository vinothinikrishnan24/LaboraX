# LaboraX — Manual Android Testing Checklist (Capacitor + Android Studio)

Use this checklist after installing **Android Studio** (with JDK + Android SDK API 24+ / 37).
No automated emulator run is assumed until you complete these steps on your machine.

- **Project path**: `D:\Lab app\LaboraX`
- **Android package ID**: `com.laborax.app`
- **Configured SDK**: `minSdkVersion = 26` (≥ 24), `compileSdkVersion = 37`, `targetSdkVersion = 37`
- **Important PowerShell note**: Use `npm.cmd`, `npx.cmd`, and `.venv\Scripts\python.exe` (not `npm.ps1` / `Activate.ps1`).

---

## 1. Pre-Sync & Android Studio Opening

- [ ] Confirm latest frontend assets are synced into Android WebView bundle:
  ```powershell
  cd "D:\Lab app\LaboraX"
  npx.cmd cap sync android
  ```
- [ ] Confirm `android\app\src\main\assets\public\index.html` and `android\app\src\main\assets\public\assets\data\chemicals.json` exist.
- [ ] Verify automated parity check passes before launching:
  ```powershell
  .venv\Scripts\python.exe -m pytest testing\test_android_parity.py -v
  ```
- [ ] Open the project in Android Studio:
  ```powershell
  npx.cmd cap open android
  ```
- [ ] Wait for **Gradle Sync** to finish with zero errors (accept SDK/build-tools prompts if shown).

---

## 2. Local Backend Prep (Same Laptop)

Start FastAPI on `0.0.0.0` only while testing from a physical phone (use `127.0.0.1` when testing only from the Android Emulator):

- **Emulator only**:
  ```powershell
  cd "D:\Lab app\LaboraX"
  .venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
  ```
- **Physical phone on same Wi-Fi**:
  ```powershell
  cd "D:\Lab app\LaboraX"
  .venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
  ```
  Find your laptop LAN IPv4 address via `ipconfig` (example: `192.168.1.42`).

---

## 3. Android Emulator Checklist (`http://10.0.2.2:8000`)

- [ ] Launch an AVD running **Android 8.0+ (API 26+)** and press **Run ▶** in Android Studio.
- [ ] **AND-E01 App Launch & Splash**: LaboraX opens cleanly without white screen or crash; brand reads `LaboraX` (no `LabMate`).
- [ ] **AND-E02 Offline Mode (Server Stopped)**:
  - [ ] Home loads instantly; 36 chemicals appear in Database (search `NaCl` → 1, filter `Acids` → 5).
  - [ ] Molarity `NaCl 0.1 M, 500 mL` → `2.9220 g` (`2,922.0 mg`, 5 steps).
  - [ ] Normality `H₂SO₄ 0.5 N, n=2, 250 mL` → `Eq. Wt. 49.04`, `6.1300 g` (5 steps).
  - [ ] Mass `250 mg` → `250,000 µg | 0.25 g | 0.00025 kg`; Volume `50 mL` → `50,000 µL | 0.05 L`.
- [ ] **AND-E03 Safe Area & Bottom Navigation**:
  - [ ] Bottom nav (`Home`, `Calculators`, `Database`, `History`, `Profile`) does not overlap Android gesture bar / navigation buttons.
  - [ ] Top bar does not overlap camera cutout / status bar (`viewport-fit=cover` safe spacing).
  - [ ] Zero horizontal overflow on portrait phone screen; scrolling feels smooth.
- [ ] **AND-E04 Persistence & Theme**:
  - [ ] Toggle Dark Mode ON in Profile → force-close app → reopen → stays Dark Mode.
  - [ ] Save a calculation → force-close → reopen → still listed under History.
- [ ] **AND-E05 Emulator Backend Reachability (`10.0.2.2`)**:
  - [ ] With uvicorn running on `127.0.0.1:8000`, open **Profile & Settings** → tap **Test Backend Connection**.
  - [ ] Confirm `/api/health` is reached via `http://10.0.2.2:8000` (and DB status reports honest 503 offline message if MySQL isn't installed yet, or connected if MySQL is running).
- [ ] **AND-E06 Logcat Sanity**: In Android Studio Logcat (filter `com.laborax.app`), confirm zero uncaught JS/WebView exceptions or missing asset 404s.

---

## 4. Physical Android Phone Checklist (Same Wi-Fi LAN IP)

- [ ] Enable **USB Debugging** on the phone, connect via USB, and allow debugging prompt.
- [ ] Temporarily allow your laptop's LAN IP (e.g., `192.168.1.42`) in:
  `android\app\src\main\res\xml\network_security_config.xml`
  ```xml
  <domain includeSubdomains="false">192.168.1.42</domain>
  ```
  > **Security reminder**: Remove the temporary LAN IP and keep `<base-config cleartextTrafficPermitted="false" />` before any production build. Use **HTTPS** in production!
- [ ] Allow TCP port `8000` on **Private** network in Windows Defender Firewall (remove rule after testing if desired).
- [ ] Re-run `npx.cmd cap sync android` and deploy to the physical device via Android Studio.
- [ ] **AND-P01 Offline Bench Test**: Turn on **Airplane Mode** → verify calculators, 36 chemicals, templates, and history all work offline.
- [ ] **AND-P02 LAN API Connection**: Turn Wi-Fi back on → open **Profile & Settings** → set **API Server URL** to `http://<YOUR_LAN_IP>:8000` → tap **Test Backend Connection**.
- [ ] **AND-P03 Touch & Keyboard Usability**: Numeric inputs open clean numeric/decimal keyboard; buttons are easy to tap with one hand; `<select>` dropdowns show a single clean chevron.
- [ ] **AND-P04 Rotation & Back Button**: Rotate to landscape and back; verify Android hardware/gesture Back navigates smoothly without unintended data loss.
- [ ] **AND-P05 Copy Result**: Tap **Copy Result** and paste into a notes app to confirm clean `µg / mg / g` formatting.

---

## 5. Sign-Off

| Target | Device / AVD | API Level | App Version | Status | Notes |
| --- | --- | --- | --- | --- | --- |
| Emulator |  |  | 1.0.0 | NOT RUN |  |
| Physical Phone |  |  | 1.0.0 | NOT RUN |  |

Tester: ____________________   Date: ____________________
