## ADDED Requirements

### Requirement: Complete local conversations can leave a quota-rejected dispatch owner

With deterministic failover enabled, an unanchored full resend rejected for rate-limit or quota before visible output SHALL be eligible for another account after replay-safety validation. Projection SHALL remove only known response-owned bookkeeping while retaining prior assistant output, fresh follow-up input, model, reasoning controls, tools, and neutral metadata. The failed account SHALL remain excluded.

#### Scenario: Early quota rejection recovers on another account

- **GIVEN** account A rejects a self-contained user/assistant transcript with fresh user input before output is visible
- **WHEN** the rejection arrives as HTTP status or the first failure event and account B is eligible
- **THEN** B receives the retained conversation and neutral request controls
- **AND** response-owned reasoning ciphertext and server item identifiers are not sent as portable references
- **AND** the request can complete without returning to A

### Requirement: Quota handoff never weakens hard context ownership

Quota handoff SHALL retain explicit previous-response and conversation anchors, turn-state and file owners, single-account policy, and visible-output retry boundaries. Incomplete history, unsupported opaque state, or replay validation failure SHALL preserve the original failure rather than silently discard required context. Disabling deterministic failover SHALL prevent the new handoff for both HTTP and event-based quota errors.

#### Scenario: Missing context cannot be invented

- **WHEN** a request contains only a delta, orphan tool outputs, a compacted opaque context, or an account-owned reference
- **THEN** the new handoff does not dispatch a context-stripped request to another account

#### Scenario: A partial response is not replayed

- **WHEN** output is already visible before quota failure
- **THEN** the proxy surfaces the failure without a duplicate cross-account generation

#### Scenario: Disabled failover preserves equivalent error handling

- **WHEN** deterministic failover is disabled and a quota rejection arrives by status or the first stream event
- **THEN** the proxy does not project and dispatch the request on a replacement account

### Requirement: Tool-output deltas retain their bridge continuation anchor

The HTTP bridge SHALL NOT classify output-only tool input as a full resend based on item count or serialized size. Normalization of a single user string SHALL preserve its original text-length classification at the 4096-character boundary. Mixed-history requests SHALL retain their existing replay validation.

#### Scenario: Parallel results depend on the prior response

- **WHEN** two tool outputs or one large tool output arrive with a previous-response anchor
- **THEN** the forwarded request retains the anchor needed to resolve their calls

#### Scenario: Normalization cannot promote a short message into full history

- **WHEN** a 4095-character user string becomes a structured input message
- **THEN** it remains a short continuation
- **AND** a 4096-character string retains the existing full-resend classification
