# BioGuard Windows security implementation — Codex Cloud task

Implement all five remaining Windows security items, sequentially. This is an
implementation request, not a request for advice or a plan alone. Complete each
stage with meaningful tests and reviewable commits before proceeding. Report
actual evidence and unresolved limitations. Do not claim Windows integration is
verified merely because Python tests or Linux cloud checks pass.

## Repositories and current state

- Agent: https://github.com/Yolchiyev-Rustamjon/agent.git, branch main.
- Backend: https://github.com/yrustamjon/auth.git. Both repositories are required
  for request-signature implementation; confirm access and identify their checked
  out revisions before changing the protocol. Do not proceed with an agent-only
  protocol change if the backend is unavailable.
- On the user's PC these are sibling directories `agent/` and `auth/`.
- Windows 1.0.2 currently installs and launches BioGuard.exe as an application.
  No BioGuard Windows service was found during the last local inspection.
- Setup runs `BioGuard.exe --installer-activation` before optional normal launch.
  Org token input stays in that process. Device identity is obtained automatically.
  Successful activation saves the key/certificate; later starts reuse them.
- A local backend correction allows a browser-approved, registered PC to complete
  activation using a valid unused organization token and RSA public key >=2048
  bits. It binds the Windows ProductId, sets agent_enrolled/enrolled_at, stores the
  key/cert, and consumes the token atomically. Invalid/expired/wrong-org tokens,
  revoked devices and inactive organizations fail. This correction has not been
  committed to the backend repository. See the adjacent backend patch and test
  snapshot; compare the actual backend before applying anything.
- Observed validation: agent 82 passed/2 skipped; backend regression suite 54
  passed, plus a focused activation-to-session-start check passed. These do not
  establish production security or native Windows login enforcement.

## Implement in dependency order

1. **Eliminate plaintext private-key fallback.** Inspect core/cert.py and
   storage/legacy_windows_cert.py. Fail safely when protected storage is
   unavailable; never create or silently retain a plaintext private.pem.
   Implement safe migration of existing keys with verification before removing
   the original. Make certificate/key persistence coherent on failure. Account
   explicitly for installer, desktop-user and service identities: a user-bound
   DPAPI blob must not be assumed readable by SYSTEM. Decide and document which
   component owns signing, its least privileges and IPC authorization. Do not
   describe DPAPI as TPM-backed or non-exportable without implementing that.

2. **Verify device requests on the backend.** Inventory all agent API routes.
   Implement a documented versioned signature envelope covering method, canonical
   path/query, exact body digest, certificate/device identity, timestamp and nonce.
   Enforce certificate-to-device binding, revocation and active organization/user
   checks. Replay protection must be atomic across workers, with bounded retention
   and tested concurrent duplicate rejection. Activation has no existing device
   certificate: implement explicit bootstrap authorization and key proof of
   possession; do not require an already enrolled key to bootstrap enrollment.
   Update both sides together and reject unsigned/tampered requests after the
   explicit compatibility transition. Do not leave a usable unsigned legacy path
   that bypasses enforcement. Retain org-token-at-install behavior.

3. **Install and enable the Windows service.** Review existing
   services/authorization.py, services/local_protocol.py and
   platform_adapters/windows/{service_host,service_security,service_entry,local_pipe}.py
   rather than assuming they are production ready. Integrate the separate service
   build and installer. Configure least-privilege identity, automatic startup,
   controlled upgrades/removal, service/file/key ACLs and crash recovery. Secure
   local IPC against unauthenticated clients, PID/session impersonation and
   unauthorized privileged operations. Keep biometric UI in the interactive
   user's session; do not run desktop UI in Session 0. Preserve installation
   Cancel/X, failure recovery and protected secrets. Do not put tokens in command
   arguments, logs, plaintext temporary files or release artifacts.

4. **Prevent ordinary users from disabling enforcement through Task Manager.**
   Separate expendable UI from service-owned enforcement. Killing the UI must not
   grant access or stop the service. Ordinary users must not be able to stop,
   reconfigure or uninstall the service. Test service crash recovery and IPC/UI
   reconnect. Use supported Windows security mechanisms; do not implement stealth,
   hidden persistence, privilege escalation, process-killer loops or claims of
   invulnerability to local administrators/kernel compromise. Explain residual
   administrator powers precisely.

5. **Enforce MFA at Windows login/unlock.** Implement a supported native Windows
   integration that requires normal Windows credentials followed by face OR
   fingerprint verification. An overlay alone does not satisfy this requirement.
   Review Credential Provider architecture, provider filtering/alternate sign-in
   routes and service authorization together; adding a provider alone does not
   prevent bypass through other enabled providers. Define the actual supported
   Windows versions, account types, unlock/RDP/offline behavior and biometrics
   trust boundary. Include timeouts, authenticated recovery and rollback. No new
   kernel driver merely to claim stronger protection. Never activate an untested
   provider/filter on the user's primary PC.

## Requirements that must remain

- Preserve approved layout: app/, core/, providers/, services/, storage/,
  platform_adapters/<os>/, builders/<os>/, releases/<os>/.
- Do not restore root windows/, arxive/ or obsolete core OS aliases. Linux/macOS
  remain independent; do not imply their agents are implemented.
- User explicitly requires working SIMULATE and EXIT in every pre-release OS
  agent. Preserve them in the demo build. Use a separate explicitly identified
  enforcement test configuration; do not advertise the demo build as mandatory
  access control and do not silently enable production enforcement.
- Keep independent OS versions. Keep generated Windows EXE, manifest, separate
  SHA256SUMS.txt and README in tracked releases/windows/<version>/<timestamp>/,
  plus GitHub Releases and the visible download catalog. Preserve older versions.
- Use configurable API base URL; validate loopback, the configured ngrok domain
  and production-domain operation without weakening TLS verification.
- Preserve users' existing changes and data. Never upload local db.sqlite3,
  credentials, private keys or real organization tokens to task context.

## Completion evidence

- Meaningful automated tests for protected-storage failure/migration, activation
  authorization, signature/body/path tampering, nonce races/replay, expired
  signatures, revoked certificates, IPC authorization and upgrade rollback.
- Native Windows CI builds for agent, service, installer and login component.
- Disposable Windows VM results: installation/cancellation, org activation,
  password then each supported biometric, login/unlock, alternate sign-in bypass
  attempts, UI End task, ordinary-user service stop/uninstall rejection, crashes,
  reboot, offline/network failure, update, recovery and uninstall.
- Report every native check not actually run as unverified. If Cloud lacks a
  Windows VM, complete the reviewable implementation and reproducible VM test
  harness, but leave native enforcement verification outstanding; do not claim
  all five security requirements are finished.
- Provide changed files, per-stage validation, risks, deployment/rollback steps
  and separate reviewable PRs for each affected repository. Do not auto-merge or
  deploy native login enforcement to the user's machine.
