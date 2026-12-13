## Why

A credit limit admits requests without reserving or charging anything. Aggregate usage can report an expired reset. Operators need enforceable budgets and current usage without conflating local credits with an upstream subscription.

## What Changes

- Track fractions using fixed-point accounting and preserve whole-credit public limits.
- Use published token rates, bounded admission, cached input and idempotent settlement. Reject unsupported credit pricing without changing ordinary keys.
- Rebuild eligible history from usage records. Normalize expired upstream windows at a single observation time.
- Provide upgrade, downgrade and compatibility checks for existing limits.

## Impact

Existing credit limits start enforcing. The credit migration requires quiescent writers. Token and USD limits retain their own units and pricing.

## References

- [Soju06/codex-lb#2778](https://github.com/Soju06/codex-lb/pull/2778)
- [Soju06/codex-lb#2775](https://github.com/Soju06/codex-lb/pull/2775)
