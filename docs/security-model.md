# AD BioGuard Agent security model

## Trust boundary

The external BioGuard Backend is the authority for user, device, credential,
policy, challenge, assertion, and server-session state. The agent is an
untrusted edge component: a local attacker may inspect/change ordinary files,
run as the logged-in user, disconnect the network, or replay captured data.

TLS certificate validation remains enabled. Phase 2 introduces no insecure SSL
override.

## Threat status

| Threat | Current status | Required direction |
| --- | --- | --- |
| T1 Credential-file theft | Partial: DPAPI is used where available, but a PEM fallback exists. DPAPI is not proof of TPM binding. | Prefer non-exportable platform credentials and remove plaintext fallback where secure storage exists. |
| T2 Replay | Unresolved. Legacy signature covers only `device_id:timestamp`. | Random, short-lived, single-use server challenge. |
| T3 Device cloning | Unresolved. MachineGuid/APPDATA identifiers are cloneable metadata. | Bind device identity to credential public keys. |
| T4 Offline policy edits | Unresolved. Offline JSON is mutable and has no policy signature/expiry. | Signed, expiring backend policy with maximum duration. |
| T5 Provider downgrade | Unresolved until policy is enforced by the manager. | Backend-controlled allowed providers, priority, and strength. |
| T6 Stolen device | Partial online status polling only. | Central device and credential revocation at assertion time. |
| T7 Biometric spoofing | Unresolved. Lighting/sharpness are usability checks, not liveness. | Measured liveness/anti-spoofing before claiming resistance. |

## Phase 2 security changes

- Development, test, and production settings are explicit; developer controls
  are off unless enabled by environment.
- Backend URL is configuration-driven rather than hardcoded.
- Provider capabilities prevent face/remote approval from being mislabeled as
  hardware-backed or phishing-resistant.
- Typed network errors replace silent security-sensitive failure handling where
  compatibility permits.

## Explicitly deferred

Phase 2 does not alter the deployed `device_id:timestamp` signature. It does
not claim TPM storage, Secure Enclave storage, liveness, FIDO2, Windows Hello,
signed offline policies, secure LAN controls, or reliable audit-event delivery.
The required replacement protocol is defined in `backend-required-changes.md`.

The LAN HTTP command channel is outside this migration. It needs separately
reviewed mutual authentication and replay protection before it is secure.

## Data handling rules

Never log a password, PIN, biometric template, raw image, private key, full
access token, assertion secret, or certificate private material. Logs may
contain provider IDs, event IDs, backend error categories, and non-secret
identifiers required for operations.
