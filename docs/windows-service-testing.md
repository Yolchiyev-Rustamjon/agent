# Windows service foundation: disposable VM only

This build separates the interactive GUI from session authority. It does **not**
implement Windows logon enforcement, authenticated backend grants, TPM keys,
administrator tamper resistance or kernel protection. Killing the existing GUI
can still expose an already logged-in desktop. A service restart is recovery,
not proof of access enforcement. No service has been installed on the development
workstation by this change.

## Preparation and build

Use a disposable Windows VM, take a snapshot, and keep a separate administrator
account and VM console available. Install the project requirements and PyInstaller
inside that VM. From the repository root:

```powershell
python -m PyInstaller builders/windows/bioguard-service.spec --clean
```

The output is `dist/BioGuardService/BioGuardService.exe` plus its dependencies.
Copy the **entire** output directory to the actual Windows Program Files folder,
renaming that directory `BioGuardAuthority`. Do not use the Desktop, Downloads,
network shares, junctions, symbolic links or user-writable installation directories.
Install rejects paths outside that dedicated directory and reparse points.

In an elevated VM PowerShell:

```powershell
& 'C:\Program Files\BioGuardAuthority\BioGuardService.exe' install --vm-test
sc.exe qc BioGuardAuthority
sc.exe qsidtype BioGuardAuthority
sc.exe sdshow BioGuardAuthority
sc.exe qfailure BioGuardAuthority
& 'C:\Program Files\BioGuardAuthority\BioGuardService.exe' start --vm-test
& 'C:\Program Files\BioGuardAuthority\BioGuardService.exe' status
```

Expected: automatic start, `NT AUTHORITY\LocalService`, unrestricted service SID;
SYSTEM and administrators retain administration, interactive users receive only
QUERY_STATUS. Protected installation ACLs allow SYSTEM/admin full access and
the service SID read/execute. Two failure restarts use 5s then 30s delays, followed
by no restart; non-crash failures with nonzero exit status also trigger recovery.
The owner of every installed file/directory is changed to Administrators so a
previous ordinary-user owner cannot rewrite the protected DACL. Inspect ownership
and permissions of the entire installation tree in the VM.
If service security configuration fails, installation removes the
service rather than leaving a runnable partially configured service.

## Acceptance checks

Log into an ordinary VM account. With a functioning Python/pywin32 environment:

```powershell
$env:ADBIOGUARD_VM_TESTS = '1'
python -m unittest tests.windows.test_service_integration -v
```

Tests verify native SCM access denial for STOP/CHANGE_CONFIG/DELETE/WRITE_DAC/
WRITE_OWNER while allowing QUERY_STATUS, then verify authenticated named-pipe
status and rejection of `unlock`. Tests never install, start, stop or delete the
service. A missing/running-misconfigured service is a test failure, not a skip.

**Native prerequisite still unverified:** session discovery uses WTS queries as
LocalService. Querying another user's session requires WTS Query Information
permission, whose effective availability depends on the VM configuration. Verify
this before accepting the service as operational. If denied, the service fails
without granting access; design least-privileged session discovery permissions
before deployment. Do not silently change the service to LocalSystem.

Also test these outcomes manually in the VM:

1. Ordinary user's Task Manager/`sc.exe stop` cannot stop the service; normal users
   cannot replace its executable or dependencies. Administrators can stop/remove
   it for recovery; there is no claim of administrator resistance.
2. Stop/start as administrator: generation changes and old attempts disappear.
   Requests carrying the old generation are rejected.
3. Switch users, log off, reconnect through RDP: endpoints follow the real token
   session, stale session bindings disappear, cross-session requests are rejected.
4. Send malformed/oversized frames, duplicate IDs, invalid handshake, and idle
   clients. Connections close or return bounded errors; the service stays usable.
5. Kill the GUI: authority still reports MFA_PENDING. Record that desktop exposure
   remains possible until the separate native enforcement deliverable exists.
6. Crash the service from the admin account: inspect SCM restart delays; pending
   state is fresh. Reboot: automatic-start service should start without being explicitly
   started. Neither result establishes OS access denial.
7. Run the current pre-release GUI: SIMULATE and EXIT stay visible and working.
   This foundation does not supervise or restart the GUI after intentional EXIT.

## Transport contract

Local pipe `\\.\pipe\BioGuardAuthority-v1-<session_id>` rejects remote clients.
Clients open with individual read/write/synchronize access `0x00100003`; generic
write is unsuitable because it includes permission to create another pipe instance.
Use identification impersonation SQOS (`0x00110000`). First send exactly the ASCII
message `BIOGUARD/1`; the authenticated reply supplies generation and token-bound
SID/session. This handshake never changes authorization state.
Keep the client handle in its default byte read mode: every response is a four-byte
unsigned big-endian JSON payload length followed by that many UTF-8 bytes (at most
64 KiB). Read exactly those lengths. Do not call SetNamedPipeHandleState using
this restricted client handle. Each request is one message written by one WriteFile.

Then send version-1 JSON messages containing request_id, command, session_id,
user_sid and generation. Commands are only status, begin_attempt and cancel_attempt
(the latter additionally requires attempt_id). Maximum frame is 64 KiB, maximum
256 requests per connection; reconnect afterward. Every message is authenticated
from its Windows token after reading. Request history is per connection; attempts
and generation belong to the service. Same-user malware can imitate the GUI and
cause denial of service; UI identity alone never grants access.

## Rollback

In elevated VM PowerShell:

```powershell
& 'C:\Program Files\BioGuardAuthority\BioGuardService.exe' stop --vm-test
& 'C:\Program Files\BioGuardAuthority\BioGuardService.exe' remove --vm-test
sc.exe query BioGuardAuthority
```

Confirm service absence, then restore the VM snapshot. Do not remove Windows
recovery login providers or install drivers/authentication packages in this test.

Windows references: [service/UI separation](https://learn.microsoft.com/en-us/windows/win32/services/interactive-services),
[pipe ACL rights](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-security-and-access-rights),
[client impersonation](https://learn.microsoft.com/en-us/windows/win32/api/namedpipeapi/nf-namedpipeapi-impersonatenamedpipeclient).

## Current coordinated security changes

The VM CLI now creates a manual-start service first, resolves its actual service
SID, protects the files/owner, installs recovery/service ACLs, then switches to
automatic startup. Configuration failure removes the never-started service.
This supersedes the earlier manual-start/reboot expectation above. Never describe
that automatic startup as Windows logon enforcement.

CI builds both PyInstaller bundles and compiles `bioguard_service_vm.iss` as a
separate, explicitly confirmed VM installer. The demo installer still requests
the org token in its original user-context activation process, and SIMULATE/EXIT
remain. The VM package never registers a Credential Provider/filter. Its installer
refuses an existing service: in-place upgrade is unimplemented rather than an
unsafe overwrite. Snapshot the disposable VM, remove old VM service explicitly,
then install; restore the snapshot for rollback. Cancellation before install must
leave no service; cancellation/start/configuration failure must be inspected for
partial state before declaring the VM clean.

After installing in a VM as administrator, log in as an ordinary user and run:

```
powershell -File builders/windows/verify-service-vm.ps1 -DisposableVM
```

Record the OS build/account type and actual outputs. Repeat after reboot and
admin-induced service crash. Run native SCM/IPC tests after each UI termination
and user switch. Native WTS permissions under LocalService remain unverified.
For upgrade, installation/cancel, removal and rollback preserve a snapshot and
separate administrator console. The service remains only MFA_PENDING: native
login/unlock/password/biometric/filter/offline/RDP/recovery requirements are
outstanding; do not install a placeholder provider to pretend they are covered.

Desktop installer identity: start Setup from the unelevated target user desktop.
The activation and optional launch use Inno `runasoriginaluser`, including UAC
over-the-shoulder elevation. If Setup was already elevated, uncheck immediate
launch and enroll later from the intended desktop user. Validate this on a VM;
Linux regression tests cannot establish the actual UAC identity transition.
