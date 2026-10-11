# Install and Online Uninstall Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans inline; steps use checkbox syntax.

**Goal:** Pre-copy Windows activation and device-bound, online-only authorized removal across agent and Django backend.

**Architecture:** Backend owns lifecycle and atomic code claims. Shared services orchestrate; Windows adapters protect receipts, identify the target user and clean only this installation. Setup stages a helper before installed files and uses asynchronous pre-copy completion, keeping native cancellation available.

**Tech Stack:** Python, Django/DRF, SQLite-compatible conditional writes, RSA-PSS, Windows DPAPI/pywin32, Tkinter, Inno Setup.

**Spec:** ../specs/2026-10-11-install-uninstall-design.md

## Global Constraints

- Offline removal is forbidden; no destructive step before backend approval.
- SIMULATE and EXIT remain visible and working.
- Never place activation/removal secrets in arguments, logs or plaintext files.
- Preserve target desktop identity through UAC; reject ambiguous identity.
- Existing Windows identity `license` is not a BioGuard subscription.
- Preserve device/key audit and older published packages; do not publish in this task.
- Existing user edits in AGENTS.md and untracked error.log are outside the change.

## Review Focus

- Lost begin response must recover without reusing a code against another operation.
- Revoked keys cannot authorize normal agent routes but can prove the same removal operation.
- Elevated cleanup must not touch a different user's profile.
- Closing setup during pending activation must not trigger file copying.
- Re-enrollment must not resurrect the previous certificate or erase its history.

### Task 1: Backend online removal and retained lifecycle

**Files:** ../auth/apps/device/removal.py, removal_views.py, test_removal.py, models.py, urls.py, migrations/0005_device_removal.py; ../auth/apps/common/models.py and migrations/0015_device_removal_state.py; ../auth/apps/agent/security.py; ../auth/apps/device/views.py; ../auth/apps/org/views.py.

**Interfaces:** Produces panel issuance and /api/agent/removal/{check,begin,status,complete}/. JSON uses device_uuid, operation_id, code, recovery_public_key; begin returns operation_id and state. Recovery uses an operation-specific RSA key, not a bearer token. Code expiry 10 minutes; stored keyed digest only.

- [x] Write backend tests for issuance scope, personal ownership, check without consumption, atomic begin/replay, wrong device, offline-independent local invariants, session expiry, recovery signing, duplicate completion, DELETE bypass and re-enrollment.
- [x] Run ../auth/venv/Scripts/python.exe manage.py test apps.device.test_removal --noinput in backend; expect missing endpoints/models before implementation.
- [x] Add lifecycle fields, DeviceRemoval model preserving old binding and dedicated recovery key; implement transactional code claim, removal signature verification with nonce replay protection, completion allocation release and retained audit.
- [ ] Run removal plus organization/agent/device/common suites; expect pass on isolated test DB. Check makemigrations --check --dry-run without modifying live DB.
- [ ] Commit only backend feature files.

### Task 2: Shared removal orchestration and protected recovery

**Files:** services/removal.py, app/installer_removal.py, platform_adapters/windows/lifecycle.py, tests/test_removal.py, main.py.

**Interfaces:** RemovalController.check(code), begin(code), resume(), cleanup_and_complete(); backend contract from Task 1. Protected receipt holds operation_id and recovery private key; signed status/completion uses recovery public key bound at begin.

- [x] Write tests: failed check/begin never cleans, persist receipt before begin, lost response recovers, online status required before cleanup, duplicate completion, failed cleanup keeps receipt, removal signing survives deletion of device key.
- [x] Run python -m unittest tests.test_removal -v; expect missing implementation.
- [x] Implement dependency-injected controller and Windows protected receipt with atomic DPAPI persistence. GUI shows code, summary, confirm, progress, retry/cancel and pending recovery.
- [x] Run targeted tests; expect pass.
- [x] Commit agent service and tests.

### Task 3: Pre-copy activation and installer packaging

**Files:** app/installer_activation.py, platform_adapters/windows/lifecycle.py, builders/windows/bioguard_installer.iss, builders/windows/bioguard.spec, main.py, tests/test_installer_activation.py, test_installer_cancellation.py, test_installer_identity.py.

**Interfaces:** Staged original-user helper returns explicit success/cancel/failure; success requires backend-confirmed current enrollment. Setup ready page consumes verified helper completion; never treats helper launch as success.

- [x] Add failing tests for already-activated status, helper exit result, pre-copy order, native Cancel/X availability, no post-copy activation and correct desktop identity.
- [x] Run installer tests; expect behavioral failures.
- [x] Move activation to pre-copy staged helper, retain explicit activated summary and retries; remove agent UAC manifest and duplicate startup launch; ensure helper activation never starts normal UI.
- [x] Run installer/controller suites; compile Inno Setup if compiler and staged binaries are available. Record native VM checks not exercised here.
- [x] Commit installer and helper changes.

### Task 4: Gate supported uninstall and finish UI

**Files:** builders/windows/bioguard_installer.iss, platform_adapters/windows/lifecycle.py, app/installer_removal.py, tests/test_installer_removal.py; backend frontend device management component discovered during execution.

**Interfaces:** Uninstaller cannot enter removal before online begin/recovery status. Original-user helper manages credentials; elevated setup manages system files. Protected receipt/helper survives failure and completion retry.

- [x] Write failing tests for absence of taskkill-by-name and unconditional profile deletion, gate failures retaining files, original-user cleanup and code issuance UI without DELETE bypass.
- [x] Run targeted tests; expect failures.
- [x] Wire native uninstall to the authorized helper, verified process stop, protected recovery and idempotent completion; add panel issue/copy-code action with clear expiry/device context.
- [x] Run targeted agent/backend and frontend build if applicable; expect pass.
- [x] Commit supported uninstall integration.

### Task 5: Documentation and final verification

**Files:** docs/windows-installer-cancellation.md, docs/security-progress.md, README.md, this plan and progress ledger.

**Interfaces:** Consumes all previous lifecycle contracts.

- [x] Update stale documentation; identify unsupported native enforcement and untested Windows VM scenarios accurately.
- [ ] Run complete agent suite and applicable backend suites on isolated DB; inspect diff --check, migration consistency and packaging compile output.
- [x] Perform a fresh review of authorization, recovery, cancellation, identity and re-enrollment; fix material findings with reproducing tests.
- [ ] Record outcomes/limitations and commit relevant changes; no publishing or live database migration.
