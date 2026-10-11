# AD BioGuard — Desktop Biometric Lock Agent

Premium fullscreen biometric authentication terminal built with
Python + pywebview + HTML/CSS/JS.

### Agent versiyalari

**[📦 Versiyalarni ko‘rish va yuklab olish](releases/README.md)**

Windows, Linux va macOS versiyalari alohida yuritiladi. Katalogda har bir
OSning versiyasi, tayyorlik holati va yuklab olish sahifasi ko‘rsatiladi.

## Structure

```text
agent/
├── main.py                  # Shared launcher
├── app/                     # Bootstrap, UI controller and asset paths
├── core/                    # Authentication, configuration and backend client
├── providers/               # Face and remote phone approval
├── platform_adapters/
│   ├── windows/             # Implemented Windows runtime and OS integration
│   ├── linux/               # Explicitly unavailable placeholders
│   └── macos/               # Explicitly unavailable placeholders
├── storage/                 # Secure-storage interfaces and legacy persistence
├── services/                # LAN discovery and agent state
├── ui/                      # Shared HTML/CSS/JS
├── builders/                # OS-specific build files in one common directory
├── tests/
└── docs/
```

Windows integration lives in `platform_adapters/windows/`; shared orchestration
lives in `app/`, and shared services live in `services/`.
The application still runs on Windows; Linux/macOS runtime support is not
implemented. See [migration report](docs/platform-migration-report.md).

## Install

```bash
pip install -r requirements.txt
```

## Run

```bash
python main.py
```

## Configuration

The agent reads explicit environment variables. Demo mode is enabled by default
and keeps the real lock behavior while exposing SIMULATE and EXIT controls.
TLS verification is not disabled.

Pre-release project rule: **SIMULATE** and **EXIT** remain visible in every
OS agent until the user explicitly approves production release. Environment
variables cannot hide them while `PRE_RELEASE` is enabled. See `AGENTS.md`.

The same agent supports local, ngrok, and custom HTTPS backends. Set
`ADBIOGUARD_API_BASE` before starting it; all API requests and phone approval
QR URLs use this address. Loopback HTTP (`localhost`, `127.0.0.1`, `::1`) also
works in production mode. Remote production backends require HTTPS.
Ngrok requests include the browser-warning bypass header.

```powershell
# Choose the backend for this run:
$env:ADBIOGUARD_API_BASE = 'http://localhost:8000'
# Or: 'https://sibilantly-penanceless-young.ngrok-free.dev'
# Or: 'https://adauth.tech'
python main.py
```

For phone QR approval, use a backend address reachable from the phone.
`localhost` in a phone browser points to the phone itself; use the ngrok or
public HTTPS address for that flow. The backend must serve the documented
API endpoints and `/agent/mobile/` routes on the selected domain.

| Variable | Default | Description |
| --- | --- | --- |
| `ADBIOGUARD_ENV` | `production` | `production`, `development`, or `testing` |
| `ADBIOGUARD_API_BASE` | Current deployed HTTPS backend URL | External BioGuard Backend base URL |
| `ADBIOGUARD_DEV_MODE` | `false` | Enables the visible developer controls only when explicitly set |
| `ADBIOGUARD_DEMO_MODE` | `true` | Pre-release forces SIMULATE and EXIT visible; this setting applies after release |

Example for a local development backend:

```powershell
$env:ADBIOGUARD_ENV = 'development'
$env:ADBIOGUARD_API_BASE = 'http://localhost:8000'
$env:ADBIOGUARD_DEV_MODE = 'true'
python main.py
```

Production deployments should explicitly set:

```powershell
$env:ADBIOGUARD_ENV = 'production'
$env:ADBIOGUARD_API_BASE = 'https://sibilantly-penanceless-young.ngrok-free.dev'
$env:ADBIOGUARD_DEMO_MODE = 'true' # pre-release SIMULATE and EXIT stay visible
python main.py
```

## Tests

The Phase 2 core/provider tests are OS-independent and do not require Windows
Hello, a camera, pywin32, or a live backend:

```bash
python3 -m unittest discover -v
```

The full application remains a Windows runtime at this stage because its UI
entrypoint uses pywebview Edge Chromium and the existing Windows lock UI.

## Flow

```
Fullscreen launches
    ↓
Session created  →  Method selection screen
    ↓
User picks ONE:
  ┌─────────────────┐    ┌─────────────────┐
  │   ⬡ Face Scan  │ OR │ ◈ Fingerprint   │
  └─────────────────┘    └─────────────────┘
         ↓                       ↓
  Webcam capture          QR code + polling
  → POST /api/face/       → phone scans QR
    agent/check/          → backend confirms
         ↓                       ↓
         └──────── verified ─────┘
                      ↓
              Success screen
                      ↓
              Window closes
```

## Backend endpoints expected

```
POST /api/agent/session/start/
     body: { username }
     resp: { session_id }

POST /api/face/agent/check/
     body: { session_id, username, image }  ← base64 JPEG
     resp: { status: "verified" | "mismatch" | "not_found" }

GET  /api/fingerprint/phone/status/{session_id}/
     resp: "pending" | "completed" | "expired"
```
# agent

## Windows packaging

Run from the project root after generating `icon.ico` and supplying
`ui/qrcode.min.js` (the CI workflow already does both):

```powershell
pyinstaller builders/windows/bioguard.spec --noconfirm
pyinstaller builders/windows/bioguard-lifecycle.spec --noconfirm
& 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe' builders/windows/bioguard_installer.iss
```

All builder files live under `builders/`; root build entrypoints have been removed.

Windows Setup validates the organization token before copying agent files.
Removal requires an online, device-specific one-time admin/owner code.
See [installation, removal and recovery](docs/windows-installer-cancellation.md)
for deployment dependencies and remaining Windows VM checks.
