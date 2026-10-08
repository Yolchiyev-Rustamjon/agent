# Platform layout migration — 2026-10-08

The user approved `agent-file-structure-proposal.md`. Existing source was
preserved before migration in `.migration-backups/20261008-164127-source.zip`
with a matching SHA256 manifest. Both include the pre-existing working changes.
The archive excludes virtual environments, runtime caches and application data.

## Result

- `main.py` is now a safe, shared entrypoint; `app/bootstrap.py` selects the OS.
- Windows startup, lock UI, session monitoring, display/keyboard/taskbar,
  idle monitoring and registry identity live in `platform_adapters/windows/`.
- The common UI controller lives in `app/controller.py`; OS actions use its adapter.
- LAN and disable services live in `services/`.
- Windows DPAPI certificate persistence lives in `storage/legacy_windows_cert.py`.
  Shared certificate generation/signing remains in `core/cert.py`.
- Offline password verification remains in `core/offline.py`; file access is
  delegated to `storage/legacy_files.py` without changing the original formats.
- Windows build configuration now lives in `builders/windows/`; CI uses those paths.
- Linux/macOS directories are explicit placeholders that reject launch.
- Old Python paths alias the relocated modules and retain shared mutable state.
  Certificate compatibility forwards legacy paths and persistence helpers.
- At the user's follow-up request, all builder files were consolidated under
  `builders/` and root build compatibility entrypoints were removed.

## Validation

- Baseline before migration: 27 unittest tests passed.
- After migration and review fix: 38 unittest tests passed.
- Controlled Windows startup smoke test resolves the correct UI URL and
  wires the Edge Chromium runtime; native calls and GUI launch are mocked.
- The canonical PyInstaller entrypoint resolves source/assets from project root.
- All 71 archived source files match their SHA256 manifest.
- Python source syntax and JavaScript syntax were checked.
- Independent review found a certificate mutable-state regression; a failing
  compatibility test reproduced it, and the forwarding fix passed the full suite.

## Practical limits

No real lockscreen or OS session transition was launched during migration.
The full Windows executable/installer was not built in this environment.
`ui/qrcode.min.js` and `icon.ico` were already missing locally; the existing
CI workflow downloads/generates them before building. Migration does not add
native Linux/macOS authentication or change backend enrollment behavior.

Existing device IDs, certificate data and offline credential data were not moved
or rewritten by the migration. Old import aliases are retained for the transition.
