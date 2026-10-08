# Platform File Migration Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Implement the approved OS-separated file structure while preserving existing Windows behavior and user data.
**Architecture:** Move concrete Windows code behind adapters, keep shared application logic in app/core/services, and retain old import paths as compatibility aliases. Unsupported platforms fail explicitly without importing Windows.
**Tech Stack:** Python, unittest, pywebview, existing Windows APIs.
**Spec:** `docs/agent-file-structure-proposal.md` (approved by user).

## Global Constraints
- Preserve current dirty working tree via a source snapshot before migration.
- Do not alter credentials, device IDs, backend contracts or enrollment states.
- Linux/macOS implementations remain explicitly unavailable.
- No source files are deleted without their replacement and compatibility mapping.

## Review Focus
- Legacy imports and mutable module globals must retain their identity.
- Source and frozen executable UI asset paths must resolve correctly.
- Importing main/core on other OSes must not load Windows dependencies.
- Existing data paths and formats must stay unchanged.
- Unsupported OSes must fail with an explicit error.

### Task 1: Baseline and source snapshot
- [x] Run full suite; save source zip and SHA256 manifest under `.migration-backups/`.
- [x] Add failing migration tests for compatibility, platform selection and safe entrypoint import.

### Task 2: Concrete Windows modules and shared services
- [x] Move Windows UI/hardware modules to `platform_adapters/windows/`.
- [x] Move LAN services to `services/`; route OS actions through adapter.
- [x] Keep old paths as module aliases, preserving state shared by consumers.
- [x] Run full suite.

### Task 3: App and runtime separation
- [x] Move shared UI controller to `app/controller.py`, inject OS adapter.
- [x] Extract Windows startup into runtime; main calls bootstrap only when executed.
- [x] Extract Windows identity and legacy certificate/offline persistence.
- [x] Add platform factory and explicit unavailable Linux/macOS adapters/storage.
- [x] Run full suite and safe import checks.

### Task 4: Packaging and final validation
- [x] Move build configs, adjust source paths; document new commands.
- [x] Verify all Python source compiles, JS syntax, packaging asset resolution and full suite.
- [x] Review final diff and record limitations. GUI smoke test only with controlled/no-lock execution.

## Execution ledger
- User authorized migration inline; preserve current workspace edits rather than switch to a clean worktree that would omit them.
- No automatic commits, pushes, native OS-login changes or live lockscreen launch.

- Review: legacy `core.cert` mutable paths no longer reached storage; reproduced
  with a failing test and repaired by a compatibility module forwarding attributes.
- Validation: 38 tests pass, controlled Windows startup and both build entrypoint
  path tests pass. Native UI/installer execution was not performed.
- Ruling: retain old import/build entrypoints for safe transition; current data
  formats remain legacy and encryption migration is outside structural scope.
