## ADDED Requirements

### Requirement: Measure upstream phases for direct HTTP streams

The direct Responses streaming path MUST record the first upstream JSON event and the first upstream response.created event independently in the existing request log. Both measurements MUST use the start of the admitted attempt. A missing phase MUST stay null. Local events, synthesized transport failures and upstream keepalives MUST NOT establish either phase, including after normalization.

#### Scenario: Delayed creation
- **WHEN** a real upstream event precedes response.created on the admitted stream
- **THEN** the row records both times independently of queue time and time to first model token

#### Scenario: A stream ends without reaching a phase
- **WHEN** a stream only produces keepalives or synthesized failures
- **THEN** the first upstream event and response creation columns stay null

#### Scenario: A later attempt succeeds
- **WHEN** the request is retried and a different attempt reaches a phase
- **THEN** that attempt records its own elapsed time without carrying earlier phase measurements forward
