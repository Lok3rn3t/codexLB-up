## MODIFIED Requirements

### Requirement: Responses input images bypass the HTTP bridge

The service MUST apply normal HTTP responses bridge routing to a Responses request whose input images are valid inline PNG or JPEG data URLs of at most 5,000,000 decoded bytes each and whose payload fits the existing WebSocket request budget. If any input image is unsupported, malformed, or over budget, the service MUST bypass the bridge for that request and apply the existing upstream transport policy. The service MUST reject unsupported uploaded-image references before routing. Image generation requests, explicit HTTP routing and compact requests SHALL retain their existing handling.

#### Scenario: An inline screenshot can use the enabled bridge

- **GIVEN** bridge routing is enabled for a Responses request
- **WHEN** all inline images have valid base64, the matching PNG or JPEG signature, and fit both byte budgets
- **THEN** the ordinary bridge selection policy SHALL apply

#### Scenario: Nested input_image bypasses bridge

- **GIVEN** a Responses request contains an unsupported image part nested in a message or tool result
- **WHEN** the proxy routes the request
- **THEN** the proxy SHALL bypass the bridge for that request

#### Scenario: Image bypass does not disable future text bridge use

- **GIVEN** an image-bearing request bypasses the bridge
- **WHEN** a later text-only request arrives
- **THEN** the later request SHALL remain eligible for bridge routing

#### Scenario: Image bypass does not pin the upstream transport

- **GIVEN** a request with an image bypasses the bridge
- **WHEN** the service chooses an upstream transport
- **THEN** the existing upstream transport policy SHALL decide the transport
