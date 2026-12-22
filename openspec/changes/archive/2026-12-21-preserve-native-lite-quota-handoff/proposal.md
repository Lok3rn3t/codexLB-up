# Preserve a complete native Codex Lite turn on early quota rejection

## Why

A real Codex 0.179.0 client sent a complete conversation over direct HTTP.
The proxy required a new client request after an early quota rejection. Its
replay check could not classify the client's namespaced declarations,
initial developer instructions, reasoning context and turn identifiers.

## What Changes

Recognize a complete, unanchored native Lite transcript for the existing
pre-output quota handoff. Validate the setup separately, then run the
ordinary retained-output and account-ownership checks. Preserve the wire
declarations, all instruction messages and eligible conversation content.

## Capabilities

### Modified Capabilities

- `responses-api-compat` covers the native direct HTTP handoff.

## Impact

There is no new retry budget, account selector, stored context or setting.
The generic replay rules for other transports and error types stay intact.
