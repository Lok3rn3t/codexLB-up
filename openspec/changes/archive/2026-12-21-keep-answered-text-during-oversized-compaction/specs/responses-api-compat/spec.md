## ADDED Requirements

### Requirement: Retain text from answered oversized image messages during compaction

When a historical user message alone exceeds the compact input budget and has a subsequent assistant reply, the service MUST try to retain that message's text in place by replacing only direct inline image parts with explicit omission notices before selecting compact history. The result MUST respect the wire budget, order, state anchors, tool pairs and replay checks. Normal generation, unanswered messages, state anchors and individually fitting messages MUST remain unchanged.

#### Scenario: A full history arrives with a terminal compaction trigger

- **WHEN** Codex sends a conversation with earlier text, an answered user message containing oversized inline images and a final `compaction_trigger`
- **AND** the history fits once those inline image parts are replaced
- **THEN** the compact request retains the surrounding conversation and the text in the image message in order
- **AND** it carries one omission notice per replaced image and a single terminal trigger

#### Scenario: The latest image is still awaiting a response

- **WHEN** the last user message before compaction contains an oversized image without a later assistant reply
- **THEN** the service preserves the existing required-item budget check
- **AND** it returns `responses_compact_input_too_large` if that required input cannot fit

#### Scenario: Non-image content and fitting images stay intact

- **WHEN** an oversized answered message also contains literal text with a data URL, a file reference or a remote image
- **THEN** the compact transformation leaves these parts unchanged
- **AND** an individually fitting message in the same history keeps its inline images
