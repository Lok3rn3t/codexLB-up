# Proposal

## Why

Source-routed Responses can drop collaboration namespace tools even though a model advertises multi-agent support.

## What Changes

Derive namespace support from a nonblank string multi_agent_version in the existing catalog capability function. Preserve explicit capabilities and keep filtering unrelated unsupported hosted tools.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `responses-api-compat`: Declared multi-agent source capability.

## Impact

Focused backend correction and public-path regression tests. No schema migration or new setting. Adapted from [Soju06/codex-lb#2724](https://github.com/Soju06/codex-lb/pull/2724) by bhanusupraja, reviewed head fec483b34fa21fb40c4ad4be51b87d6a49f943de. Partial coverage of upstream issue #2499.
