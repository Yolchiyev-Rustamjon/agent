# Agent file structure — proposal for approval

Status: approved by the user and migrated on 2026-10-08. Old import paths remain
as compatibility aliases. See `platform-migration-report.md` for validation.

## Purpose

The user first completes the operating system's normal login/password step,
then confirms with face OR fingerprint before using the workstation.
Shared enrollment, backend communication, policy and authentication logic
must be separate from Windows, Linux and macOS integration.

## Proposed target

```text
agent/
├── main.py                         # Detect OS and start its runtime
├── app/                            # Shared application orchestration
│   ├── __init__.py
│   ├── controller.py               # UI ↔ authentication/enrollment bridge
│   └── bootstrap.py                # Assemble client, providers and OS adapter
├── core/                           # OS-independent business logic
│   ├── config.py                   # Deployment settings only
│   ├── activation.py
│   ├── cert.py                     # Certificate/signing logic; storage delegated
│   ├── offline.py                  # Offline verification; storage delegated
│   ├── device_poll.py
│   ├── auth/                       # Providers, policy, results and manager
│   └── network/                    # Backend client and errors
├── providers/
│   ├── face/
│   └── remote_approval/
├── platform_adapters/
│   ├── base.py                     # Common OS integration contract
│   ├── factory.py                  # Select adapter; reject unsupported OS
│   ├── windows/
│   │   ├── adapter.py
│   │   ├── runtime.py              # Existing Windows startup/cleanup
│   │   ├── identity.py             # MachineGUID, ProductId, Windows username
│   │   ├── session_monitor.py
│   │   ├── overlay.py
│   │   ├── autolock.py
│   │   ├── keyboard.py
│   │   ├── taskbar.py
│   │   ├── monitors.py
│   │   ├── dpi.py
│   │   ├── display_mode.py
│   │   └── camera.py               # Chromium-specific camera permissions
│   ├── linux/                      # Future implementation, explicitly unavailable
│   │   ├── adapter.py
│   │   ├── runtime.py
│   │   └── identity.py
│   └── macos/                      # Future implementation, explicitly unavailable
│       ├── adapter.py
│       ├── runtime.py
│       └── identity.py
├── storage/
│   ├── base.py                     # SecureStorage contract
│   ├── windows.py                  # Existing DPAPI implementation
│   ├── linux.py                    # Future secure-storage implementation
│   └── macos.py                    # Future Keychain implementation
├── services/
│   ├── lan_server.py               # Shared LAN protocol
│   └── disable_manager.py          # Shared state; OS actions through adapter
├── api/
│   └── client.py                   # Existing compatibility wrappers
├── ui/                             # Shared HTML/CSS/JS and assets
├── packaging/
│   ├── windows/                    # PyInstaller spec and installer
│   ├── linux/                      # Future packaging
│   └── macos/                      # Future packaging
├── tests/
├── docs/
├── requirements.txt
└── README.md
```

## Existing files and their destinations

| Existing | Target | Treatment |
| --- | --- | --- |
| `core/auth/`, `core/network/`, `providers/`, `ui/` | Same locations | Keep |
| `platform_adapters/base.py`, `platform_adapters/windows/adapter.py` | Same locations | Keep; update imports |
| `storage/base.py`, `storage/windows.py` | Same locations | Keep |
| `windows/session_monitor.py`, `windows/overlay.py` | `platform_adapters/windows/` | Move and update imports |
| `core/autolock.py`, `keyboard.py`, `taskbar.py`, `monitors.py`, `dpi.py`, `display_mode.py` | `platform_adapters/windows/` | Move and update imports |
| `api/camera.py` | `platform_adapters/windows/camera.py` | Separate Windows browser setup from reusable camera work if needed |
| `windows/bioguard_api.py` | `app/controller.py` | Extract OS actions into adapter before final move |
| `main.py` | `main.py` + `platform_adapters/windows/runtime.py` + `app/bootstrap.py` | Extract Windows startup, preserve launch command |
| `core/config.py` | Config stays; identity work goes to OS adapter | Separate settings from device identity |
| `core/cert.py`, `core/offline.py` | Same locations | Delegate OS storage; preserve existing data formats |
| `core/lan_server.py`, `core/disable_manager.py` | `services/` | Extract Windows actions first |
| `bioguard.spec`, `bioguard_installer.iss` | `packaging/windows/` | Update paths and documented build commands |

## Dependency rules

- Shared `core` and providers do not import Windows/Linux/macOS implementations.
- The application receives the selected adapter and storage implementation.
- Only the factory/bootstrap selects a concrete OS implementation.
- OS modules are imported lazily; importing common modules must work on all OSes.
- Linux/macOS support remains explicitly unavailable until implemented and tested.
- Current remote phone fingerprint approval remains named `remote_approval`;
  restructuring does not make it a native fingerprint provider.

## Safe migration after approval

1. Record current modified files and run the existing full test suite.
2. Preserve the current source state in a workspace snapshot before moves;
   exclude virtual environments, runtime secrets and generated data.
3. Move one group at a time, updating imports and checking its callers.
4. Use temporary compatibility modules for old import paths where needed.
5. Separate mixed OS/shared files incrementally; preserve behavior and API contracts.
6. Run the full suite and OS-independent import checks after each group.
7. Verify UI assets, startup paths and Windows packaging configuration.
8. Run a Windows startup/session/enrollment smoke test before declaring migration complete.
9. Remove compatibility modules only after all consumers are migrated and verified.

Do not alter stored device IDs, certificates, private keys, offline credentials,
backend endpoint shapes or database enrollment states during structural migration.
Do not bundle native OS login integration or new Linux/macOS functionality into
the file migration. Those are separate implementation stages.

## Approval boundary

This document approves a target structure only when the user accepts it.
Source migration starts after that acceptance. The next step is a concrete
migration plan for the accepted structure, followed by incremental moves.
