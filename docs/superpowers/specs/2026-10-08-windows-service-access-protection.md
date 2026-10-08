# Windows service and access protection — first-stage design

Status: approved by the user. No service, driver or logon component has been installed.

## User requirement

The user first completes normal Windows password authentication, then must
complete face OR fingerprint verification. Killing the agent UI or stopping
the service must not turn incomplete MFA into authorized desktop access.
Ordinary users must not stop, reconfigure, delete or replace the service.
SIMULATE and EXIT remain functional throughout pre-release testing, per AGENTS.md.

## Current implementation findings

- `platform_adapters/windows/adapter.py:start_service()` starts a thread,
  not a Windows Service Control Manager service.
- `runtime.py` launches a user-session pywebview app and installs UI callbacks.
- `session_monitor.py` reacts to Windows lock/unlock events after they occur.
- The installer uses HKLM/HKCU Run entries, not a service registration.
- Killing the current Python process removes its enforcement and event monitor.
- Local UI callbacks can invoke `hide_lock`; the UI currently shares authority
  with authentication orchestration. This cannot be the product trust boundary.

## Proposed components

| Component | Responsibility | Authority |
| --- | --- | --- |
| Windows UI | Camera interaction, QR and enrollment screens | Display and submit inputs only; cannot issue product access grants |
| BioGuard Windows service | Session state, verify proofs, policy, authenticated IPC, health and audit | No arbitrary shell commands or unauthenticated unlock/stop endpoint |
| Native Windows logon integration | Enforce the second-factor requirement on supported logon/unlock paths | Must not release a session on service loss or unverified responses |
| Backend | Device-specific challenge/proof verification and authorization | Enforces device/user/org separation; no shared master token in agents |

The native logon integration is a REQUIRED separate feasibility/implementation
deliverable. A Credential Provider alone is not a Windows security enforcement
mechanism. Service supervision and a post-login overlay do not satisfy the
independent access-control requirement. Supported LSA/authentication integration
and all alternative logon paths must be evaluated before choosing its implementation.
No hooking/patching of undocumented kernel or LSASS structures is proposed.
The user's requested kernel component remains a separate design item until a
specific kernel-enforced operation and supported API have been identified.

## Service security

- Run the service in a separate service security identity with only the necessary
  privileges; select the exact identity during implementation design.
- Do not run WebView/camera UI inside Session 0 or as an elevated interactive UI.
- Service object permissions deny ordinary users STOP, CHANGE_CONFIG, DELETE,
  WRITE_DAC, WRITE_OWNER and arbitrary user-defined control.
- Installation directory and service policy must not be writable by ordinary users.
- Separate process permissions and service-object permissions; neither implies the other.
- Local IPC is session/user-bound and access controlled; reject remote pipe clients,
  mismatched Windows SID/session, malformed requests and stale connections.
- Heartbeats can signal service/UI availability but cannot grant access.
- Recovery restarts the service after an unexpected failure, with bounded backoff.
  Recovery is resilience, not proof that desktop access stayed denied.
- Local administrator, SYSTEM and kernel attackers are separate stronger threat
  classes; ordinary ACLs do not prove resistance to them.
- Do not claim PPL/ELAM protection for an ordinary MFA service. Eligibility and
  signing requirements would need separate investigation.

## Authorization state and failure behavior

Use a per-session state machine: `MFA_PENDING`, `AUTHORIZED`,
`MAINTENANCE`, `RECOVERY_REQUIRED`.

- A new logon/unlock starts MFA_PENDING. A PIN/password alone cannot transition
  to AUTHORIZED. User switching and reconnect paths require explicit coverage.
- Authentication completion must bind device, Windows user SID, session,
  attempt ID, expiry and one-time proof. UI strings such as `verified` are not evidence.
- Any service-generation change invalidates outstanding attempts and grants.
- UI death during MFA_PENDING leaves access denied; a supervisor may restart UI.
- Service death, corrupted state, replayed messages or malformed proofs do not
  create authorization. Native enforcement must retain denial independently.
- Proposed conservative product behavior: loss of the authority service also
  invalidates an active authorization and requires reauthentication.
- An intentional `stop service` operation is distinct from `allow desktop use`.
  One does not implicitly authorize the other.
- The signed server grant protocol is not deployed yet. Do not emulate valid
  server grants or silently trust legacy HTTP status messages in product mode.
- Offline product behavior requires a signed, expiring policy; otherwise deny
  authentication and offer controlled administrator recovery.

## Pre-release exception and recovery

Current development behavior stays enabled; no live-machine enforcement changes.
SIMULATE intentionally bypasses MFA for testing, and EXIT intentionally ends the
test UI/runtime. These exceptions cannot be represented as production guarantees.

Native logon/enforcement experiments run only inside a disposable Windows VM,
with a snapshot and tested out-of-band recovery. An experimental fail-closed
mode must not remove the user's pre-release exit controls on their workstation.
Production recovery uses separately authenticated, audited, device-bound
maintenance authorization; exact online/offline recovery credentials require
an explicit design before enrollment/installation.

## Acceptance tests

1. From an ordinary-user session, SCM STOP/config/delete attempts fail.
2. The user cannot replace service binaries, policy or private key material.
3. UI process termination before MFA completion does not allow desktop access.
4. Authority-service failure before or during authorized access follows the
   denial/reauthentication policy; this is tested in a VM, not inferred from mocks.
5. A fake UI, different SID/session or remote IPC client cannot submit unlock.
6. Stale grants, previous service-generation grants and replayed messages fail.
7. Password, PIN, face, fingerprint, user switching, RDP/reconnect and recovery
   paths are inventoried; unsupported paths cannot silently bypass MFA.
8. Reboot, network outage, service crash and failed upgrade have tested recovery.
9. Pre-release SIMULATE and EXIT remain visible and functional.
10. Denial events are logged without passwords, private keys or biometric images.

## Implementation sequence after design approval

1. Write the reviewed implementation plan and service/IPC test cases.
2. Build the separate SCM service and protected local IPC; verify ordinary-user
   restrictions in a VM. Do not label this step complete OS MFA enforcement.
3. Validate and choose supported native logon enforcement against the bypass
   matrix. If the design cannot enforce all claimed paths, narrow the supported
   product scope explicitly before implementation.
4. Integrate service authority with native enforcement, backend proof verification
   and controlled recovery. Perform real VM failure/bypass tests.
5. Only then add opt-in installer integration. Workstation deployment and product
   removal of demo controls require explicit authorization.

## Primary sources

- Service rights: https://learn.microsoft.com/en-us/windows/win32/services/service-security-and-access-rights
- Service/UI separation: https://learn.microsoft.com/en-us/windows/win32/services/interactive-services
- Credential Provider enforcement boundary: https://learn.microsoft.com/en-us/windows/win32/secauthn/credential-providers-in-windows
- Protected antimalware services: https://learn.microsoft.com/en-us/windows/win32/services/protecting-anti-malware-services-
