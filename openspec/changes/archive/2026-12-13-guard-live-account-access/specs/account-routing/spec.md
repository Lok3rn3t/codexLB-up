## ADDED Requirements

### Requirement: A live connection respects withdrawn account access

The proxy MUST reject new work for a paused or deactivated owner and for a stored access token explicitly rejected as invalidated, revoked or expired. It MUST check availability before dispatch on an existing WebSocket. A refresh-only warning MUST keep an otherwise usable token eligible until its known expiry.

#### Scenario: An operator pauses the account after the first turn
- **GIVEN** an open direct WebSocket whose owner was paused
- **WHEN** another creation reaches the final send boundary
- **THEN** the owner receives no new frame and the proxy releases unsent reservations
- **AND** existing work can finish and a hard continuation cannot cross accounts

#### Scenario: Server rejection takes precedence over a future JWT expiry
- **GIVEN** an explicitly rejected access token with an expiry one hour away
- **WHEN** a new request selects an account or reuses a bridge
- **THEN** that account is unavailable until its access is restored
