## 1. Observe the failure

- [x] 1.1 Compare direct WebSocket, HTTP and session-aware fallback on 1.27.13 with disposable accounts.
- [x] 1.2 Add regression tests for the original native route, quota selection and terminal error behavior.

## 2. Implement recovery

- [x] 2.1 Preserve verified Lite history and completed tool results on owner loss.
- [x] 2.2 Recognize validated modern Codex metadata and reject nonportable or incomplete state.
- [x] 2.3 Return a structured 429 and upstream reset for confirmed pool exhaustion, including pinned requests.
- [x] 2.4 Stop repeated unsuccessful native reconnects while preserving a complete retry.
- [x] 2.5 End a hard owner wait when the explicit account scope excludes that owner.

## 3. Verify and document

- [x] 3.1 Run route, ownership, settlement, tool, WebSocket and negative regressions.
- [x] 3.2 Repeat the loopback cases with the Codex client and simulated quota limits.
- [x] 3.3 Update the routing guide and OpenSpec context, validate and archive.
