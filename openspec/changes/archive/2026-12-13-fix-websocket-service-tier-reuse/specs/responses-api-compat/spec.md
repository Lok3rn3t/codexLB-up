## ADDED Requirements

### Requirement: Direct WebSocket reuse respects requested service tiers

For an independent Responses `response.create` with a specific service tier,
the proxy MUST check the open upstream account against the current model and
tier eligibility rules before reuse. A tier change alone MUST NOT override
account ownership, interrupt pending work or force an eligible socket to close.

#### Scenario: Only another account supports Fast

- **WHEN** a direct WebSocket finishes a standard request on account A
- **AND** a new independent request asks for `fast` and only account B is eligible for `priority`
- **THEN** the proxy selects B and forwards `priority` without A's turn state

#### Scenario: The existing account supports Fast

- **WHEN** the current account is eligible for the requested tier
- **THEN** the proxy MUST NOT reconnect solely because the requested tier changed

#### Scenario: No eligible account supports Fast

- **WHEN** the open account cannot serve an independent priority request
- **AND** normal selection finds no account supporting the model at that tier
- **THEN** the proxy returns the usual selection error without forwarding the request on the old socket

#### Scenario: A continuation requires the existing owner

- **WHEN** a follow-up requires the open account to preserve continuity
- **THEN** a different account advertising the requested tier MUST NOT cause an owner switch

#### Scenario: Another request still uses the socket

- **WHEN** a tier requires switching accounts while another request is pending
- **THEN** the proxy returns a `response.failed` event with `stream_incomplete` for the new request
- **AND** the pending response retains its upstream connection

### Requirement: WebSocket service tier observations belong to one upstream attempt

Direct and HTTP-bridged Responses WebSockets MUST preserve the requested tier
across transparent retries. Only tier observations from the attempt being
settled MAY determine its actual and billable tiers.

#### Scenario: A replacement attempt omits its tier

- **WHEN** a priority request receives `default` before an upstream failure
- **AND** the replacement succeeds without reporting a tier
- **THEN** the request log records requested `priority`, actual null and billable `priority`

#### Scenario: A single attempt reports a tier before completion

- **WHEN** the settling attempt reports `default` and later omits the tier at completion
- **THEN** the proxy records `default` as both actual and billable
