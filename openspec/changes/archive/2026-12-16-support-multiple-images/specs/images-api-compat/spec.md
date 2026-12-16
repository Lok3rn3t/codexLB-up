## ADDED Requirements

### Requirement: Bounded non-streaming Images batches

The public generations and edits endpoints SHALL accept non-streaming batches of up to 10 images. Each image SHALL settle independently before the next dispatch. The service MUST stop dispatching if settlement is unconfirmed or the client disconnects. A successful response SHALL return the requested results in order. Streaming SHALL accept one image.

#### Scenario: An Images client requests multiple output images

- **GIVEN** a valid non-streaming Images request for three outputs
- **WHEN** all three underlying image operations succeed
- **THEN** the service SHALL return three image results and their observed aggregate usage

#### Scenario: A later operation fails

- **GIVEN** the first operation in an image batch succeeds
- **WHEN** a later operation fails
- **THEN** the request SHALL return an error
- **AND** the completed operation's usage SHALL remain charged

#### Scenario: The client disconnects between operations

- **GIVEN** a batch with a completed operation
- **WHEN** the server detects that the client has disconnected
- **THEN** the service SHALL retain completed usage and stop dispatching images

#### Scenario: An operation is waiting for its usage update

- **WHEN** an operation has returned usage and its quota update is pending
- **THEN** the service SHALL wait for confirmation before starting another operation
- **AND** the batch SHALL stop with an error if usage cannot be confirmed

#### Scenario: The client disconnects during admission

- **GIVEN** the client disconnects while the service reserves quota for the next image
- **WHEN** per-image admission completes
- **THEN** the service SHALL release the unused reservation and skip upstream dispatch

#### Scenario: A limited key receives an image without usage

- **WHEN** a provider returns a successful image without usage for a batch reservation with applicable limits
- **THEN** the service MUST release the reservation and return HTTP 503 with `usage_settlement_failed` before the next image
- **AND** an existing provider error MUST take precedence over a missing usage report
- **AND** a single image or a key without an applicable limit retains the existing response behavior

#### Scenario: A limited batch receives an incomplete token count

- **WHEN** the provider returns a successful image with only one of the input and output token counts
- **THEN** the service MUST account for the reported usage once and return HTTP 503 with `usage_settlement_failed` before starting another image
- **AND** explicitly reported zero counts MUST count as present
- **AND** requests for one image or without applicable limits SHALL retain their existing behavior

#### Scenario: The provider reports usage on a failed or incomplete image

- **WHEN** the provider reports image token counts on a failed or incomplete operation in a batch
- **THEN** the service MUST preserve the reported usage once and return the provider error without starting another image

#### Scenario: The caller cancels during cleanup or settlement

- **WHEN** the caller cancels while the upstream stream closes or the recorded charge is pending
- **THEN** the service MUST propagate cancellation without starting another image
- **AND** a tracked writer MUST finish the original settlement without a duplicate charge

## MODIFIED Requirements

### Requirement: OpenAI-compatible image generation endpoint

The system SHALL expose `POST /v1/images/generations` and accept the OpenAI Images API request shape (`model`, `prompt`, `n`, `size`, `quality`, `background`, `output_format`, `output_compression`, `moderation`, `partial_images`, `stream`, `user`). The endpoint MUST require `model` to start with `gpt-image-` and MUST treat `gpt-image-2` as the default if unspecified; the default is the fixed constant `DEFAULT_PUBLIC_IMAGE_MODEL` in `app/core/openai/images.py` and MUST NOT be operator-configurable. The endpoint MUST NOT expose the internal "host" Responses model used to invoke the built-in `image_generation` tool.

#### Scenario: Compatible image generation request returns a JSON envelope

- **WHEN** a client sends `POST /v1/images/generations` with `model=gpt-image-2`, a non-empty `prompt`, and no `stream`
- **THEN** the service returns 200 with a JSON body of shape `{created, data: [{b64_json, revised_prompt}], usage}` containing exactly one entry

#### Scenario: Unsupported model is rejected

- **WHEN** a client sends `POST /v1/images/generations` with `model` not starting with `gpt-image-`
- **THEN** the service returns 400 with OpenAI `invalid_request_error` and `param: model`

#### Scenario: Per-model parameter rules are enforced for gpt-image-2

- **WHEN** a client sends `gpt-image-2` with `background=transparent` or `input_fidelity=low|high`, or with `size` violating the gpt-image-2 size constraints (max edge ≤ 3840 px, both edges multiples of 16, ratio ≤ 3:1, total pixels in [655_360, 8_294_400])
- **THEN** the service returns 400 with OpenAI `invalid_request_error` describing the rejected parameter

#### Scenario: Per-model parameter rules are enforced for legacy gpt-image models

- **WHEN** a client sends `gpt-image-1.5`, `gpt-image-1`, or `gpt-image-1-mini` with `size` outside `{1024x1024, 1536x1024, 1024x1536, auto}`
- **THEN** the service returns 400 with OpenAI `invalid_request_error` and `param: size`

#### Scenario: The number of requested images exceeds the limits for the response format

- **WHEN** a client sends a streaming Images request with `n > 1` or a non-streaming Images request with `n` outside 1 through 10
- **THEN** the service returns 400 with OpenAI `invalid_request_error` and `param: n`

#### Scenario: Missing model defaults to images_default_model

- **WHEN** a client sends `/v1/images/generations` or `/v1/images/edits` without `model`
- **THEN** the service uses `gpt-image-2` as the publicly-effective model for validation, request log accounting, and the internal `image_generation` tool config
- **AND** a `CODEX_LB_IMAGES_DEFAULT_MODEL` value in the environment does not change that default (startup logs the removed-setting warning once)

### Requirement: Image generation is implemented as a Responses tool adapter

The Images adapter SHALL submit one internal `/v1/responses` request per image. It MUST force one `image_generation` tool call and use the existing proxy routing, retry, and authentication pipeline. The adapter MUST NOT exchange ChatGPT credentials for an OpenAI API key.

#### Scenario: Internal Responses call uses existing routing

- **WHEN** any `/v1/images/*` request is processed
- **THEN** account selection, sticky-session affinity, API-key validation, and request budgeting use the same code paths as `/v1/responses`

#### Scenario: Multipart edits become input_image content

- **WHEN** an edit request includes `image` and optional `mask` multipart parts
- **THEN** each binary part is encoded as a `data:` URL and inserted as `input_image` content in the internal Responses input

### Requirement: Image routes participate in usage accounting and policy

Images SHALL apply API-key model allowlists and limits to the public model and log it when the upstream response ID is known. Each reservation MUST settle once from `tool_usage.image_gen` or be released if usage is absent. The internal Responses stream MUST NOT settle it. Single-image and streaming calls SHALL retain completed results and track fallback release when finalization fails. Limited batches MUST confirm each charge before continuing.

#### Scenario: API key allowed-model policy blocks gpt-image-2

- **WHEN** an API key's `allowed_models` list does not include `gpt-image-2`
- **THEN** requests to `/v1/images/generations` or `/v1/images/edits` with that model return 403 `model_not_allowed`

#### Scenario: Request log surfaces the publicly requested image model

- **WHEN** an Images request completes against the internal Responses host model
- **THEN** its request log SHALL contain the public image model

#### Scenario: Failed image-token settlement retains tracked release ownership

- **GIVEN** a single-image or streaming request owns a reservation and captures image usage
- **WHEN** tracked finalization fails or is cancelled before settling the reservation
- **THEN** the completed JSON response or SSE completion SHALL remain available
- **AND** a tracked release task SHALL retry transient release failures until success or graceful persistence drain timeout
- **AND** successful release SHALL restore the reservation exactly once without charging from the host Responses usage

#### Scenario: A batch operation receives no measured usage

- **GIVEN** an image without applicable limits succeeds without `tool_usage.image_gen`
- **WHEN** the reservation release succeeds on the initial attempt or its fallback
- **THEN** the batch SHALL accept the release as confirmed settlement
- **AND** an operation with applicable limits MUST still stop when usage is absent
