# Design

## Context

Deferred keyed account-health writes can re-anchor relative reset hints at settlement time and extend or resurrect the upstream hold.

## Goals / Non-Goals

Correct the documented defect while retaining existing ownership, policy, and settlement boundaries.

## Decisions

Freeze valid numeric and message-only reset hints at event receipt before lock waits. Preserve settlement-before-health ordering. Bound hints with the existing horizon and cap the local fallback cooldown at a valid frozen reset.

## Risks / Trade-offs

A 3600-second reset received at T and applied at T+600 still expires at T+3600. Elapsed or invalid hints use the existing metadata-free fallback; a future deadline cannot be extended by accumulated fallback backoff.

## Migration Plan

No database migration. Ship through the 1.27.2 release train after current-head CI and review gates pass.
