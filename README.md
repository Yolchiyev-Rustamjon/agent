# AD BioGuard — Desktop Biometric Lock Agent

Premium fullscreen biometric authentication terminal built with
Python + pywebview + HTML/CSS/JS.

## Structure

```
agent/
├── main.py            ← Python backend (pywebview + API calls)
├── requirements.txt
└── ui/
    ├── index.html     ← UI shell + screen markup
    ├── style.css      ← Premium dark enterprise styling
    └── app.js         ← Frontend state machine
```

## Install

```bash
pip install -r requirements.txt
```

## Run

```bash
python main.py
```

## Configuration

The agent reads explicit environment variables. Production-safe defaults keep
developer and demo controls disabled; TLS verification is not disabled.

| Variable | Default | Description |
| --- | --- | --- |
| `ADBIOGUARD_ENV` | `production` | `production`, `development`, or `testing` |
| `ADBIOGUARD_API_BASE` | Current deployed HTTPS backend URL | External BioGuard Backend base URL |
| `ADBIOGUARD_DEV_MODE` | `false` | Enables the visible developer controls only when explicitly set |
| `ADBIOGUARD_DEMO_MODE` | `false` | Enables existing demo UI indication only when explicitly set |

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
