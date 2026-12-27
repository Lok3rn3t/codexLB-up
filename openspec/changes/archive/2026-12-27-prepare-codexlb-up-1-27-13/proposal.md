# Proposal

## Why

A temporary quota limit can erase model attribution during refresh. A local bridge refusal can appear as an empty success. Archive retention introduces a migration, making reliable backup rotation especially relevant.

## What Changes

- Keep fresh catalog evidence for temporarily limited accounts without using those accounts to fetch models.
- Report an incompatible bridge handoff rejected before dispatch to the native client.
- Avoid pinning an unsent raw HTTP turn to an account that refused a local response-create lease.
- Preserve a queued WebSocket turn when a clean upstream close triggers an already authorized replay.
- Keep the known model in public Responses failure events so strict clients can read the error.
- Preserve the newest SQLite backup when several are created within one second.
- Refresh compatible dependencies and prepare the 1.27.13 version files with release-please.
- Regenerate the Codex version, public models and pricing with the existing upstream metadata workflow.

## Capabilities

### New Capabilities

### Modified Capabilities

- `model-catalog-compat` covers the last known models of temporarily unavailable accounts.
- `responses-api-compat` covers public failure metadata, local refusals, retry ownership and queued WebSocket turns.
- `database-migrations` covers backup ordering.

## Impact

The catalog scheduler, public stream normalizer, proxy admission and retry paths, SQLite backup utility, dependency locks and build inputs change. The archive policy and its migration have a separate change, `add-conversation-archive-retention`. No release is published by this change.
