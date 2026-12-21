# Upstream review for 1.27.10

Reviewed the [upstream history through 8dcf256](https://github.com/Soju06/codex-lb/commits/8dcf2562b73164029c8f59fd15b13c0aedc0b606/), pull requests and issues on 2026-12-21.

## Changes used here

- [PR 2854 by Kyrales](https://github.com/Soju06/codex-lb/pull/2854) covers the aiohttp HTTP-to-WSS path in a proxy-only network. The loopback CONNECT test checks that the tunnel request carries neither the origin bearer nor the account ID. WebSocket proxy tests clear both environment name variants before setting values on case-insensitive systems.
- [Issue 1950](https://github.com/Soju06/codex-lb/issues/1950) and [PR 2846 by kundan121](https://github.com/Soju06/codex-lb/pull/2846) describe hosted screenshots that compaction must preserve. The fork recognizes inline screenshots in both frame guards and the compact input and wire checks. No screenshot placeholders are synthesized.
- [PR 2820 by Komzpa](https://github.com/Soju06/codex-lb/pull/2820) explains why clearing an invalid response can strand a valid turn token. The companion change preserves only registered, scoped local aliases for the same active account. It does not expand owner discovery to closed sessions without a registered alias.
- The upload header comes from the [official Codex client](https://github.com/openai/codex/blob/57b32ed83238b3c8fdad56b4049dc4e7534ce341/codex-rs/codex-api/src/endpoint/responses_websocket.rs#L911-L916). It lets the client choose HTTP before a generating frame is sent. An ordinary in-band 400 after upload ends the turn.

## Scope limits

- The fork already covers interrupted submit cleanup ([PR 2853](https://github.com/Soju06/codex-lb/pull/2853), local commit `70a8814`) and verified completed-output trimming ([PR 2819](https://github.com/Soju06/codex-lb/pull/2819), local commit `25a088d`).
- [PR 2732](https://github.com/Soju06/codex-lb/pull/2732) uses a larger bridge frame budget. The observed 15 MiB upstream ceiling still applies here. HTTP negotiation preserves the existing guard.
- [PR 2855](https://github.com/Soju06/codex-lb/pull/2855), [PR 2825](https://github.com/Soju06/codex-lb/pull/2825) and [PR 2700](https://github.com/Soju06/codex-lb/pull/2700) discuss additional recovery paths. A size error alone gives no evidence that encrypted history, file handles or tool outputs are portable. Those paths need separate ownership and replay tests.

## Client observations

With a loopback provider and synthetic credentials, Codex 0.179.0 and
0.179.0-alpha.5.1 both sent 14,680,064 bytes over WebSocket at the advertised
limit and switched to HTTP one byte above it. A 17,653,174-byte WebSocket
fixture reproduced a terminal size error on a stub without the header. With
the header the same turn completed in one HTTP upload. The wire lengths differ
because the two transports have different envelopes. Remote v2 compaction can
still trim its input under its own rules. A genuine HTTP 413 is a separate
failure, and retrying an unchanged request cannot reduce its size.

On the local proxy with simulated upstream services, suppressing the header
sent the entire 17,653,174-byte frame into the historical image reduction
path. With the header, both builds sent one HTTP request and all three PNG
data URLs arrived intact. Small requests used WebSocket. These checks used
isolated Codex profiles and did not exercise a production upstream.
