# Security implementation handoff — 2026-10-08

Implemented together with the sibling Django auth repository:
- Atomic browser-approved enrollment, RSA bootstrap possession proof, typed key validation.
- Fail-closed user DPAPI credential bundles, verified migration and atomic replacement; no new plaintext-key fallback.
- Full method/target/body/device/certificate/time/nonce signatures; active-device/org/user checks and atomic nonce replay claims.
- Server-verified WebAuthn registration/assertion, origin/RP/challenge/UV/counter checks. WebAuthn UV may be PIN; it does not establish a physical fingerprint.
- Separate explicit disposable-VM LocalService installer foundation: protected files, service ACL, recovery, automatic startup configured last. Existing installations are rejected; seamless upgrade remains work.
- Review fixes: browser standard Base64 assertion normalization and canonical browser encoding; validate-code bound to authenticated device; original desktop user execution for installer activation/launch through UAC.

Regression evidence before push: Django 63 tests passed; agent 100 tests ran, 97 passed and 3 native Windows/VM tests skipped on Linux. Bootstrap, WebAuthn registration and assertion each run four concurrent HTTP requests and assert one successful consumption and consistent persisted state. SQLite write contention returns 503 for safe retries. Pip dependency check, Django system check and migration drift check passed (existing ManyToMany null warning). Real HTTP integration passed enrollment, signed check-pc, session, both polling paths, missing-face failure, replay and revocation rejection.

Each Important review finding had a failing regression before its fix; installer regression checks source identity flags, not real UAC behavior. CI adds actual Windows DPAPI roundtrip/corruption test. Windows CI passed the actual DPAPI test and both executable/installer builds. UAC identity and service VM acceptance remain unverified.

## Remaining local Windows work
Native login enforcement is **not implemented**. No Credential Provider/filter, password-then-biometric Windows login/unlock enforcement, secure session-bound service grant, alternate-provider protection, offline/RDP/recovery policy, or demonstrated Task Manager bypass resistance. The service's pending state foundation must not be called enforcement.

Disposable VM checks still required: actual UAC over-the-shoulder identity/DPAPI separation, install/start/reboot/crash recovery, ordinary-user service ACL denial, IPC process identity, removal and upgrade, native biometric/browser behavior. Start desktop Setup unelevated as the intended target user. Already elevated Setup cannot recover an original user: defer immediate enrollment and start from that user's desktop. No primary-PC login protection was activated. SIMULATE and EXIT remain demo controls. Separate pentest is deferred at the user's request.

## Final main / CI / packages

Auth implementation commits: `664a4ce`, `d25ddf9`, `b2ff30a`, `799471e`.
Agent implementation commits: `ff2ce0f`, `3ca3b1a`, `7c8b787`, `2544c73`, `b1167aa`.
All were pushed normally to main; no force push or branch-protection bypass.
First Windows CI failed at native DPAPI signed-byte marshalling. A failing high-bit-byte regression reproduced it; `b1167aa` fixes it with unsigned bytes.

- [Auth CI 37800729690](https://github.com/yrustamjon/auth/actions/runs/37800729690): **success**, exact source `799471ed6cf9b894382b0373da614869394bd90e`.
- [Windows CI 37800972179](https://github.com/Yolchiyev-Rustamjon/agent/actions/runs/37800972179): **success**, exact source `b1167aa1d65da860ba48829892c785998b01b30f`; Windows regression, service/desktop EXEs, both Inno installers and publication completed.
- Archive/catalog bot commit `a1d11c7` was fetched and fast-forwarded locally.
- [Windows 1.0.3 pre-release](https://github.com/Yolchiyev-Rustamjon/agent/releases/tag/windows-v1.0.3-20261008-203103-263761).
- Tracked archive: `releases/windows/1.0.3/2026-10-08_20-31-03-263761_UZT/` (EXE, manifest, SHA256SUMS and README). EXE matches the release asset exactly. Text metadata differs only by Git LF versus Windows CRLF; reconstructing CRLF matches the release sizes/digests exactly.
- Installer: `BioGuard_Setup_v1.0.3.exe`, 60,825,007 bytes; SHA-256 `75d22d7e0d18782a8af16791ffba30e5c0dfd47a4c8cc8e4536881d177fcf4c9`.
- Separate service installer is a temporary CI artifact, `BioGuard-Authority-VM-test-37800972179` (artifact 11560482539); it is not a published enforcement package or permanent release archive. Obtain it from the successful Windows run for disposable-VM testing.

Cloud onboarding install/start instructions were saved as a configuration draft. Review/save and Publish in environment settings are required to activate it; fresh-task restoration is untested.
