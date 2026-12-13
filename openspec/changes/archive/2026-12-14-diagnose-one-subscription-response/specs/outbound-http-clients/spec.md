## ADDED Requirements

### Requirement: Bound diagnostic Responses traffic

The direct and routed HTTP clients SHALL enforce opt-in per-event and aggregate stream byte limits for account diagnostics and skip diagnostic error response bodies. They SHALL record HTTP status only upon receipt of upstream headers. Existing requests without diagnostic limits MUST retain their existing error handling and streaming budgets.

#### Scenario: Upstream sends an oversized stream
- **WHEN** multiple valid frames exceed the diagnostic stream budget
- **THEN** consumption ends with a limit error and the connection is released

#### Scenario: No HTTP response
- **WHEN** a transport fails before headers are received
- **THEN** the diagnostic reports no observed HTTP status
