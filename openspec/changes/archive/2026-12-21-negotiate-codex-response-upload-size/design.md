## Context

[Codex's Responses WebSocket](https://github.com/openai/codex/blob/57b32ed83238b3c8fdad56b4049dc4e7534ce341/codex-rs/codex-api/src/endpoint/responses_websocket.rs#L911-L916) reads a byte count in the upgrade response. Its upload queue compares the serialized UTF-8 message against that count before sending. [Its retry policy](https://github.com/openai/codex/blob/57b32ed83238b3c8fdad56b4049dc4e7534ce341/codex-rs/core/src/responses_retry.rs#L181-L201) can switch to HTTP immediately. A normal in-band invalid request error ends the turn.

## Decisions

Use the existing automatic routing threshold and the smaller server ingress limit if set. Announce it only after access checks and only when HTTP is an eligible route. Use the same admission code on both Responses paths. The client owns the transport retry. No session-wide proxy failure marker or second upstream dispatch is involved.

[Upstream issue 1950](https://github.com/Soju06/codex-lb/issues/1950) and [PR 2846](https://github.com/Soju06/codex-lb/pull/2846) distinguish hosted screenshots from ordinary tool image parts. Give actionable guidance without substituting fabricated screenshot bytes or dropping the latest user turn.

## Risks and verification

Clients may ignore the header, a reverse proxy may strip it or upstream normalization may expand a frame. Preserve the local 400 guard. Both compressed and raw HTTP overflow remain 413. Test both upgrades, denials, forced WebSocket, reserved capabilities and an ordinary native client using an isolated provider.
