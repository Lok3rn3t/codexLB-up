## ADDED Requirements

### Requirement: Canonical thread affinity travels in an encoded owner header

The proxy's canonical `thread_header` selection key SHALL use `x-codex-bridge-affinity-key-b64` containing padded URL-safe Base64 of its UTF-8 bytes, as the sole exception to rejecting raw control-character affinity metadata. The plain affinity-key header SHALL be absent. Signatures SHALL cover the decoded key. Other keys SHALL retain existing validation and representation.

#### Scenario: A canonical thread key reaches its owner unchanged

- **WHEN** an anchored or unanchored request forwards a canonical thread-only or process-and-thread key
- **THEN** every emitted header value is safe for HTTP
- **AND** signature verification reconstructs the exact key including its leading line feed
- **AND** the owner selects the bridge with that exact key

#### Scenario: Ordinary keys retain their representation

- **WHEN** a safe affinity key such as `sid-123` or `b64:c2lkLTEyMw==` is forwarded
- **THEN** it stays unchanged in the plain affinity-key header
- **AND** a different control-character key still fails before dispatch

### Requirement: Encoded owner affinity is validated before use

The owner SHALL reject malformed, noncanonical, non-UTF-8, or conflicting encoded affinity metadata with HTTP 400 `bridge_forward_invalid`. Only the exact canonical thread-key shape and `thread_header` kind SHALL be accepted. Both key headers together or a signature that does not cover the decoded key SHALL be rejected.

#### Scenario: Tampering and ambiguous encodings fail closed

- **WHEN** a request carries invalid encoding, a wrong key shape or kind, both headers, or a substituted signed key
- **THEN** the owner returns the structured 400 error without using that affinity key

## MODIFIED Requirements

### Requirement: Owner forwarding rejects illegal reconstructed header metadata

Owner-forwarded HTTP bridge requests MUST validate reconstructed bridge
metadata before building signatures or posting headers to another owner.
Metadata values sent as signed bridge headers MUST NOT contain illegal HTTP
header control characters. The exact canonical thread selection key MAY contain
its leading line feed only when represented by the dedicated encoded affinity
header; its decoded value remains the signed value. Other original affinity,
downstream turn-state, file-owner, client-IP, origin/target instance, or
reservation metadata containing an illegal control character MUST fail closed
with the structured `bridge_forward_invalid` error instead of sending the owner
request. Ordinary client headers with illegal HTTP control characters MUST be
omitted from the forwarded header map.

#### Scenario: Unsafe reservation metadata fails closed

- **GIVEN** an owner-forward request carries API-key reservation metadata
- **AND** one reservation field contains an illegal HTTP header control character
- **WHEN** the origin builds the owner-forward request
- **THEN** it returns `bridge_forward_invalid`
- **AND** it does not omit only the reservation headers while keeping the owner as reservation-settlement authority

#### Scenario: Unsafe client header is omitted

- **GIVEN** an owner-forward request includes an ordinary client header with an illegal HTTP header control character
- **WHEN** the origin builds the owner-forward request
- **THEN** that client header is not forwarded
- **AND** the signed bridge-forward metadata remains valid
