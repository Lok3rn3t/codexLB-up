## Context

The baseline is 1.27.13. A proxy can keep a response ID on a long-lived socket while Codex sends the entire conversation over HTTP. A later quota limit can strand that socket. Simply dropping the ID on a delta would lose context.

## Goals / Non-Goals

Move only a proven portable request within its original scope and output budget. Do not migrate account-bound files, guess missing messages, call tools, store new full transcripts or use the diagnostic archive.

## Decisions

- Validate the original history before removing server-owned bookkeeping. Reuse the native Lite validator and existing ownership checks.
- Keep the account eligibility set separate from the narrower dispatch set. A pool error requires positive evidence for the original owner and every relevant alternative.
- Inspect client behavior for actual retry termination. Preserve transient recovery and the existing SDK contract.
- Keep model selection, key reservations, account exclusions, prewarm handling and post-output failure rules intact.
- Keep explicit account scope separate from transient availability. A hard owner outside that scope cannot recover during the same selection loop.
- Bind live refusals to the attempted turn. Preserve the upstream deadline on each account, report the earliest usable account to the client and check idle sockets before dispatch.
- For native requests, use a status-bearing WebSocket error before response creation. Codex can retry a `response.failed` event as an interrupted stream even when that event carries quota metadata.

## Risks / Trade-offs

Unknown future message shapes may require the original account. A replica without evidence cannot reconstruct a turn. Test incomplete and edited history, explicit owners, closed connections, mixed quotas, multiple windows and a disabled failover policy.
