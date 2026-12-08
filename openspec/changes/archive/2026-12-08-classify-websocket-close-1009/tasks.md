## Implementation

- [x] Reproduce the message-size retry failure through a proxy route.
- [x] Adapt close-1009 classification and terminal normalization from upstream.
- [x] Cover both adapter terminal kinds and preserve existing error overrides.
- [x] Synchronize the Responses compatibility requirement and context.

## Validation

- [x] Run the new route regressions and surrounding close, replay, and cleanup tests.
- [x] Run Ruff, typing, architecture, cancellation, and timing checks.
- [x] Validate the OpenSpec change and canonical specifications.
- [x] Inspect the final diff and prepare an English commit with upstream attribution.

## Verification evidence

- The new public HTTP regression failed on the baseline: close `1009` caused
  `retry_precreated`, excluded the only account, and returned HTTP 503
  `no_accounts` instead of HTTP 400 `payload_too_large`.
- All 40 new route and classifier tests passed, covering both adapter terminal
  kinds, public routes with and without a trailing slash, native Responses,
  partial output, stale retry errors, account reuse, and reservation settlement.
- All 61 neighboring cancellation, idle-loss, and replay-rejection tests passed.
- All 217 selected existing HTTP bridge and WebSocket close, replay, payload, and
  account-neutral tests passed.
- Repository-wide Ruff lint and formatting passed. Scoped `ty check` passed for
  every changed Python file. Full typing on Windows remains limited by 14
  platform diagnostics in unchanged files (Unix APIs and `uvloop`).
- Proxy architecture, cancellation safety, timing seams, and settings-tier checks
  passed. Strict change validation and all 68 canonical OpenSpec capabilities
  passed.
