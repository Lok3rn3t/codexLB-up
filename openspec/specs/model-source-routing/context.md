# Model Source Routing — Context

## Purpose

Capability-based routing and accounting for OpenAI-compatible model sources,
including field-preserving embeddings forwarding.

This capability keeps source selection separate from subscription-account
routing: embeddings traffic is served only by sources that declare the
embeddings capability, while Responses/chat/audio continue to use their own
capability gates. Field presence (including explicit nulls) is preserved on
embeddings forwards so compatible sources see the same payload shape the
client sent.

## Turn ownership on overlapping models

A Codex turn may carry only `x-codex-turn-state`. Routing that turn by model name alone could send a subscription conversation to an unrelated provider. On both HTTP endpoints the source selector first finds a candidate and then checks the turn and previous response under the requesting API key. An ordinary registry miss does not need these extra reads. The disabled-source check has the same ownership rule. The existing subscription path continues to enforce the account, file and compact constraints.

For example, a registered `http_turn_…` alias remains on the owner's account even if a source for that model has just been disabled. An unregistered synthetic marker grants no account preference. WebSocket connection and reuse decisions distinguish verified turn ownership from soft preferences. Reattachment resolves the turn again.
