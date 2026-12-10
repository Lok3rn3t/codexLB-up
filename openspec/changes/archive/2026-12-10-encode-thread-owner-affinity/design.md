# Design

## Context

Canonical thread-selection keys begin with a line feed and cannot travel as raw owner-forward HTTP headers.

## Goals / Non-Goals

Correct the documented defect while retaining existing ownership, policy, and settlement boundaries.

## Decisions

Encode only the exact canonical thread-key shape in a dedicated padded URL-safe Base64 header. Sign the decoded key, reject conflicting or malformed metadata, and preserve existing plain-header behavior for other keys.

## Risks / Trade-offs

A canonical thread-only or process-and-thread key reaches its owner unchanged, including its leading line feed. Both key headers together, tampered signatures, or noncanonical encoding fail closed. Upgrade participating replicas together because older owners cannot interpret the new header.

## Migration Plan

No database migration. Ship through the 1.27.2 release train after current-head CI and review gates pass.
