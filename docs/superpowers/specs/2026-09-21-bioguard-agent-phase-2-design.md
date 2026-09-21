# AD BioGuard Agent Phase 2 Design

## Intent

Incrementally introduce a cross-platform provider-based agent core while
preserving the current Windows pywebview UI and deployed BioGuard Backend API
contracts. The project remains agent-only; backend changes are specified but
never implemented here.

## Scope

Phase 2 adds typed provider, platform, secure-storage, and backend-client
contracts; wraps the current authentication flows; makes Windows orchestration
use `AuthenticationManager`; adds configuration profiles; and supplies
hermetic unit tests. Windows Hello, FIDO2, new backend endpoints, request
signature replacement, policy enforcement, secure offline operation, and LAN
command hardening remain excluded.

## Decisions

- Keep `api.client` as a public compatibility facade over a default
  `BioGuardApiClient`.
- Use dataclasses and abstract base classes; add no framework dependency.
- Use `platform_adapters`, avoiding a `platform` import collision.
- Model QR approval separately from cryptographic authenticators: it is remote,
  not hardware-backed, not phishing-resistant, and not offline-capable.
- Preserve legacy request paths, payloads, and status semantics exactly.
- Inject providers and platform dependencies through constructors for hermetic
  tests without Windows, pywin32, camera hardware, or a live backend.
- Keep operating-system imports below `platform_adapters.windows`; pure core
  packages cannot import existing `windows` modules.

## Interfaces

`AuthProvider` has `provider_id`, `capabilities`, `is_available()`,
`register(context)`, `authenticate(context)`, and `get_credential_info()`.
`AuthResult` contains provider ID, success state, backend-compatible status,
optional credential/assertion IDs, and non-secret metadata.

`AuthenticationManager` receives providers through its constructor. It selects
only available providers permitted by policy, validates capability strength, and
returns normalized results or typed errors.

`PlatformAdapter` supplies platform name, lock session, metadata, service
start, and secure storage. `WindowsPlatformAdapter` delegates to existing
Windows functions without relocating their implementations.

`SecureStorage` is an interface. `WindowsSecureStorage` is a DPAPI-backed
compatibility implementation and makes no TPM/non-exportability claim.

`BioGuardApiClient` centralizes JSON HTTP, verified TLS, timeout handling,
legacy signed headers, typed failures, and compatibility methods.

## Acceptance criteria

- Existing API helper imports and return behavior remain valid.
- Existing face and remote approval payloads/statuses remain unchanged.
- Windows UI orchestration reaches these flows via `AuthenticationManager`.
- Pure core contracts import without `pywin32` on non-Windows Python.
- Production configuration disables developer tools unless explicitly enabled.
- Unit tests cover selection, policy-strength rejection, unavailable providers,
  provider result normalization, client compatibility, and Windows-free core
  imports.
