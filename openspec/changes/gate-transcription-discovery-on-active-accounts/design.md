## Decisions

Use the account repository to query for an active account with no pending deletion. Scope the query by the authenticated key's account assignments when scoping is enabled. An enabled scope with zero assignments has no eligible account.

Resolve the visibility of the transcription ID in the shared OpenAI-compatible catalog builder. The builder keeps the metadata of an existing entry when the ID is visible. An account's active status describes local routing eligibility. Transcription upstream availability is evaluated when the client uploads audio.
