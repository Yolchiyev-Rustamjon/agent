# AD BioGuard Agent architecture

## Scope and boundary

This repository contains the AD BioGuard desktop agent only. The BioGuard
Backend is an external HTTPS service; this repository must not contain Django
models, migrations, authentication views, or a replacement backend.

## Current runtime architecture

`main.py` delegates to `app.bootstrap`, which selects the operating system
adapter. Windows startup and native UI calls live in
`platform_adapters/windows/runtime.py`; `app.controller.BioGuardAPI` receives
its platform adapter and handles shared UI/authentication/enrollment behavior.
Linux/macOS adapters are explicit unavailable placeholders.

`core.network.BioGuardApiClient` centralizes backend requests; `api.client`
retains compatibility wrappers. `core.auth.AuthenticationManager` selects
providers and enforces the supplied provider policy. `core.cert` retains
certificate/signing behavior while delegating legacy persistence to storage;
`core.offline` delegates JSON file access while retaining password verification.
LAN and disable state live in `services/`.

The active providers remain webcam face verification and remote phone
approval. Native desktop fingerprint, Windows Hello and FIDO2 providers
are not implemented. See [platform migration report](platform-migration-report.md).

## Incremental target architecture

```mermaid
flowchart TD
    UI[pywebview UI] --> APP[Shared application controller]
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
| Windows session/lock/display calls | `WindowsPlatformAdapter` | Delegate to relocated Windows modules. |
| `core.cert` | Legacy compatibility signer | Do not change deployed signature protocol in Phase 2. |
| `core.offline` | Legacy offline path | Do not label it policy-authorized until signed policy exists. |

`WindowsHelloProvider` and `FIDO2Provider` are intentionally excluded from
Phase 2. A provider interface alone is not proof of a secure platform
credential; both require backend registration and assertion verification.

## Bootstrap

`app.bootstrap.create_controller(window, platform_adapter=None, api_client=None)`
assembles the controller with its selected platform adapter and configures the
disable service. `app.paths.application_root()` resolves source and frozen
bundle UI paths. Native Windows imports occur only when its runtime is loaded.

Obsolete root `windows/`, `arxive/` and moved `core` aliases have been removed. The new
source locations are documented in the approved file-structure proposal.

## Deferred architecture

- Server-issued, one-time cryptographic challenges and server-side assertion
  verification.
- Credential/device registration and revocation model.
- Signed, expiring offline policy and secure event queue.
- Native Windows Hello, FIDO2, Linux, macOS, Android, and iOS providers.
- OS-native secure storage beyond the Windows compatibility wrapper.
