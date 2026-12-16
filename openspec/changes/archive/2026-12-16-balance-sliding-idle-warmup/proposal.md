## Why

A moving unused-window reset can keep slot zero eligible forever. Give every opted-in short-window account a stable opportunity while retaining scoped reads and durable attempt bookkeeping. Based on Soju06/codex-lb#2814 and #1976.

## What changes

- Anchor sliding reset samples to a stable cycle and preserve fixed reset scheduling.
- Exclude observed long-only accounts, retain per-account polling and verify retry and cycle boundaries.

## Impact

- `usage-refresh-policy`
