# Proposal

## Why

A pre-visible quota rejection can exclude an account while leaving a complete local conversation pinned to that same dispatch owner. Separately, the HTTP bridge can misclassify tool-output deltas as complete history and discard the anchor they require. Both paths can interrupt a conversation during account exhaustion.

## What Changes

- Recover an unanchored, self-contained full resend after a pre-visible rate-limit or quota rejection by projecting only known response bookkeeping and retaining the conversation transcript and request controls.
- Clear only dispatch ownership after replay-safety validation; retain explicit response, conversation, turn-state, file, and single-account constraints.
- Keep continuation anchors for output-only tool results and preserve the original user-text size boundary through request normalization.
- Reuse existing retry limits, account exclusion, settlement, and replay gates; add no setting.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `responses-api-compat`: Safe quota handoff for complete local transcripts and anchor retention for incomplete tool continuations.

## Impact

Replay-safety helpers, raw HTTP streaming retries, shared compact replay proof, HTTP bridge input classification, and public-route regression tests. Based on upstream #2069 (issue #2068) and #2768 (issue #2269). This does not promise that opaque compaction, stored resources, or a previous-response identifier alone can transfer between accounts. A live incident still requires the client's error and transport details for confirmation.
