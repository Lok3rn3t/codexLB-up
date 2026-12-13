## ADDED Requirements

### Requirement: Local bridge retry refusals reach native Codex clients

The bridge MUST mark submission cooldown and rejected stale-anchor generation claims as local refusals before dispatch. This MUST NOT grant replay permission. If propagated, a native Codex client MUST receive HTTP 503 with `upstream_request_timeout` and `Retry-After` before headers, or one terminal `response.failed` with the same code and retry delay after headers. The bridge MUST NOT dispatch the refused submission.

#### Scenario: Another turn advances the captured generation

- **GIVEN** a verified stale-anchor replay whose captured generation cannot be claimed
- **WHEN** the dispatch check refuses that replay before headers
- **THEN** the client receives 503 and the retry delay
- **AND** the rejected replay is neither queued nor sent

#### Scenario: The circuit suppresses a continuation after headers

- **GIVEN** an already committed stream and a continuation ineligible for raw HTTP replay
- **WHEN** the submission gate refuses the continuation during cooldown
- **THEN** the client receives a single terminal error and retry hint
- **AND** the proxy sends no raw HTTP replay

#### Scenario: A fresh turn can still use the HTTP fallback

- **GIVEN** a cooldown refusal with independent proof that the turn qualifies for a raw HTTP fallback
- **WHEN** the bridge handles the refusal before returning any events
- **THEN** ordinary fallback eligibility is unchanged
