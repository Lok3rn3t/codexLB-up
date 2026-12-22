## Why

An interrupted Responses stream depends on cancellation-safe cleanup.
The bridge tests infer leaked callbacks from a Python version check.
On CPython 3.14.10 the cancelled shield removes both callbacks. The clean
v1.27.10 checkout fails two tests because they expect callbacks to remain.

## What Changes

- Measure callback retention on the active event loop independently of
  the checker.
- Keep a real shield cancellation test and an unconditional failing example
  with an abandoned callback on a pending release.
- Keep the production lifecycle, scheduling and accounting invariants.

## Capabilities

### Modified Capabilities

- `deterministic-proxy-simulation` checks cancellation cleanup across
  interpreters with different shield implementations.

## Impact

Only the proxy lifecycle test harness and its specification change. The
proxy, packaged code, dependencies and operator settings remain unchanged.
