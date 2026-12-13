## Why

A paused account can still receive response.create over an open WebSocket. An explicit rejection of an access token can be ignored when its local expiry is in the future.

## What Changes

- Check current routing availability for each new creation, including after admission waits.
- Use the same rejection rules for newly selected accounts and live connections. Keep refresh-only warnings distinct.
- Preserve in-flight responses, release unsent reservations and honor reactivation across replicas.

## Impact

A hard continuation stays with its existing owner. No new settings or stored data are required.

## References

- [Soju06/codex-lb#2634](https://github.com/Soju06/codex-lb/pull/2634)
- [Soju06/codex-lb#2117](https://github.com/Soju06/codex-lb/pull/2117)
- [Soju06/codex-lb#2815](https://github.com/Soju06/codex-lb/pull/2815)
