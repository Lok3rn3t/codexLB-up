## ADDED Requirements

### Requirement: Retrieve one visible OpenAI model by exact ID

GET /v1/models/{model_id} MUST return the same single entry as the ordinary OpenAI-compatible list for that key, even with client_version or slash-separated model names. The proxy MUST authenticate and meter retrieval like the list, release temporary reservations on every outcome and avoid contacting an inference endpoint. It MUST use a finite numeric creation timestamp when supplied, or zero otherwise.

#### Scenario: A restricted key retrieves an authorized source model
- **WHEN** an exact source model ID with slashes is visible to this key
- **THEN** retrieval returns its list item with identical metadata and no list envelope

#### Scenario: Unavailable model
- **WHEN** a model is unknown, hidden, outside the allowed source scope or excluded by the key
- **THEN** retrieval returns HTTP 404 with the same model_not_found error shape

### Requirement: Explicit opt-in for Codex shell models

The public catalog MUST offer an API-unsupported shell_command subscription model only when the key explicitly selects it. The dashboard MUST mark these entries in the key picker and omit them from automatic jobs.

#### Scenario: Restricted shell-command model
- **WHEN** an operator explicitly selects a shell-command slug for an API key
- **THEN** that key can list and retrieve the model, and an unrestricted OpenAI list still omits it
