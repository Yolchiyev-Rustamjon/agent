# Windows security implementation plan

> Use superpowers:executing-plans to implement task by task. User authorized autonomous decisions, implementation and main pushes on 2026-10-08.

Goal: implement enrollment, protected storage and authenticated requests on both sides, then integrate native Windows enforcement only in an explicit VM test configuration.

Architecture: user-bound DPAPI signing remains in the installer/interactive user's identity. LocalService does not read user blobs. Session authority must trust backend-issued grants bound to device, Windows SID/session, attempt and generation; UI status alone is never authorization. Native password serialization must remain unavailable until MFA, with filtering and explicit rollback in a disposable VM.

Spec: docs/cloud/windows-security-task.md and the user's uploaded request.

Global constraints: preserve SIMULATE/EXIT in demo, existing layout and OS-specific versions; no plaintext keys/tokens, no TLS bypass, no primary-PC enforcement, no force push or branch-protection bypass. Preserve user data and old packages. Native checks require real Windows evidence.

Review focus: failed persistence after token consumption; duplicate enrollment across workers; URL normalization drift; same-user IPC spoofing; alternate Windows sign-in bypass.

## Task 0 — enrollment
- [ ] Add invalid/expired/used/wrong-org token, malformed/weak key, revoked device/inactive org and successful browser-enrollment regression tests in auth/apps/org/tests.py; run red.
- [ ] Adapt ActivateAgent in auth/apps/org/views.py with typed input checks, RSA >=2048 validation, atomic conditional token claim and coherent device update; run full backend suite; commit.
## Task 1 — protected storage
- [ ] Add agent/tests/test_protected_storage.py for unavailable DPAPI, round-trip failure, replacement failure and legacy migration; run red.
- [ ] Replace plaintext fallback with verified single protected credential bundle, atomic replace, explicit legacy migration and fail-closed loads; run agent suite; commit.
## Task 2 — signature protocol
- [ ] Add real RSA protocol/tampering/replay/concurrency/binding/bootstrap tests on backend and real client signing tests on agent; run red.
- [ ] Implement v1 RSA-PSS envelope over method, raw path/query, exact body SHA256, device/cert, timestamp and nonce. Unique database nonce claims with expiry cover all workers. Inventory and protect desktop routes, bind sessions to device, separate authorized phone routes and bootstrap proof-of-possession. No unsigned fallback.
- [ ] Run both regression suites and real local HTTP smoke, commit each repository.
## Tasks 3–5 — Windows
- [ ] Review service identity/ACL/session discovery, build/installer upgrade/cancel/removal and IPC authorization tests.
- [ ] Integrate explicit VM-only service packaging and auto-start/recovery, preserve demo installer behavior. Add reproducible disposable VM checks.
- [ ] Implement native login component only against supported Windows credential-provider architecture and authenticated grant boundary; never claim overlay or mock grants enforce login. Native compilation/VM/biometric validation remain prerequisites to activation.
## Final
- [ ] Review diffs and run full regression/integration; fetch remote main and preserve incoming work; push ordinary main updates only; confirm remote SHAs and CI; verify actual release artifacts/checksums without fabricating downloads.
