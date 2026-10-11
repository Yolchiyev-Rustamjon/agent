# Windows install and authorized online uninstall

Status: conversational workflow approved; written specification awaiting review.

## Agreed outcome

Windows Setup asks for the organization activation token before copying agent
files. After online activation it shows organization, device, target Windows
user and installation location, then installs and finishes. Existing activation
is shown explicitly. Paste, retry, native Cancel and window close remain usable.

Removal requires a separate, short-lived, single-use, device-bound code issued
by the organization administrator, or by the owner of a personal workspace.
Offline removal is forbidden. Backend revokes device authorization and sessions;
local removal cleans credentials and files. Device/key history remains available
for audit. Successful removal releases the BioGuard device allocation, not the
Windows license. Reinstallation uses fresh activation and keys.

SIMULATE and EXIT remain visible and working before production release.
Linux/macOS remain explicitly unsupported placeholders; their future adapters
must implement the same lifecycle rules.

## Current code and constraints

- `builders/windows/bioguard_installer.iss` currently calls the activation helper
  from `[Run]` after copying files. Removal currently kills by executable name and
  deletes user data without organization approval.
- `app/installer_activation.py` skips an already-activated machine silently.
- DPAPI provisioning belongs to the original interactive agent user, not an
  administrator who supplied UAC credentials and not LocalService.
- Backend is the sibling `../auth` Django project. `Device` lives in
  `apps/common/models.py`; organization activation is in `apps/org/views.py`.
  Devices already have public keys, certificate IDs, active/revoked state.
- Existing device DELETE physically deletes the row; it must not provide a
  bypass around the new removal policy or erase lifecycle audit records.
- `Device.license` / `windows_license` is a Windows identity field. No BioGuard
  subscription/seat entitlement model has been identified in the inspected code.
  Device allocation release must be represented separately; subscription billing
  or new paid quota enforcement is outside this change.

## Component boundaries

Shared lifecycle orchestration and UI coordination live in `app/` and `services/`.
Windows identity, DPAPI, verified process shutdown, elevated copying and removal
live in `platform_adapters/windows/`. Packaging remains in `builders/windows/`.

A bundled pre-copy helper runs under the intended interactive user. It can be
extracted into Setup's staging area; no installed application files are copied
until activation succeeds. Code and protected operation records are distinct:
tokens never enter command arguments, logs, installer response files or plaintext
temporary files. Privileged operations receive only validated non-secret state
through an authenticated user/operation-bound channel. Caller identity must be
verified rather than trusted from supplied SID, PID or username.

Backend owns approval, removal-code claims, revocation, allocation and audit.
Windows administrator permission is additionally required for system files; it
does not replace organization/owner approval.

## Install lifecycle

1. Start from the intended user's unelevated desktop. Refuse an ambiguous target
   identity with an actionable restart instruction; do not silently enroll the
   administrator. Perform protected-storage preflight.
2. Show activation page first. For stored credentials, ask the backend to confirm
   current binding and show organization/device state. Local presence alone is
   not evidence of a current active enrollment. Reject conflicting identity.
3. For new activation, accept a pasted org token and prove possession of the new
   key using the existing signed bootstrap protocol. Perform no biometric session
   creation during Setup. Personal workspaces reuse their authorized activation
   mechanism; introducing a new personal login UI is outside this change.
4. Persist returned credentials atomically under the intended user. Show the
   ready-to-install summary only after successful online activation/persistence.
5. Obtain UAC permission for privileged installation; copy files and configure
   startup. Remove duplicate startup registration that would start the same agent
   twice. Finish with optional launch as the intended user.

Activation and installed state are distinct. Cancel after enrollment retains the
protected enrollment and allows a subsequent installer to show/reuse it. It must
not silently consume a fresh token, allocate a second device or claim installation
succeeded. Copy rollback does not undo a committed backend enrollment.

An operation ID and exact key/device binding must permit safe retrieval of a
committed activation response after a lost response. Until implemented and tested,
show recovery guidance rather than reporting success after an uncertain commit.
Native Cancel/X does not wait for an unbounded network call; already submitted
requests require bounded completion/reconciliation without UI callbacks to a
destroyed window.

## Authorized removal lifecycle

Backend device states: `active -> removal_pending -> removed`. Revocation at
`removal_pending` immediately denies ordinary agent authentication. Installed
allocation is released exactly once after confirmed cleanup. Enrollment-only
devices and legacy installations require explicit migration rules.

1. Open uninstaller and display the target organization/workspace and device.
2. Accept a distinct removal code. Online preflight validates expiry, scope,
   issuer authority and device binding without consuming it or modifying files.
   Return a masked confirmation summary. Offline/unavailable backend shows
   retry/cancel; agent, keys and files remain unchanged.
3. Display the ready-to-remove summary. Cancel before final confirmation makes
   no revocation or destructive changes.
4. Obtain required Windows privileges. At final confirmation, atomically claim
   the code and create a removal operation, revoke certificates and applicable
   device credentials, invalidate pending/active sessions, set removal_pending
   and record issuer/device/time. Concurrent claims have one winner.
5. Persist a DPAPI-protected, narrowly scoped recovery receipt before cleanup.
   It authorizes only status/completion of this removal operation; it grants no
   login, enrollment or other-device privileges. Backend status recovery uses
   the same bound operation after a lost response, not a second code claim.
6. Stop only this installation's verified processes/service. Remove startup
   entries, application files, webview cache, local keys/certificates and offline
   agent credentials under the recorded target user. Never delete the UAC
   administrator's profile by relying on elevated user-directory constants.
7. Submit online completion using the operation receipt. Backend records removed
   and releases the allocation once. Delete the recovery receipt and finish only
   after acknowledgement; retries of completion are idempotent.

Offline start is always blocked. If connectivity is lost after backend approval,
pause at the next recoverable boundary and show removal_pending, not success.
Already completed local deletions cannot be reversed. A small protected recovery
helper/receipt survives until online completion; it must not depend on removed
application files or on credentials already revoked/deleted. On recovery, check
the operation online before resuming any remaining destructive step.

If cleanup fails, do not release allocation or reactivate old credentials.
Report remaining work and allow the same operation to resume online. Reinstallation
requires authorized fresh enrollment; archived old certificate/key bindings remain
revoked even when the same physical device identity is reused.

## Proposed backend API contracts

These routes are new contracts, not existing available APIs:

- Authenticated panel POST `/api/devices/<id>/removal-code/`: issuer must be an
  authorized admin of that device's company, or the personal workspace owner.
  Generate a cryptographically random code with a 10-minute lifetime, show once,
  store only a keyed digest; issuing a replacement invalidates an unused old code.
- POST `/api/agent/removal/check/`: validate code/device proof and return summary;
  rate-limit failures and redact secrets. No code consumption or state change.
- POST `/api/agent/removal/begin/`: final atomic claim and revocation; operation
  ID is bound to the exact enrollment generation. Return recovery authorization.
- POST `/api/agent/removal/status/` and `/complete/`: special operation-bound
  authorization because normal device requests are now revoked. Repeated matching
  requests return existing state; incorrect proof or unrelated operations fail.

Exact device proof uses existing request-signature verification for active
enrollments. Revoked/pending recovery accepts only the removal protocol's scoped
proof. Admin-issued device-specific recovery covers broken/missing credentials;
no unsigned UUID-only bypass is allowed. Ordinary authentication continues to
reject revoked keys. Code claim/revocation and session invalidation must share a
transaction; use conditional claims as well as locks for SQLite compatibility.

Audit retains actor, device/enrollment, operation, timestamps, outcome and revoked
public key/certificate references. Never retain raw codes or private material.
Device DELETE must become an authorized audited lifecycle action and cannot
release allocation merely because a row disappears. Re-enrollment archives the
old binding rather than overwriting its revocation history.

## Security boundary

The product can gate its supported uninstall route. This does not prevent a
fully privileged local administrator from manually deleting files/reinstalling
Windows. Existing demo overlay and VM service must not be advertised as native
Windows login enforcement. No Credential Provider/filter or production rollout
is added by this work.

## Verification and delivery

Backend tests cover company/personal issuer authorization, cross-tenant denial,
expiry, replay, wrong device/generation, parallel claim, revoked keys, session
invalidation, idempotent completion, fresh enrollment and retained audit. Tests
must use isolated databases, never the live `db.sqlite3`.

Agent tests cover no copy before activation, existing status display, retry and
Cancel/X, secret redaction, identity binding, offline removal with no side effects,
cleanup failures, lost responses, recovery after key deletion and protected receipt
handling. Windows acceptance in a disposable VM covers native UAC user switching,
DPAPI separation, native cancellation, real Setup/uninstall, restart and rollback.

Update stale installer documentation only when implementation changes. Maintain
independent OS versions and catalog. Publishing a new package is a separate step:
do not advertise a download or production readiness before actual publication.

Implementation plan follows written-spec review. Backend writes outside the
current agent writable root require environment approval when attempted.
