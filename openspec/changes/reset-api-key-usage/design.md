## Context

The administrative API already supports explicit usage resets. The settings table owns key management controls and uses the existing write permission.

## Decisions

- Submit the existing PATCH operation once per selected key. Process requests serially to bound concurrency and avoid competing SQLite writes.
- Keep failed keys selected and show their names and errors. Refresh usage queries after the batch completes.
- Use the existing confirmation dialog and identify every affected key before execution.
- Freeze the original IDs when opening the dialog. Show eligible keys from the live inventory and recheck them on confirmation. If the last refresh changes the list, let the operator review it before proceeding. Losing access stops further dispatch without cancelling an already submitted reset.

## Attribution

The dashboard proposal comes from [kostazol in Soju06/codex-lb#2492](https://github.com/Soju06/codex-lb/issues/2492). The individual and bulk controls were implemented in [Frozen811/codex-lb at cf0455a1](https://github.com/Frozen811/codex-lb/commit/cf0455a1) by Frozen811. The per-key retry feedback follows [664c8b98](https://github.com/Frozen811/codex-lb/commit/664c8b98) by Olivia Jackson.
