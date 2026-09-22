# AD BioGuard Agent architecture

## Scope and boundary

This repository contains the AD BioGuard desktop agent only. The BioGuard
Backend is an external HTTPS service; this repository must not contain Django
models, migrations, authentication views, or a replacement backend.

## Current runtime architecture

`main.py` is a Windows-only entrypoint. It constructs a pywebview window,
imports Windows locking modules, and exposes `windows.bioguard_api.BioGuardAPI`
directly to the HTML/JavaScript UI. `BioGuardAPI` starts sessions, uploads a
webcam frame for face verification, polls phone-approval endpoints, controls
the Windows lock UI, and calls standalone HTTP helper functions.

`api.client` performs backend requests; `core.activation` performs device
activation; `core.cert` manages RSA key/certificate files; and `core.offline`
contains local password fallback. The active factors are webcam face
verification and remote phone biometric approval. There is no native desktop
fingerprint provider, Windows Hello provider, FIDO2 provider, common policy
engine, audit queue, or test suite.

## Incremental target architecture

```mermaid
flowchart TD
    UI[pywebview UI] --> APP[Windows UI orchestration]
    APP --> AUTH[core.auth.AuthenticationManager]
    AUTH --> PROVIDER[providers.AuthProvider]
    PROVIDER --> FACE[BioGuardFaceProvider]
    PROVIDER --> REMOTE[RemoteApprovalProvider]
    AUTH --> API[core.network.BioGuardApiClient]
    APP --> PLATFORM[platform_adapters.PlatformAdapter]
    PLATFORM --> WINDOWS[WindowsPlatformAdapter]
    API --> BACKEND[External BioGuard Backend over HTTPS]
    API -. legacy compatibility .-> LEGACY[api.client helpers]
    PLATFORM --> STORAGE[storage.SecureStorage]
```

The name `platform_adapters` is intentional: a top-level `platform` package
would shadow Python's standard-library `platform` module.

### Dependency rules

- `core.auth`, `core.network`, and `storage.base` are OS-independent and must
  not import `win32*`, `ctypes.windll`, or modules under `windows`.
- Providers return normalized `AuthResult` values; providers do not call
  JavaScript directly.
- `WindowsPlatformAdapter` is the only new component that imports the existing
  Windows session, display, overlay, keyboard, taskbar, and monitor modules.
- UI callbacks stay in the orchestration layer.
- `BioGuardApiClient` owns backend communication. `api.client` preserves
  `api_post`, `api_get`, and `is_online` as compatibility wrappers.

## Phase 2 migration map

| Existing responsibility | Phase 2 destination | Compatibility strategy |
| --- | --- | --- |
| `api.client` helpers | `core.network.BioGuardApiClient` | Preserve function signatures as wrappers. |
| Activation requests | `BioGuardApiClient` | Preserve activation endpoint paths, payloads, timeout, and backend error detail. |
| Webcam POST to `/api/face/agent/check/` | `BioGuardFaceProvider` | Keep payload and backend statuses unchanged. |
| Phone QR polling | `RemoteApprovalProvider` | Keep QR URLs, intervals, timeouts, and statuses unchanged. |
| `BioGuardAPI` auth decisions | `AuthenticationManager` | Keep pywebview methods and JS callbacks unchanged. |
| Windows session/lock/display calls | `WindowsPlatformAdapter` | Delegate to existing functions without moving them yet. |
| `core.cert` | Legacy compatibility signer | Do not change deployed signature protocol in Phase 2. |
| `core.offline` | Legacy offline path | Do not label it policy-authorized until signed policy exists. |

`WindowsHelloProvider` and `FIDO2Provider` are intentionally excluded from
Phase 2. A provider interface alone is not proof of a secure platform
credential; both require backend registration and assertion verification.

## Bootstrap direction

The current `main.py` remains the Windows entrypoint. A small factory will
construct dependencies explicitly:

```python
platform = WindowsPlatformAdapter()
api_client = BioGuardApiClient(settings)
providers = [BioGuardFaceProvider(api_client), RemoteApprovalProvider(api_client)]
authentication = AuthenticationManager(providers)
```

The existing `BioGuardAPI` receives these dependencies. Later platform
entrypoints can construct Linux and macOS adapters with the same contracts.

## Deferred architecture

- Server-issued, one-time cryptographic challenges and server-side assertion
  verification.
- Credential/device registration and revocation model.
- Signed, expiring offline policy and secure event queue.
- Native Windows Hello, FIDO2, Linux, macOS, Android, and iOS providers.
- OS-native secure storage beyond the Windows compatibility wrapper.
