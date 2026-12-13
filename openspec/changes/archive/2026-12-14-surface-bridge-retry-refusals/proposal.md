## Why

The HTTP bridge uses the public timeout code both for upstream timeouts and for two local decisions that prevent a submission. A native client can receive an empty HTTP 200 when the bridge rejects a replay or refuses a continuation during cooldown. An empty stream hides the retry delay and can make the client retry immediately.

## What Changes

- Classify cooldown and stale-anchor generation refusals at the two checks that precede dispatch.
- Keep raw HTTP replay eligibility separate from local error delivery. Preserve the existing transport-failure lifecycle for real upstream errors.

## Impact

The Responses HTTP bridge, native Codex error delivery tests and client guidance. No configuration, schema or account routing changes.

## References

- [Soju06/codex-lb#2828](https://github.com/Soju06/codex-lb/pull/2828)
