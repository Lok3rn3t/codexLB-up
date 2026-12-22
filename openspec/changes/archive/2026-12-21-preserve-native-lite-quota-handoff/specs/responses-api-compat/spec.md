## ADDED Requirements

### Requirement: Native Lite setup survives early quota handoff on direct HTTP

A complete unanchored native Lite conversation rejected before output for rate limit or quota MUST be eligible for the existing deterministic direct HTTP handoff when its setup and retained transcript are portable. The service MUST retain declarations, instructions, eligible history and request controls. It MUST exclude the rejected account and keep the original retry budget and all hard ownership restrictions.

#### Scenario: A native client resends the full conversation

- **GIVEN** a developer tool bundle with portable declarations, consecutive initial developer text messages, a user request, retained assistant output and fresh input
- **AND** the request includes Lite reasoning context and native turn correlation metadata
- **WHEN** the first account rejects the request by HTTP status or an initial failure event
- **THEN** an eligible second account receives the same instructions, declarations, reasoning controls and conversation without response item IDs
- **AND** the client can receive one completed answer without resubmitting the turn

#### Scenario: An inline image accompanies the follow-up

- **WHEN** the validated full transcript includes inline images and the direct request is rejected before output
- **THEN** the replacement receives the images in their original message positions

#### Scenario: Completed local tools and response bookkeeping precede the answer

- **WHEN** the full transcript contains a validated completed direct tool call and its matching output before a retained answer
- **THEN** the handoff preserves the ordered call and output with their call identifier
- **AND** response-owned reasoning bookkeeping and item IDs are omitted
- **AND** an incomplete call or a tool result alone cannot establish a completed answer

#### Scenario: The setup cannot be proven portable

- **WHEN** a declaration carries a hosted reference, a nested namespace, an unsupported field or an invalid loading flag, or initial instructions or client controls are malformed
- **THEN** this extension does not authorize a replacement dispatch

#### Scenario: The request needs its owner

- **WHEN** a request contains an explicit anchor, file handle, opaque compaction, orphan output or incomplete transcript, or the stream has already delivered output
- **THEN** the new Lite check does not authorize a second account

#### Scenario: Other replay policies remain independent

- **WHEN** the client uses the SDK contract, deterministic failover is disabled or a request needs a durable prefix proof
- **THEN** the new native direct HTTP setup check does not expand replay eligibility
