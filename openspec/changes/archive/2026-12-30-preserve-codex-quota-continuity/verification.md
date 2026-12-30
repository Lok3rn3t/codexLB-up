# Codex quota continuity verification

## Reproduction

The reference was 1.27.13. A native client sent complete history, but a
sequence of developer instructions prevented the HTTP session bridge from
recognizing it. An exhausted owner could then yield a 502 even with a
healthy peer. When two accounts rejected a turn live, direct HTTP could
return the last account's reset. A WebSocket failure without a status
could lead to repeated reconnects and an HTTP fallback.

## Loopback checks

The Codex app-server ran with an isolated home, a local catalog and synthetic
provider traffic. The proxy used disposable API keys and accounts. Recording
was disabled. No production quota or user conversation was used.

| Case | Observed outcome |
| --- | --- |
| Three-turn conversations over direct HTTP, direct WebSocket and HTTP with a WebSocket upstream | All 12 combinations of transport, quota timing and prior tool history finished on the replacement. It received the previous answer and the new input. |
| Known exhausted pool or two live refusals in either reset order | All 18 combinations returned the earliest verified reset. Known exhaustion stopped dispatch on a reused socket. Live WebSocket rejection allowed one verified client resend without a fallback loop. |
| Missing or mismatched terminal output proof | A native client got a status 400 owner error. No unverified transfer ran on the other account. |
| Connection lost while sending an anchored turn | The dedicated transport regression exercises the failed send and preserves retryable handling. |

The integration suite also verifies tool-only terminal responses, completed
call/result order, altered input, stale or mismatched scope, capability and
file ownership, partial output, and HTTP fallback after a WebSocket rejection.
A bounded process-local proof cannot reconstruct deleted history. Switching
replicas or restarting the proxy can require the owner to become available
again.

## Upstream review

The changes adapt [full-history recovery](https://github.com/Soju06/codex-lb/pull/2875)
and [pool-wide quota reporting](https://github.com/Soju06/codex-lb/pull/2888) to this
fork's native replay checks. The separate [SSE fix](https://github.com/Lok3rn3t/codexLB-up/pull/90)
covers fast consumers of buffered event bursts.
