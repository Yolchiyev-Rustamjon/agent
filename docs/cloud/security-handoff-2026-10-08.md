# Security implementation handoff — 2026-10-08

Implemented together with the sibling Django auth repository:
- Atomic browser-approved enrollment, RSA bootstrap possession proof, typed key validation.
- Fail-closed user DPAPI credential bundles, verified migration and atomic replacement; no new plaintext-key fallback.
- Full method/target/body/device/certificate/time/nonce signatures; active-device/org/user checks and atomic nonce replay claims.
- Server-verified WebAuthn registration/assertion, origin/RP/challenge/UV/counter checks. WebAuthn UV may be PIN; it does not establish a physical fingerprint.
- Separate explicit disposable-VM LocalService installer foundation: protected files, service ACL, recovery, automatic startup configured last. Existing installations are rejected; seamless upgrade remains work.
- Review fixes: browser standard Base64 assertion normalization and canonical browser encoding; validate-code bound to authenticated device; original desktop user execution for installer activation/launch through UAC.

Regression evidence before push: Django 63 tests passed; agent 99 tests ran, 96 passed and 3 native Windows/VM tests skipped on Linux. Bootstrap, WebAuthn registration and assertion each run four concurrent HTTP requests and assert one successful consumption and consistent persisted state. SQLite write contention returns 503 for safe retries. Pip dependency check, Django system check and migration drift check passed (existing ManyToMany null warning). Real HTTP integration passed enrollment, signed check-pc, session, both polling paths, missing-face failure, replay and revocation rejection.

Each Important review finding had a failing regression before its fix; installer regression checks source identity flags, not real UAC behavior. CI adds actual Windows DPAPI roundtrip/corruption test. CI outcomes and release links must be checked separately after push.

## Remaining local Windows work
Native login enforcement is **not implemented**. No Credential Provider/filter, password-then-biometric Windows login/unlock enforcement, secure session-bound service grant, alternate-provider protection, offline/RDP/recovery policy, or demonstrated Task Manager bypass resistance. The service's pending state foundation must not be called enforcement.

Disposable VM checks still required: actual UAC over-the-shoulder identity/DPAPI separation, install/start/reboot/crash recovery, ordinary-user service ACL denial, IPC process identity, removal and upgrade, native biometric/browser behavior. Start desktop Setup unelevated as the intended target user. Already elevated Setup cannot recover an original user: defer immediate enrollment and start from that user's desktop. No primary-PC login protection was activated. SIMULATE and EXIT remain demo controls. Separate pentest is deferred at the user's request.
