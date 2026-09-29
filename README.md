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
| `ADBIOGUARD_DEV_MODE` | `true` in development/testing, otherwise `false` | Enables the visible developer controls |
| `ADBIOGUARD_DEMO_MODE` | `true` in development/testing, otherwise `false` | Enables the existing demo UI indication |

To run the existing desktop flow in demo mode:

```powershell
$env:ADBIOGUARD_ENV = 'development'
$env:ADBIOGUARD_API_BASE = 'https://denny-halolike-tenisha.ngrok-free.dev'
python main.py
```

The development profile enables demo mode automatically. Set
`ADBIOGUARD_DEMO_MODE = 'false'` if you need the development profile without
the demo indicator.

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
$env:ADBIOGUARD_API_BASE = 'https://denny-halolike-tenisha.ngrok-free.dev'
python main.py
```

## Tests

The Phase 2 core/provider tests are OS-independent and do not require Windows
Hello, a camera, pywin32, or a live backend:

```bash
python3 -m unittest discover -v
```

The primary `main.py` entrypoint remains the Windows runtime because it uses
the existing Windows lock UI. The separate macOS demo launcher below exercises
the shared agent flow without Windows APIs.

## macOS demo

The cross-platform demo launcher does not invoke Windows APIs:

```bash
export ADBIOGUARD_ENV=development
export ADBIOGUARD_API_BASE='https://denny-halolike-tenisha.ngrok-free.dev'
python main_macos.py
```

It uses `MacOSPlatformAdapter` and the macOS Keychain storage contract. macOS
system-login/PAM integration and hardware-backed passkeys are not implemented
yet; this launcher is for testing the shared UI, API client, face flow, and QR
remote-approval flow.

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

## Backend integration contract

The BioGuard Backend is a separate Django project. This repository contains
only the Agent and communicates with the Backend over HTTPS. Backend models,
views, migrations, and authentication implementation must not be copied into
this repository.

### Legacy compatibility

The deployed Windows activation flow remains unchanged:

```text
POST /api/agent/activate/
```

```json
{
  "activation_code": "...",
  "device_uuid": "...",
  "windows_license": "...",
  "public_key": "..."
}
```

The current macOS compatibility flow uses the same endpoint with:

```json
{
  "windows_license": "UNKNOWN"
}
```

The device must already be pre-provisioned by an administrator with the exact
Agent `device_uuid`/`pc_id` and matching license value. The Agent does not
auto-create devices during legacy activation.

### Platform-neutral enrollment (Backend contract)

The agreed future endpoint is separate from the admin session endpoint:

```text
POST /api/agent/devices/enroll/
```

It must reuse the existing organization binding, expiration, and one-time
semantics of the organization enrollment token. The target request is:

```json
{
  "platform": "macos",
  "device_id": "...",
  "identifiers": {
    "platform_uuid": "...",
    "serial": "..."
  },
  "location": "...",
  "enrollment_token": "...",
  "public_key": "-----BEGIN PUBLIC KEY-----...",
  "attestation": null
}
```

The corresponding Device model should be extended additively. Existing
`pc_id` and `license` fields remain for Windows compatibility; new nullable
fields are expected for `platform`, `identifiers`, `attestation`, and
`enrollment_status`. The existing `POST /api/devices` admin workflow should
not be repurposed as an Agent bearer-token endpoint.

Enrollment requirements:

- bind the token to one organization;
- enforce expiry, one-time use, and rate limits;
- validate the public key as PEM SubjectPublicKeyInfo;
- require proof of possession of the submitted private key;
- never receive or store the private key;
- do not overwrite an active public key without explicit re-enrollment;
- enforce uniqueness for organization + platform + device ID;
- record enrollment audit events;
- return device ID, platform, certificate ID, and enrollment status.

`attestation: null` must never be treated as hardware-backed or company-owned.
UUIDs, serial numbers, MachineGuid, Product ID, and Linux machine-id are
lookup/metadata values, not cryptographic proof.

### Platform identifiers

The current Agent behavior and target direction are:

| Platform | Current/legacy identifier | Target metadata | Strong proof |
| --- | --- | --- | --- |
| Windows | MachineGuid and Product ID | platform-specific identifiers | TPM/Windows Hello key |
| macOS | persistent Agent UUID; legacy license is `UNKNOWN` | platform UUID/serial metadata | Secure Enclave key |
| Linux | persistent Agent UUID fallback | machine-id/product UUID metadata | TPM2/FIDO2 key |

Platform identifiers can detect duplicates but can be changed or cloned. The
registered public key and proof-of-possession signature are the security
boundary.

### Signed requests

Legacy requests currently retain the deployed `device_id:timestamp` signature
protocol for compatibility. It must not be changed in-place.

New authentication endpoints should use a versioned canonical payload:

```text
BIOGUARD-AGENT-REQUEST-V1
HTTP_METHOD
REQUEST_PATH
SHA256(RAW_BODY)
TIMESTAMP
NONCE
DEVICE_ID
```

The payload is signed by the registered private key. Suggested headers are:

```text
X-BioGuard-Device-ID
X-BioGuard-Certificate-ID
X-BioGuard-Timestamp
X-BioGuard-Nonce
X-BioGuard-Signature
```

The Backend must verify the method, path, body digest, timestamp window,
single-use nonce, certificate/device binding, active device status, and public
key signature. This new envelope is not applied to legacy activation or face/
QR endpoints until a compatible migration is explicitly completed.

### Current Agent status

The Agent currently implements the legacy API compatibility layer and provider
abstractions. The platform-neutral enrollment request/response models and
`BioGuardApiClient.enroll_device()` contract are now implemented and covered by
tests, but no UI flow calls them yet. The new signed-request client and
platform-specific hardware key providers remain pending the Backend’s final
request/response schema.
