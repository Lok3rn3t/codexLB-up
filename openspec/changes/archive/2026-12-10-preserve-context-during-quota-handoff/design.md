# Design

## Context

See [proposal.md](proposal.md). The fork already records durable continuity and can replay verified history in several bridge paths. Raw HTTP dispatch additionally pins payloads carrying response-owned bookkeeping, which can conflict with excluding a quota-rejected account.

## Goals / Non-Goals

**Goals:** Make a complete retained conversation portable at a pre-visible quota rejection; prevent loss of anchors for incomplete tool continuations; preserve existing settlement and policy boundaries.

**Non-Goals:** Inventing missing history, decrypting opaque compaction, transferring stored file ownership, replaying after visible output, or treating all session data as interchangeable.

## Decisions

- Adapt upstream #2069's conservative transcript projection and shared proof. Existing replay validation must approve the projected request before dispatch ownership is released. Do not adopt #2700's permissive replay of unknown inline state and ciphertext.
- Reuse the existing account-neutral projection for response item identifiers and reasoning bookkeeping. Retained assistant output followed by a fresh follow-up is required. The shared compact-history proof uses the same implementation.
- Recognize the documented host automation heartbeat grammar narrowly; malformed or unresolved tool-result shapes remain nonportable.
- Adapt upstream #2768's classifier: output-only arrays remain deltas; canonical normalized user text is measured as text, not serialized JSON.
- Keep quotas, retry budgets, reservation settlement, account selection, and user policy in their existing owners. No new persistent conversation store is introduced.

## Risks / Trade-offs

- A request with only opaque compaction cannot prove portable context and remains owner-bound. The client must resend complete usable history or wait for the owner; the proxy must not silently reset the conversation.
- More historical input can cost more tokens than a stored anchor. Projection occurs only after a quota rejection and uses the existing request budget.
- HTTP and direct WebSocket surfaces have different replay state machines. This change adds raw HTTP handoff and fixes bridge classification; existing direct WebSocket safeguards remain authoritative.

## Migration Plan

No schema migration or new configuration. Ship in 1.27.2-rc.1 and verify with two staging accounts: one quota-rejected, one available. Test both complete history and a tool-output-only continuation. Roll back to 1.27.1 if staging exposes a new context or settlement regression.
