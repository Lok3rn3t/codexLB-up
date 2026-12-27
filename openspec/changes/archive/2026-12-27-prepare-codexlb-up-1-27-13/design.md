# Design

## Context

The fork has different request ownership, TLS and release tooling from upstream. Changes need local regression checks against 1.27.12.

## Goals / Non-Goals

Fix reproducible local failure cases and refresh locked dependencies. Keep quota checks, routing permissions, database major versions and native transport contracts intact.

## Decisions

- Separate eligible catalog fetchers from the set of accounts that retain a recent snapshot. Honor snapshot expiry when all accounts are unavailable.
- Classify an admission rejection at its origin, before dispatch. Keep replay eligibility separate.
- Preserve the most recent upstream model before normalizing public failure envelopes. Use the effective request model as a fallback only for the public contract. Retain existing native framing and error handling.
- Watch a direct WebSocket's reader during admission. A pre-created replay owns the gate, so dispatch it before resuming the single prepared turn. Reuse the prepared reservation and settle it on cancellation. Keep the existing eligibility and account checks.
- Order migration backups by timestamp and sequence and preserve the backup returned to the caller.
- Keep compatible dependency ranges and verify generated Python, frontend and native locks.

## Risks / Trade-offs

Catalog evidence can expire while all accounts remain limited. A retained model entry never authorizes routing. The version commit does not replace deployment checks.
