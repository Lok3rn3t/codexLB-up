## Why

Reusing an upstream socket can bypass a dashboard stream cap. An active Plus account with 20% weekly usage also gets zero selection weight after one ordinary token reservation. A reset later in the day can outrank the next hour.

## What Changes

- Resolve warm stream caps and fair share from a single settings read before locking the session.
- Normalize runtime pressure independently of plan credit units and prefer earlier hourly resets in reset drain.

## Impact

New and reused connections share eligibility rules. In-flight work may finish. Quota data, billing, stored routing settings and hard ownership are preserved.

## References

- [Soju06/codex-lb#2561](https://github.com/Soju06/codex-lb/pull/2561)
- [Soju06/codex-lb#2813](https://github.com/Soju06/codex-lb/pull/2813)
- [Soju06/codex-lb#2803](https://github.com/Soju06/codex-lb/pull/2803)
