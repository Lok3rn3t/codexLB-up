## Why

The fork checks the original project's release feed, can transmit usage data to its collector, and lacks an offline GPT-6.3 Astra entry. Recent upstream fixes also address unnecessary archive writes and an incorrect cooldown after HTTP bridge reload.

## What Changes

- Use the fork's stable releases for version checks and disable the external anonymous telemetry integration.
- Include the matching public Codex catalog and prices for GPT-6.3 Astra.
- Normalize parallel tool calls only on established Responses-Lite requests, including replay across an upgrade.
- Preserve absent retry cooldowns and avoid redundant archive permission changes.

## Impact

The dashboard no longer prompts for telemetry consent. The legacy endpoints are inert. Existing accounts, preferences, local metrics and request history remain intact.
