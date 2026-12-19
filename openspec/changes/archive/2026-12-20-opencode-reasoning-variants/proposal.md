# Restore explicit reasoning variants in the OpenCode example

## Why

Built-in variants can change a model's detailed summary preference to
automatic. Readers need the same summary setting when they choose an effort.

## What Changes

List the supported fixed efforts on each base model in the download and
the guide. Preserve defaults and keep the native Persistent profile separate.

## Capabilities

### Modified Capabilities

- `user-documentation` covers the selectable OpenCode reasoning efforts.

## Impact

Only the OpenCode example, documentation and regression checks change.
