# Design

## Context

Source-routed Responses can drop collaboration namespace tools even though a model advertises multi-agent support.

## Goals / Non-Goals

Correct the documented defect while retaining existing ownership, policy, and settlement boundaries.

## Decisions

Derive namespace support from a nonblank string multi_agent_version in the existing catalog capability function. Preserve explicit capabilities and keep filtering unrelated unsupported hosted tools.

## Risks / Trade-offs

A source model declaring multi_agent_version v2 retains collaboration tools and matching tool choices on both public Responses routes, including trailing slashes. Blank or non-string metadata does not opt in.

## Migration Plan

No database migration. Ship through the 1.27.2 release train after current-head CI and review gates pass.
