# Preserve answered screenshot turns during remote compaction

## Why

A large inline screenshot can exceed the entire compact input budget by itself.
The tail selector stops at this message and can discard earlier questions and
answers even when all conversation text fits. A two-turn Codex 0.179.0
session reproduced this during WebSocket fallback to HTTP.

## What Changes

- Preserve text around individually oversized, answered user image messages.
- Keep ordinary inference, required state and unanswered images intact.
- Exercise compact serialization and the native Responses route.

## Capabilities

### Modified Capabilities

- `responses-api-compat` covers compact history selection.

## Impact

This affects upstream compact input only. It adds no settings or storage.
