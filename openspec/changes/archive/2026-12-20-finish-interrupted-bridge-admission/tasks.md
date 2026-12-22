## 1. Reproduce and repair

- [x] 1.1 Reproduce a stranded admission or semaphore when account release fails.
- [x] 1.2 Finish queue detachment, rollback, admission release, probe return and session cleanup across errors and cancellation.
- [x] 1.3 Verify exact ownership, repeat cleanup, cancellation races and error precedence with deterministic regressions.

## 2. Verify and document

- [x] 2.1 Validate bridge behavior, cancellation and architecture checks, lint, typing and OpenSpec.
- [x] 2.2 Sync the admission-control spec and context, credit upstream contributors and archive the verified change.

## Verification

- The initial regression selection failed in eight cases on the original cleanup path. All 13 targeted cases now pass, including preregistration failure before queue entry.
- The expanded local bridge, WebSocket, release credit and integration selection passed 1,195 tests. A separate in-memory exercise interrupted 16 groups of 128 submissions during queue detachment and account release. All 2,048 callbacks ran once and each group returned exactly one held semaphore permit.
- Ruff, Linux-targeted ty, proxy architecture and timing checks, cancellation safety, simplicity budgets, strict MkDocs, strict change validation and all 69 canonical OpenSpec capabilities passed. Existing long requirements still emit warnings in non-strict validation.
- No live upstream account or production lease backend was exercised. The full CI matrix remains the merge gate.
