# Windows Service Protection Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task in the current session; request one independent review at the end.

**Goal:** Build a separately managed Windows service and controlled local IPC as the first deliverable toward agent-independent access control, preserving the pre-release UI.

**Architecture:** Existing Python/WebView stays a user-session UI. A new pywin32 SCM host owns per-session authorization state, while a strict protocol exposes display/status/input operations only. Native Windows login enforcement is a separate mandatory deliverable; this first build must not claim that a stopped service cannot expose an already logged-in desktop.

**Tech Stack:** Python 3.11+, existing pywin32 dependency, unittest, Windows SCM and named pipes. No kernel hooks, new signing secrets, or backend protocol mutations.

**Spec:** `docs/superpowers/specs/2026-10-08-windows-service-access-protection.md` — approved by the user.

## Global Constraints

- Keep SIMULATE and EXIT functional in pre-release, including VM testing.
- Do not install a service, change ACLs, alter logon providers or load drivers on the user's workstation.
- Preserve existing source changes via a new snapshot before editing.
- No shared admin bearer token, arbitrary execution endpoint or UI-provided authorization result.
- New product grant verification remains unavailable until a reviewed backend verifier exists.
- Ordinary-user stop restrictions are the first security target; no administrator/SYSTEM/kernel resistance claim.
- Do not commit/push or change backend repositories as part of this plan.

## Review Focus

1. Another Windows SID/session impersonating the UI must be rejected.
2. Restarted service must not retain stale authorization or pending proof.
3. Malformed, oversized and replayed IPC must not mutate authority state.
4. Service failures must not fabricate access permission or expose key material.
5. Development EXIT must remain intentional and usable; a supervisor must not immediately undo it.

## Interfaces and files

- `services/authorization.py`: `SessionAuthority(generation: str)` with
  `begin_attempt(session_id: int, user_sid: str) -> Attempt`,
  `invalidate_session(session_id: int) -> None`,
  `snapshot(session_id: int) -> SessionSnapshot`.
  Default state is MFA_PENDING; no public UI method can create AUTHORIZED.
- `services/local_protocol.py`: `decode_request(data: bytes) -> Request` and
  `dispatch_request(request: Request, peer: PeerIdentity, authority: SessionAuthority) -> dict`.
- `platform_adapters/windows/service_host.py`: `BioGuardService`, an actual
  `win32serviceutil.ServiceFramework` host; `main()` handles explicit SCM CLI commands.
- `platform_adapters/windows/service_security.py`: service/install/IPC ACL construction
  and validation; no ACL modification at import time.
- `platform_adapters/windows/local_pipe.py`: `NamedPipeServer` with
  `serve(stop_event, authority)` and OS-derived peer identity.
- `platform_adapters/windows/service_entry.py`: lazy standalone service executable entry.
- `builders/windows/bioguard-service.spec`: independent `BioGuardService.exe` build.
- `tests/test_service_authority.py`, `tests/test_local_protocol.py`,
  `tests/test_windows_service_host.py`, `tests/windows/test_service_integration.py`.
- `docs/windows-service-testing.md`: explicit VM-only installation and rollback instructions.

### Task 1: Service authority state

- [x] Snapshot source; run the full baseline suite (39 tests).
- [ ] Write tests: new attempts remain MFA_PENDING, session SID cannot change
  without invalidation, invalidation clears attempt identity, new generation
  cannot reuse attempts. Run and observe the missing implementation failures.
- [ ] Implement immutable Attempt/SessionSnapshot records with random attempt IDs,
  per-session state and a monotonic generation identifier for each service start.
- [x] Do not add a public `authorize()` or trust a `verified` field supplied by UI.
- [x] Run full suite; existing demo behavior stays unchanged.

### Task 2: Strict IPC protocol

- [ ] Write tests for different SID/session rejection; malformed JSON; extra fields;
  invalid version; oversized frame; reused request ID; unsupported commands;
  attempts to submit `unlock`, `stop` or `execute` commands. Observe failures.
- [ ] Implement protocol version 1 with a maximum 64 KiB request and only
  `status`, `begin_attempt`, `cancel_attempt`; bind each to authenticated peer SID/session.
- [ ] Validate request IDs per authenticated connection; bound history to 256 IDs.
  New connection resets transport history but never bypasses authority attempt binding.
- [ ] Return structured error codes, no exception stack traces or key material.
- [ ] Do not advertise biometric image transport or privileged stop until separately designed.
- [x] Run full suite.

### Task 3: Windows service and named pipe

- [ ] Add mock-boundary tests for SCM lifecycle: startup, stop event, shutdown,
  cleanup, pipe errors and authority reset on restart. Observe failures.
- [ ] Implement a manual-start `BioGuardAuthority` service using LocalService plus
  its service SID. Service hosts no WebView, camera, LAN listener or interactive windows.
- [ ] Authorize ordinary service QUERY_STATUS only; keep administration for SYSTEM
  and administrators. Deny ordinary users STOP/CHANGE_CONFIG/DELETE/WRITE_DAC/WRITE_OWNER.
- [ ] Use a local-only pipe with remote-client rejection. Limit initial connection
  ACL to the intended logged-on user, the service identity and SYSTEM.
- [ ] Derive peer SID from the impersonated client token; derive peer Windows session
  from its OS identity/process; revert impersonation in a finally block.
- [ ] Reject noninteractive/session-0 clients and unexpected SID/session bindings.
- [ ] Configure failure restart with bounded delays; do not treat restart as MFA enforcement.
- [ ] `install` requires an explicit `--vm-test` acknowledgment and elevation.
  Never change workstation permissions through normal app startup.
- [ ] Run unit suite and native import checks. Document native tests not run if no VM.

### Task 4: Separate build and VM validation

- [ ] Add build-path tests for `BioGuardService.exe`; observe failures, then implement
  `builders/windows/bioguard-service.spec` using project-root asset paths.
- [x] Keep the current installer and normal GUI startup unchanged. Do not silently
  enable an incomplete service authority path in the UI.
- [ ] Create VM test instructions: snapshot, install manually, inspect service identity,
  verify ordinary-user stop/config/delete denial, kill UI, crash service, reboot,
  remove service, restore VM snapshot. Include intentional development EXIT behavior.
- [ ] Native integration tests require an explicit VM test flag and verify OS outcomes;
  tests skip with a clear reason outside that environment.
- [ ] Run full suite and source syntax checks; obtain independent code review.
- [x] Report code/build checks separately from native VM results. No product-security claim.

## Execution ledger — 2026-10-08

Source preserved in `.migration-backups/20261008-172928-service-source.zip`
with SHA-256 manifest (110 source files). No live service, ACL, registry, logon
or driver changes; no commits or pushes.

- Task 1 source/tests complete: missing module RED, 6 authority tests GREEN;
  complete suite progressed from 39 baseline to 45.
- Task 2 source/tests complete: missing module RED, 8 protocol tests GREEN;
  complete suite 53. Atomic cancel prevents stale-attempt cancellation races.
- Task 3 source/tests complete: SCM lifecycle and token-boundary tests observed
  missing modules RED, implementation GREEN. LocalService/manual-start configuration,
  per-session remote-rejecting pipes, protected ACL/ownership, cancellable I/O,
  bounded connection history and VM/elevation guards implemented. Native runtime
  behavior remains unverified; there is no disposable VM in this session.
- Task 4 source/build-definition/docs complete: missing service spec RED, path
  test GREEN. VM-only acceptance tests written and explicitly skipped here.
  Actual EXE build, native import/run, ACL enforcement and recovery are not verified.
- Final independent review: two Important findings fixed. Administrative ownership
  and recovery-on-non-crash-failure regression tests both observed RED then GREEN.
  Reviewer minor about boundary coverage addressed with cancellation/drain,
  oversized-read and administration tests. No deferred minors.
- Final verification: 74 tests collected, 72 passed, 2 native VM tests skipped;
  all 9 foundation Python source files parsed successfully. Normal GUI startup
  and installer remain unchanged; SIMULATE/EXIT retained.

Ruling: service generation is cryptographically unique rather than a persisted
monotonic counter — uniqueness prevents stale request reuse without new writable
state — cost if wrong: no chronological ordering across service restarts.

Ruling: dispatch requires an explicit per-connection RequestHistory argument —
implicit recreation would defeat replay rejection — cost if wrong: future clients
must supply this additional internal argument.

Ruling: responses use a four-byte network-order JSON length prefix while requests
remain pipe messages — byte-mode clients need no generic-write mode-change right —
cost if wrong: future clients must implement this documented framing.

Final: Ruling: retain LocalService and document unverified WTS Query Information
permissions instead of silently elevating to LocalSystem — native evidence is
required for least-privileged session discovery — cost if wrong: the VM service
may fail to discover sessions and needs a permission-design follow-up.

Unchecked implementation bullets above are superseded by this evidence ledger
where source/tests are complete; native verification stays outstanding. This
foundation is not a production release or independent Windows access enforcement.

## Required next deliverable: independent OS access enforcement

The approved design's acceptance tests 3/4/7/8 cannot be fulfilled by the service
foundation. They require a separate native logon feasibility probe and reviewed
implementation plan. That probe must evaluate LSA/authentication integration,
credential-provider alternatives, PIN/password bypass, RDP/reconnect/user switching,
authority-service loss and out-of-band recovery in a disposable Windows VM.

Do not remove Windows recovery providers, install a custom authentication package
or load a kernel driver as a shortcut. A product enforcement plan must specify a
supported deny/release mechanism and prove the service-loss behavior before deployment.
Backend grants, TPM access, signed offline policy and administrator maintenance
authorization remain later reviewed contracts; this foundation denies such grants.

## Environment evidence and delivery limits

`dotnet.exe` and `sc.exe` were found. `cl.exe`, `cmake.exe`, WDK/Windows Kits,
Get-VM and VBoxManage were not found through the current read-only inspection.
This does not prove no VM exists elsewhere. The existing virtualenv Python is
not executable under the current sandbox; pure tests can use the embedded
PostgreSQL Python with `sys.path.insert(0, '.')`.

Execution in this session can produce source and unit checks. Native service
acceptance requires an available Windows VM and suitable Python/pywin32 runtime.

## Plan self-review

- Spec coverage: service identity/ACL/IPC/state/recovery-test foundation covered
  by tasks 1–4; full logon enforcement and cryptographic backend contracts explicitly
  separated rather than claimed by this deliverable.
- Review focus: SID/session/IPC/restart tests assigned to tasks 1–3; development
  EXIT and native recovery assigned to task 4.
- Safety: no installation or privilege/registry/logon mutations before VM-only testing.
- Handoff: user reviews this concrete plan before implementation; inline execution
  is retained from the earlier migration workflow.
