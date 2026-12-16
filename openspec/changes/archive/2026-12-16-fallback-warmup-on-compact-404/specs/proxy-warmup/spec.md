## ADDED Requirements

### Requirement: Warmup fallback for missing compact capability

When an upstream compact warmup returns HTTP 404, the proxy SHALL recheck local dispatch policy and, if allowed, attempt plain Responses warmup once on the same account and route. The proxy SHALL treat the fallback as successful only after an explicit completed event and SHALL record only observed usage.

#### Scenario: An upstream accepts plain Responses after rejecting compact warmup

- **GIVEN** a compact warmup returns HTTP 404
- **WHEN** a plain Responses request on the same account yields a completed terminal
- **THEN** the warmup SHALL report success and preserve any observed usage

#### Scenario: The plain Responses stream ends without completion

- **GIVEN** the proxy started a plain Responses warmup after a compact 404
- **WHEN** the upstream stream ends without a completed terminal
- **THEN** the warmup SHALL report failure
- **AND** the proxy SHALL release the unfinished stream

#### Scenario: A personal reserve changes before the fallback

- **GIVEN** an account could send a compact probe and the provider returned HTTP 404
- **WHEN** a newly configured reserve blocks the next dispatch
- **THEN** the proxy MUST suppress the plain Responses request and report the local reason
- **AND** the refusal MUST NOT count as a provider failure
