## ADDED Requirements

### Requirement: Automatically anchored full resends omit verified duplicate outputs

On an HTTP bridge or direct WebSocket full resend with a proxy-injected previous response ID, the proxy SHALL remove only leading duplicates of outputs already completed on that response. The evidence MUST belong to the selected response and the verified input prefix. Matching MUST preserve order and include the item type, identifiers and content. The original full input MUST remain available for independently eligible recovery and future prefix checks.

#### Scenario: Client supplies a completed call and new result
- **WHEN** the proxy anchors on the same completed response and the suffix starts with the exact prior function call followed by its result
- **THEN** the upstream request retains the result without repeating the call

#### Scenario: Input is new or evidence is unavailable
- **WHEN** the prior response differs, a call ID or arguments change, there is no retained proof, or trimming would leave empty input
- **THEN** the duplicate-output optimization preserves that input

#### Scenario: A retry starts another attempt
- **WHEN** an attempt is abandoned or the session anchor is retired
- **THEN** its output fingerprints cannot justify removing items from another attempt

#### Scenario: A retained message carries a file citation
- **WHEN** a reconnect repeats a completed assistant response containing an account-bound file annotation
- **THEN** the selected owner remains required and the annotated message stays in the request
