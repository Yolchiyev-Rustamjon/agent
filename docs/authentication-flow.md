# AD BioGuard authentication flows

## Deployed compatibility flow

```mermaid
sequenceDiagram
    participant U as User/UI
    participant A as Windows Agent
    participant B as External BioGuard Backend
    U->>A: Start session
    A->>B: POST /api/agent/session/start/ (username, pc_id)
    B-->>A: session_id, timeout
    alt Webcam face
        U->>A: Capture browser camera frame
        A->>B: POST /api/face/agent/check/
        B-->>A: status
    else Phone face or fingerprint
        A-->>U: Render existing QR URL
        loop Up to 120 seconds
            A->>B: Existing status endpoint
            B-->>A: pending, verified/completed, expired, or blocked
        end
    end
    A-->>U: Existing success/failure callback
```

This deployed flow is retained during Phase 2. The agent must not silently
change endpoint paths, body fields, QR URL formats, poll interval, timeout, or
status semantics.

## Phase 2 provider flow

The orchestration layer creates an `AuthContext` containing user, device ID,
backend session ID, and non-secret request metadata. It invokes
`AuthenticationManager`, which selects a provider allowed by supplied policy.
The provider returns an `AuthResult`; the orchestration layer maps its
normalized state to the existing UI callbacks.

```mermaid
sequenceDiagram
    participant UI
    participant O as Orchestration
    participant M as AuthenticationManager
    participant P as AuthProvider
    participant B as Existing Backend
    UI->>O: Select existing authentication method
    O->>M: authenticate(provider_id, context)
    M->>P: authenticate(context)
    P->>B: Existing compatible request(s)
    B-->>P: Existing response(s)
    P-->>M: AuthResult
    M-->>O: AuthResult or typed error
    O-->>UI: Existing callback
```

`BioGuardFaceProvider` owns the webcam-face call. `RemoteApprovalProvider`
owns phone QR start/poll behavior. Remote approval is explicitly marked as
remote, not hardware-backed or offline-capable.

## Future challenge-response flow

This flow is documented only; it is not enabled until the external backend
implements `backend-required-changes.md`.

1. Agent requests a short-lived server challenge for an active device and
   pre-authentication session.
2. Backend returns a challenge ID, random challenge, expiry, allowed providers,
   and policy constraints.
3. Selected authenticator creates a provider-specific signed assertion.
4. Agent submits assertion, credential ID, provider ID, device ID, and
   challenge ID.
5. Backend verifies proof and centrally enforces user, device, credential,
   challenge, and policy state before creating a session.

The core must never treat `authenticated: true` or an editable local file as
cryptographic proof.

## Offline compatibility

The present local-password offline path remains only to prevent immediate user
breakage. It is not policy-signed, time-bounded, device-credential-bound, or
queued for audit synchronization. A future offline manager may permit access
only after validating a signed, unexpired policy and allowed provider evidence.
