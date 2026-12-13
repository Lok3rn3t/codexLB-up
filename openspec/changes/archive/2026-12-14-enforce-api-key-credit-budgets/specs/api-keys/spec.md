## ADDED Requirements

### Requirement: API key credit budgets enforce published text rates

An applicable credits rule MUST reserve and settle in units of one hundred-millionth of a credit. Its public maximum MUST remain in whole credits. Admission MUST use the bounded request estimate. Settlement MUST use metered input, cached input and output once and release any unused reservation. A missing rate MUST fail closed only for keys requiring the rate.

#### Scenario: A Fast request exhausts the local budget
- **GIVEN** a one-credit daily limit and a Fast GPT-6.3 Astra request
- **WHEN** the provider reports 100,000 uncached input tokens and 100 output tokens
- **THEN** the charge is 40.2 local credits and the next request is denied until reset

#### Scenario: A partial credit remains visible
- **WHEN** a key has consumed 0.625 of a one-credit limit
- **THEN** the original integer fields remain compatible and the API also returns exact decimal strings for usage and remaining credits
- **AND** the dashboard and Codex quota status use the precise values

#### Scenario: An aborted request releases its estimate
- **WHEN** a reserved request fails before upstream dispatch
- **THEN** the estimate is released once and the key can reuse its remaining budget

#### Scenario: Metered history survives a rule change
- **WHEN** an operator adds a credit limit without resetting usage
- **THEN** the current window includes successful, failed and incomplete requests with both input and output counts at the applicable local rate
- **AND** it excludes warmups, partial reports and requests made with other keys

#### Scenario: Conversion protects existing credit counters
- **WHEN** the database contains a reserved or settling credit item or a counter outside the conversion range
- **THEN** the migration stops before changing any counter
- **AND** replay after a successful upgrade leaves converted values unchanged

### Requirement: Aggregate upstream windows reflect elapsed resets

The usage response MUST normalize expired upstream windows with one observation time before pooling credit windows. It MUST preserve the separate pool percentages and section visibility controls.

#### Scenario: The last observed reset has passed
- **WHEN** every reported upstream window reset is in the past
- **THEN** the usage endpoint does not report the stale consumption with an expired deadline
