# Proposal

## Why

The proxy catalog includes modes that rely on task orchestration in Codex.
Selecting those names as reasoning efforts in OpenCode changes only a request
field. The picker should offer choices that work as described.

## What Changes

Keep the five fixed reasoning efforts in the OpenCode guide and download.
Use separate GPT-6.3 Astra shortcuts for Max and Persistent. Send the
Codex-compatible `disabled` value for the Persistent shortcut. Explain
the difference between this request field and client-managed continuation.
Document how to check the effective provider when multiple files are active.

## Capabilities

### Modified Capabilities

- `user-documentation` defines the OpenCode example and its model choices.

## Impact

Documentation and example tests only. No change to installed client files,
proxy behavior or native Codex configuration.
