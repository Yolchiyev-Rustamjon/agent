# AD BioGuard Agent Phase 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an additive, tested provider/platform/network core while keeping the Windows UI and deployed backend API compatible.

**Architecture:** Pure core contracts define behavior; `api.client` delegates to a central client; current face and QR flows are providers selected through a manager; a Windows adapter contains OS linkage.

**Tech Stack:** Python 3.11, standard-library `unittest`, `urllib.request`, existing `cryptography`; pywebview/pywin32 only in Windows modules.

**Spec:** `docs/superpowers/specs/2026-09-21-bioguard-agent-phase-2-design.md`

## Global Constraints

- This repository is the agent only; do not create Django backend code or production mocks.
- Preserve legacy UI callbacks, endpoint paths, request fields, response semantics, and `api.client` public functions.
- Do not implement Windows Hello, FIDO2, or a new request-signature protocol.
- Pure core modules cannot import Windows-specific code or disable TLS verification.
- Use `platform_adapters`, never a top-level `platform` package.
- Tests must be hermetic and need no Windows hardware or live backend.

## Review Focus

- Disallowed providers cannot be selected as a fallback; Task 2 tests it.
- Face/QR compatibility payloads and status mappings cannot drift; Task 4 tests them.
- Pure core imports work without `pywin32`; Task 3 tests it.
- Network failure surfaces as a typed error; Task 3 tests it.
- Developer controls are off in production by default; Task 1 tests it.

### Task 1: Configuration profiles and test harness

**Files:** Create `tests/__init__.py`, `tests/test_config.py`; modify `core/config.py`.

**Produces:** `Settings`, `get_settings()`, and existing constants `API_BASE`,
`DEV_MODE`, `DEMO_MODE`, `USERNAME`.

- [ ] Write test cases for production defaults and explicit development/testing environment settings.
- [ ] Run `python -m unittest tests.test_config -v`; expect failure because the new settings interface is missing.
- [ ] Implement a dataclass-backed settings loader with safe defaults and compatibility constants.
- [ ] Run `python -m unittest tests.test_config -v`; expect all tests pass.

### Task 2: Pure authentication contracts and manager

**Files:** Create `core/auth/{__init__,base,capabilities,errors,manager,models}.py` and `tests/test_auth_manager.py`.

**Produces:** `AuthProvider`, `ProviderCapabilities`, `AuthContext`,
`AuthResult`, `AuthenticationPolicy`, and `AuthenticationManager`.

- [ ] Write selection tests for priority, unavailable providers, policy-denied fallback, and minimum strength.
- [ ] Run `python -m unittest tests.test_auth_manager -v`; expect import failure because `core.auth` is absent.
- [ ] Implement focused typed models, error classes, provider ABC, and constructor-injected manager.
- [ ] Run `python -m unittest tests.test_auth_manager -v`; expect all tests pass.

### Task 3: Network, storage, and platform contracts

**Files:** Create `core/network/{__init__,client,errors,models}.py`,
`storage/{__init__,base,windows}.py`, `platform_adapters/{__init__,base}.py`,
`platform_adapters/windows/{__init__,adapter}.py`, and contract tests; modify
`api/client.py`.

**Consumes:** Task 1 settings and existing signing through an injected header provider.

**Produces:** `BioGuardApiClient`, typed network errors, helper wrappers,
`SecureStorage`, and `WindowsPlatformAdapter`.

- [ ] Write compatibility delegation, typed failure, verified-TLS, fake-storage, and Windows-free import tests.
- [ ] Run the new tests; expect failure because contracts do not exist.
- [ ] Implement minimal interfaces and centralized client without changing legacy endpoint/body behavior.
- [ ] Run the contract tests; expect all tests pass.

### Task 4: Existing authentication adapters and orchestration wiring

**Files:** Create `providers/{__init__}.py`, `providers/face/{__init__,provider}.py`,
`providers/remote_approval/{__init__,provider}.py`, `tests/test_legacy_providers.py`; modify `windows/bioguard_api.py`.

**Consumes:** Tasks 2 and 3.

**Produces:** `BioGuardFaceProvider`, `RemoteApprovalProvider`, and existing
pywebview methods routed through `AuthenticationManager`.

- [ ] Write fake-client tests for unchanged face payload/status normalization and remote QR URL/poll statuses.
- [ ] Run `python -m unittest tests.test_legacy_providers -v`; expect failure because providers are missing.
- [ ] Implement provider wrappers and dependency injection while preserving methods/callbacks.
- [ ] Run provider tests and `python -m unittest discover -v`; expect all tests pass.

### Task 5: Regression validation and run documentation

**Files:** Modify `README.md` and prior docs only if testing finds a contradiction.

- [ ] Document Windows runtime versus cross-platform unit-test commands.
- [ ] Run `python -m unittest discover -v`, `python -m compileall -q`, `git diff --check`, and a Windows-import search of pure core packages.
- [ ] Report actual evidence; do not claim untested Windows hardware behavior.
