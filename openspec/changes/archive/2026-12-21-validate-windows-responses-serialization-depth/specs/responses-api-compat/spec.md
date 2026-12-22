## ADDED Requirements

### Requirement: Validate Responses passthrough depth against the Windows serializer budget

On Windows, the proxy MUST reject a passthrough field deeper than 90 JSON containers during request validation. It MUST return the existing invalid-request error with the offending field name before dispatch. The Linux budget MUST remain 200 containers.

#### Scenario: A nested Codex tool definition exceeds the Windows limit

- **WHEN** a Windows proxy receives a native or compatible Responses request with a tool definition nested beyond 90 containers
- **THEN** the request fails with HTTP 400 and `error.param = "tools"` before upstream dispatch

#### Scenario: The local boundary is serializable

- **WHEN** a request supplies supported input, messages, tools or a schema at the platform depth limit
- **THEN** validation and serialization can complete without a serializer depth error
