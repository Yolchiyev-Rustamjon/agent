# Windows installation and online removal

Current source requires interactive activation before installed application files
are copied. Published older packages retain their original behavior.

1. Open Setup from the intended Windows user's desktop. Setup elevates for system
   files; activation stays in that original user's context.
2. Paste the organization token. An enrolled PC shows its current online status
   explicitly. Failed requests allow retry and native Cancel/X.
3. Review organization, device, Windows user and installation directory. Install
   becomes available after the asynchronous online readiness check.
4. Copy files and finish. Biometric sessions belong to the running agent.

Tokens travel in memory through a local process-verified pipe. Private keys and
pending activation/removal journals use user-bound DPAPI. Lost activation
responses recover with the prepared key's proof. Secrets are never command
arguments, plaintext temporary files or log entries.

## Removal and recovery

The company admin or personal owner issues a device-specific code in the panel.
It expires in ten minutes and binds the current certificate generation. Checking
does not consume it. Online begin atomically consumes it, revokes ordinary device
authentication and sessions, and retains audit records. A separate protected RSA
key authorizes only that removal operation.

The native uninstaller checks online permission before deleting files. Original
user cleanup removes credentials, caches and the prepared activation journal.
Server acknowledgement marks removal complete and releases the BioGuard
allocation. Windows Product ID remains device metadata.

After installation, an admin-protected master is created under
`%ProgramData%\AD BioGuard\native-removal`. If files remain, run its
`BioGuardLifecycle.exe --retry-native-removal` as administrator. It launches a
disposable native uninstaller copy and checks online authorization again. The
installed desktop user must be logged in. Target identity metadata survives
until completion is acknowledged.

Inno holds its current DAT exclusively even before InitializeUninstall. Removal
therefore validates the prepared snapshot's generation, SID, path and file hashes
without reading the locked source DAT. New installations always refresh the
snapshot after the uninstall log is finalized. If an older installed package
failed while copying its DAT, close its uninstall/error windows and run
[resume-authorized-removal.ps1](../builders/windows/resume-authorized-removal.ps1)
in administrator PowerShell. This uses the existing installed helper, takes the
snapshot while no uninstaller holds the DAT, and opens a disposable uninstaller
copy. Resume checks the already-started operation online; no new code is needed.

If only credential cleanup/server completion remains, the original user can run
`%LocalAppData%\ADBioGuardRemoval\BioGuardLifecycle.exe --resume-removal`.
Protected receipts clear only after acknowledgement. Recovery executable masters
are currently retained after completion. Reinstall requires a fresh key and
certificate; archived revoked keys cannot be reused.

## Deployment and validation

Deploy backend routes and apply `common/0015_device_removal_state` and
`device/0005_device_removal` and `device/0006_removal_code_generation` before distributing the installer. The original implementation did not
migrate the live database or publish a package. SIMULATE and EXIT remain.

The follow-up `0006` repairs databases that applied `0005` before certificate
generation binding was introduced. It also accepts the temporarily expanded
`0005` schema without adding the same column twice. Unbound old codes remain
invalid for enrolled devices; create a new removal code after migration.

Controller tests, native DPAPI/local-pipe checks and Inno compilation are tested
locally. Full install/remove, cross-user UAC, Cancel/X during requests/copying,
locked files, cache failure, reboot and interrupted removal still require a
disposable Windows VM. Inno compilation uses placeholder agent binaries; it is
not a release package. A local administrator can manually remove files; native
tamper enforcement is outside the implemented agent.
