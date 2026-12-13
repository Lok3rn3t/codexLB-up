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

## Request history by source

A model name can appear on several routes. To compare two routes, pass repeated `upstream` values to the request log and options endpoints. For example, `upstream=src_a&upstream=src_b` matches both external sources, even if their current display names are identical. The pool sentinel `subscription_pool` covers every row without a model source, including failures before account selection. A removed source keeps its historical ID. Operators need `ops:write` for source options and filters.

Choices ignore their own selection so a second upstream remains selectable. Other facets keep the filter, including the existing self-independent API key facet. The source choices apply any supplied status filter, while the status choices remain independent of their own filter. The same tier constraints apply to both. Demand rollups omit source IDs, so filtered totals use visible request rows and a cache key that includes the normalized source set.
