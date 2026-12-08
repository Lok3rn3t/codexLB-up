# Wait for settings scroll targets

## Why

The dependency refresh exposed a settings deep-link race in CI: layout queries can finish before React commits the requested card. The existing single animation-frame lookup then misses the card permanently.

## What Changes

- Keep a scoped DOM observer while an expanded settings group is waiting for its deep-link target.
- Scroll once after the target is mounted and its layout queries have settled.
- Cancel pending work when the group closes, unmounts, or changes its target.
- Cover delayed mounting and cleanup with deterministic regression tests.

## Impact

- Affected spec: `frontend-architecture`.
- Affected code: `AdvancedSettingsGroup` and its tests.
- No new settings, API changes, or visual layout changes.
