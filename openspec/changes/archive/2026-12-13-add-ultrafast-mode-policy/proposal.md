## Why

Fast and Ultrafast are distinct service tiers. Operators who allow priority
traffic need a way to prevent Ultrafast usage without disabling Fast.

## What Changes

- Add an independent, default-off Prohibit Ultrafast switch under Settings → Routing.
- Persist the choice, expose it through the settings API and audit changes.
- Apply both controls after client and API-key tier selection on each supported route.

## Impact

An additive dashboard settings migration preserves existing preferences.
The proxy omits blocked tiers before route selection, reservation and logging.
Existing direct WebSockets retain their connection policy.
