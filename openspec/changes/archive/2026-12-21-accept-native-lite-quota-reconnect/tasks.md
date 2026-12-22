## 1. Compatibility

- [x] 1.1 Reproduce the reconnect loop with the official app-server and two synthetic accounts.
- [x] 1.2 Cover prewarm, quota, full retransmission, and owner-bound or mismatched inputs.
- [x] 1.3 Preserve the delta on its owner and handle a verified fresh reconnect without reattaching the spent anchor.

## 2. Verification

- [x] 2.1 Check that the real client completes over WebSocket without redundant reconnects or HTTP fallback.
- [x] 2.2 Update documentation, synchronize the requirement and verify regressions and quality checks.
