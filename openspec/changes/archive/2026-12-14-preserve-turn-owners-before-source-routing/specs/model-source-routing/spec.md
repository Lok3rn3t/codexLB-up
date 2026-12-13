## ADDED Requirements

### Requirement: Recorded subscription ownership takes precedence over source routing

When an enabled or disabled source matches a Responses request, the proxy MUST resolve supplied turn-state and previous-response evidence in the current API key scope before dispatch or denial. A proven subscription owner MUST retain the turn on HTTP and WebSocket requests. Conflicting owners and unresolved non-synthetic turn markers MUST fail before forwarding. A marker's shape alone MUST NOT establish account ownership.

#### Scenario: A registered turn marker is the only continuity signal
- **WHEN** a client sends the turn marker owned by a subscription account under the same API key
- **THEN** the proxy keeps the continuation on that account even if the requested model also matches an enabled or disabled external source

#### Scenario: An unregistered synthetic marker has no previous response owner
- **WHEN** the turn marker is an unregistered proxy-shaped placeholder and no other hard owner is known
- **THEN** normal source routing or the disabled-source refusal remains in effect

#### Scenario: Two owners disagree
- **WHEN** turn state and a previous response have conflicting recorded owners
- **THEN** the proxy returns a continuity conflict without contacting a source or either subscription account
