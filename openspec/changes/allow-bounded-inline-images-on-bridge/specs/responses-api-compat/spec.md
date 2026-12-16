## MODIFIED Requirements

### Requirement: Responses input images bypass the HTTP bridge

The service MUST apply normal bridge routing only when all input images are inline PNG or JPEG data URLs with valid base64, matching image envelopes, at most 5,000,000 decoded bytes each and a request within the WebSocket budget. Other image input MUST bypass the bridge under the existing transport policy. Unsupported uploaded references MUST be rejected before routing. Image generation, explicit HTTP routing and compact requests SHALL retain their existing handling.

#### Scenario: An inline screenshot can use the enabled bridge

- **GIVEN** bridge routing is enabled for a Responses request
- **WHEN** all inline images meet the envelope and byte limits, including the exact decoded size limit
- **THEN** the ordinary bridge selection policy SHALL apply

#### Scenario: An incomplete image occurs among valid images

- **WHEN** any declared PNG lacks its signature, a leading IHDR with nonzero dimensions, IDAT or a final IEND, or any declared JPEG lacks its opening signature, scan marker or final end marker
- **THEN** the entire request MUST take the raw path without decoding pixels
- **AND** upstream validation MUST retain responsibility for the image contents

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
