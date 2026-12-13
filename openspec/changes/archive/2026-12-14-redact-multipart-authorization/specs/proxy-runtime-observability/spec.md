## ADDED Requirements

### Requirement: Multipart authorization credentials stay out of rendered logs

For warning and higher records, the system MUST mask an unstructured authorization value with an unknown or malformed scheme through the end of the current line. It MUST preserve subsequent lines. Quoted structured values MUST hide the complete credential within their own field. A placeholder supplied in raw input MUST NOT certify adjacent text as safe.

#### Scenario: A signed header contains multiple parameters
- **WHEN** a warning includes a Digest or AWS signature value with multiple parameters
- **THEN** text and JSON output hide every credential parameter, including values after a comma or ampersand
- **AND** the next traceback line remains visible

#### Scenario: A valid Basic header has a trailing status field
- **WHEN** a valid Basic credential is followed by a comma and a diagnostic field
- **THEN** both formatters remove the credential and retain the diagnostic field
