# Required BioGuard Backend changes

## Boundary

This file describes contracts for the external BioGuard Backend. They are
**not** implemented in this agent repository. Existing endpoint contracts stay
in use until the backend deploys a compatible version.

## Create an authentication challenge

**Endpoint:** `POST /api/auth/challenge`

**Authentication requirement:** Existing authenticated device request or an
authenticated pre-session bootstrap. The backend resolves user/device identity;
it must not trust arbitrary client-supplied user IDs.

**Request schema:**

```json
{
  "device_id": "backend-device-id",
  "requested_provider_ids": ["windows_hello", "fido2"],
  "session_context": "opaque-pre-session-id"
}
```

**Response schema:**

```json
{
  "challenge_id": "opaque-id",
  "challenge": "base64url-random-bytes",
  "expires_at": "2026-09-21T12:00:00Z",
  "allowed_provider_ids": ["windows_hello", "fido2"],
  "policy": {"version": "42", "minimum_auth_strength": "hardware_backed"}
}
```

**Database/model change:** `AuthenticationChallenge` records user, device,
protected challenge value/hash, provider constraints, issued/expiry timestamps,
and `consumed_at`.

**Security validation:** Cryptographically random challenge; short expiry;
bind to session/user/device; allow one successful consumption only; reject
inactive/revoked user or device; rate limit creation.

**Reason:** Prevent replay and provider-policy bypass.

## Submit an authentication assertion

**Endpoint:** `POST /api/auth/assertions`

**Authentication requirement:** Device proof used to obtain the challenge plus
the provider-specific assertion.

**Request schema:**

```json
{
  "challenge_id": "opaque-id",
  "device_id": "backend-device-id",
  "provider_id": "windows_hello",
  "credential_id": "base64url-credential-id",
  "assertion": {
    "client_data_json": "base64url",
    "authenticator_data": "base64url",
    "signature": "base64url",
    "user_handle": "base64url-or-null"
  }
}
```

**Response schema:**

```json
{"status": "verified", "session_id": "backend-session-id", "expires_at": "2026-09-21T12:30:00Z"}
```

**Database/model change:** Store assertion audit metadata and credential
counter/last-used time; atomically consume the referenced challenge.

**Security validation:** Verify challenge state, expiry, and one-time use;
verify active user/device/credential; verify public-key proof, RP/origin
binding where applicable, and signature counter; enforce provider policy before
issuing a session.

**Reason:** The backend, not a client boolean, verifies authentication.

## Begin and finish credential registration

**Endpoints:** `POST /api/credentials/registration-options` and
`POST /api/credentials`

**Authentication requirement:** Active authenticated user/session and active
device.

**Registration-options request:**

```json
{"device_id": "backend-device-id", "provider_id": "windows_hello"}
```

**Registration-options response:** WebAuthn-compatible creation options with a
random registration challenge, expiry, relying-party configuration, user
handle, and allowed algorithms.

**Completion request:** Device ID, provider ID, registration challenge ID,
credential ID, and provider attestation/registration payload.

**Completion response:**

```json
{"credential_id": "backend-credential-id", "provider_id": "windows_hello", "status": "registered"}
```

**Database/model change:** `Credential` needs user, device, provider,
credential ID, public key, attestation metadata, sign count, created/last-used
timestamps, and revocation fields.

**Security validation:** Validate registration challenge expiry/single-use,
attestation and RP/origin policy, algorithm allowlist, unique credential
binding, and active user/device. Never accept or store private keys.

**Reason:** Establish verifiable public credentials across platforms.

## Revoke a device credential

**Endpoint:** `POST /api/credentials/{credential_id}/revoke`

**Authentication requirement:** Authorized administrator or credential owner
under a separately strong session; record the actor identity.

**Request schema:**

```json
{"reason": "lost_device"}
```

**Response schema:**

```json
{"credential_id": "backend-credential-id", "status": "revoked", "revoked_at": "2026-09-21T12:00:00Z"}
```

**Database/model change:** Immutable revocation timestamp/reason/audit record.
Device revocation must separately revoke or deny associated credentials.

**Security validation:** Authorize revoker; make operation idempotent; reject
revoked credentials at assertion verification; audit the action.

**Reason:** Revoke a lost authenticator without deleting its user.

## Fetch a signed offline policy

**Endpoint:** `GET /api/agent/offline-policy?device_id={device_id}`

**Authentication requirement:** Active device credential over verified HTTPS.

**Response schema:**

```json
{
  "policy": {
    "policy_version": "42",
    "issued_at": "2026-09-21T10:00:00Z",
    "expires_at": "2026-09-22T10:00:00Z",
    "offline_auth": {
      "enabled": true,
      "max_hours": 12,
      "allowed_provider_ids": ["windows_hello", "fido2"]
    }
  },
  "key_id": "backend-signing-key-1",
  "signature": "base64url-signature"
}
```

**Database/model change:** Versioned `AuthenticationPolicy` plus auditable
backend signing-key rotation state.

**Security validation:** Canonically serialize/sign policy with a standard
signature primitive; distribute verification keys securely; reject expired,
unknown-key, malformed, or invalid-signature policy. The agent must never
extend duration or allowed providers.

**Reason:** Prevent local policy modification from expanding offline access.

## Synchronize audit events

**Endpoint:** `POST /api/agent/audit-events/batch`

**Authentication requirement:** Active device credential over verified HTTPS.

**Request schema:**

```json
{
  "events": [{
    "event_id": "uuid",
    "event_type": "AUTH_SUCCESS",
    "device_id": "backend-device-id",
    "credential_id": "backend-credential-id-or-null",
    "provider_id": "fido2",
    "offline": false,
    "occurred_at": "2026-09-21T12:00:00Z",
    "metadata": {}
  }]
}
```

**Response schema:**

```json
{"accepted_event_ids": ["uuid"], "rejected": []}
```

**Database/model change:** Immutable `AuditEvent` IDs with a uniqueness
constraint suitable for idempotency.

**Security validation:** Authenticate device; deduplicate event IDs; enforce
batch size and rate limits; validate schema; reject secret-bearing metadata;
retain backend receipt time separately from agent event time.

**Reason:** Support a reliable local queue without duplicate audit records.

## Legacy request-signature migration

The deployed agent signs `device_id:timestamp`. Do not remove this protocol
until deployed agent and backend versions support a versioned replacement. The
new signature must bind HTTP method, canonical path, body digest, timestamp,
and server nonce/challenge when applicable. The backend must enforce strict
timestamp windows, nonce replay storage, certificate/key revocation, key
rotation, domain-separated canonicalization, and version negotiation. It must
not silently accept unsigned requests on endpoints requiring device proof.
