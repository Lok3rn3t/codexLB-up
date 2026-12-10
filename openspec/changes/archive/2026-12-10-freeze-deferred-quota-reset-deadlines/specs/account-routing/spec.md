## ADDED Requirements

### Requirement: Deferred quota penalties preserve the observed reset deadline

An account-health penalty deferred until API-key reservation settlement SHALL retain its rejection-time deadline. Valid absolute reset metadata SHALL take precedence; relative metadata and message-only retry durations SHALL be frozen before asynchronous processing. Settlement ordering SHALL remain unchanged.

#### Scenario: Settlement cannot extend a relative reset

- **GIVEN** a rejection received at T with a reset duration of 3600 seconds
- **WHEN** its reservation settles at T+600
- **THEN** health applies the T+3600 deadline and does not restart the duration
- **AND** no account-health write occurs before confirmed settlement or fallback release

#### Scenario: Message-only duration uses receipt time

- **WHEN** a deferred rejection contains a valid retry duration only in its message
- **THEN** the duration is converted to an absolute deadline at receipt time
- **AND** settlement does not parse the same duration again

### Requirement: Deferred reset hints remain bounded at application time

Frozen reset hints SHALL use the existing finite positive reset horizon. Fractional relative deadlines SHALL round up, with clamping at the receipt-time horizon. An elapsed frozen deadline SHALL use the existing metadata-free cooldown. A valid future frozen deadline SHALL cap the marking replica's fallback cooldown.

#### Scenario: Invalid and elapsed hints cannot resurrect a long hold

- **WHEN** reset metadata is malformed, non-finite, boolean, nonpositive, beyond the accepted horizon, or already elapsed at application
- **THEN** it does not become a new long relative hold at settlement
- **AND** the existing metadata-free fallback applies when no usable hint remains

#### Scenario: Accumulated backoff respects a valid reset

- **GIVEN** repeated errors would produce a fallback cooldown beyond a valid frozen reset
- **WHEN** the deferred health penalty is applied
- **THEN** the local cooldown ends no later than that reset
