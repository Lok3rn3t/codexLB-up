## ADDED Requirements

### Requirement: Responses upgrades advertise the automatic upload budget

Both Responses WebSocket routes MUST send one `x-codex-websocket-max-message-bytes` header on accepted Auto handshakes without a required capability. Its decimal value MUST be the automatic routing threshold capped by a smaller configured server receive limit. The header MUST preserve the turn-state response and MUST NOT depend on a client-supplied limit.

#### Scenario: A native Codex client can choose HTTP before uploading screenshots

- **WHEN** an ordinary client upgrades on `/backend-api/codex/responses` or `/v1/responses` in Auto with the default receive limit
- **THEN** the acceptance advertises 14680064 bytes alongside the generated or echoed turn state
- **AND** negotiation does not dispatch a request, select an account or register a transport failure
- **AND** an oversized full input resubmitted over HTTP can use the existing raw HTTP path with all inline image bytes intact

#### Scenario: A lower server ceiling wins

- **WHEN** the server has a WebSocket receive limit below the automatic routing threshold
- **THEN** the advertised value is the lower limit without raising the server ceiling

#### Scenario: Ineligible sessions do not receive an HTTP fallback hint

- **WHEN** the operator pins WebSocket or the handshake carries a required capability
- **THEN** the accepted upgrade omits the size hint
- **AND** authentication denials and HTTP 426 transport denials remain unchanged and omit it

### Requirement: Oversize errors identify the rejecting limit and a recovery path

Responses size errors MUST preserve the existing status, code and input parameter where applicable. An HTTP body overflow MUST identify the effective path budget and suggest a smaller input or a text-only continuation. An unslimmable WebSocket input or required compact input containing inline hosted computer screenshots MUST identify that item type and give guidance that does not require another compaction. Diagnostics MUST NOT expose the image, prompt, file handle or call identifier.

#### Scenario: The HTTP request fails before route execution

- **WHEN** raw or decoded input exceeds the budget on a Responses or Responses compact route
- **THEN** HTTP 413 reports the effective byte limit and recovery guidance without forwarding or parsing a larger body

#### Scenario: A hosted screenshot cannot fit

- **WHEN** an inline `computer_screenshot` inside a `computer_call_output` remains in oversized WebSocket input or required compact state
- **THEN** the rejection names the screenshot type without replacing the screenshot or weakening the tool pairing rules
- **AND** unrelated text-only errors do not blame screenshots
