# Security implementation evidence and boundaries

## Implemented
- Coordinated v1 RSA-PSS request envelope and bootstrap key possession; backend
  rejects unsigned desktop requests and binds certificates/devices/users/sessions.
- Database unique nonce claims, bounded validity/cleanup, parallel duplicate test.
- Atomic organization enrollment with public-key validation and revocation checks.
- Single verified user-bound DPAPI credential bundle, atomic replacement and
  verified legacy migration. No plaintext private-key fallback. DPAPI is neither
  a TPM key nor a non-exportability guarantee. Installer and desktop use the same
  interactive user; LocalService never reads that user's blob. Local admins and
  same-user compromise remain outside DPAPI's protections.
- Preflight DPAPI check prevents token consumption when protection is unavailable.
  A protected prepared-key journal allows signed certificate recovery after a
  lost activation response; it cannot undo server commits by filesystem rollback.
- Online-only removal uses admin/owner-issued, ten-minute, certificate-generation
  codes, atomic claims, session revocation and a separate recovery RSA key.
  Audit history remains, allocation releases only on completion, and re-enrollment
  rejects archived revoked public keys even with alternate PEM encodings.
  See [Windows lifecycle details](windows-installer-cancellation.md).

## Windows boundary

Personal agent requests resolve the biometric username from the active owner of
the signed certificate's personal workspace. The Windows account name does not
select another user. Company workspaces retain their username checks; duplicate
hardware UUIDs in other workspaces do not redirect requests. Revoked certificates
and inactive owners/users remain denied. Session responses carry the canonical
username used by the agent's face and remote approval contexts.

Existing LocalService/session IPC is a foundation, not desktop/login enforcement.
It exposes only status/begin/cancel, authenticates token SID/session after each
message and rejects unlock. User/PID claims never substitute for impersonation.
UI termination does not change its MFA_PENDING state, but may expose the logged-in
desktop. Do not advertise demo overlays as mandatory access control.

Native Credential Provider/filter code and service-consumable, Windows-session-bound biometric grants are not yet
implemented. There is no Windows VM in this cloud instance. Ordinary-user SCM
rights, LocalService WTS access, auto-start/crash/reboot, cross-user DPAPI isolation and installer
cancellation/update/removal must be checked in a disposable VM. Never register
an untested provider or filter on a primary PC. Keep a VM snapshot and separate
administrator/console recovery access. RDP/offline/domain/Microsoft account
coverage cannot be claimed by these Python tests.

## Important discovered defect
The backend's phone fingerprint path previously accepted matching rawId alone.
It now verifies WebAuthn registration and assertions with server challenges,
origin/RP-ID, user verification, stored public keys, counters and atomic challenge
consumption. Legacy credentials must be registered again. Synthetic real ECDSA
assertions are tested; actual browser/hardware ceremonies remain unverified.
WebAuthn user verification can use a PIN, so this is not a guarantee of fingerprint
hardware use. Face matching has no tested liveness guarantee. Native login grants,
Credential Provider/filter and service/LogonUI authorization are outstanding.

## Reproduce
Source /workspace/.cloud/bioguard/env.sh in cloud. Backend tests require explicit
module labels (default discovery finds zero):

```
cd /workspace/auth
python manage.py test apps.device.tests apps.org.tests apps.agent.tests apps.common.tests apps.biometrik.tests apps.role.tests apps.log.tests --noinput
cd /workspace/agent
python -m unittest discover -v
python tests/backend_smoke.py
```

The real HTTP smoke needs isolated Django settings/database, migrated schema and
Django listening at 127.0.0.1:8000. It creates/deletes uniquely named synthetic
records; generated private key and token stay in memory. Never run against a real
database. Production/ngrok connectivity, actual face/fingerprint hardware and
native Windows acceptance remain unverified.

Current CI, package hashes, review regressions and remaining native work: [handoff](cloud/security-handoff-2026-10-08.md). Native DPAPI roundtrip/corruption passed Windows CI; full VM acceptance and enforcement remain outstanding.
