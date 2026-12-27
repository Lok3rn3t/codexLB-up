# Proposal

## Why

Recording full upstream turns can fill a data volume even when request-log retention is on. Operators need to reclaim space from existing archive files and control how much history stays on each replica.

## What Changes

- Add a configurable 14-day default and an optional size limit to the conversation archive card with a preview and explicit confirmation.
- Sweep each local archive in the background even when recording is paused. Include a standalone dry run for installations that cannot start.
- Keep recording, database retention, session recovery and archived-file cleanup independent.

## Capabilities

### New Capabilities

### Modified Capabilities

- `data-retention` covers the archive policy, safe file selection, preview and execution.

## Impact

Two nullable dashboard columns, the settings API, archive viewer, local scheduler, dashboard and operator guide. Existing archives are subject to the new default. Document backup and opt-out before rollout. No new environment variables or dependencies are required.
