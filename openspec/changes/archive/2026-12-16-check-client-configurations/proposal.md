# Check client configurations and isolate proxy credentials

## Why

The downloadable Codex configuration selected a different base model from
the quick start. It also enabled OpenAI sign-in even for a local proxy
without authentication. This can send an unrelated saved credential to the
proxy. The OpenCode example already has a consistency test. The other
client examples need equivalent checks.

## What Changes

Use one ordinary Codex provider in the README, the guide and the download.
Keep the optional named profile separate. Document how to select a trusted
catalog and supply a proxy key. Check model IDs, context windows and the
Responses transport in the other client examples.

## Capabilities

### Modified Capabilities

- `user-documentation` covers the authentication and transport in the published examples.

## Impact

Documentation, example files and regression tests only. Existing client
installations and proxy authentication rules stay unchanged.
