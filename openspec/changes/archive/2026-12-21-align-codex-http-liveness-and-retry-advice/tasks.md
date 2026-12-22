## 1. Client compatibility

- [x] 1.1 Inspect the stable Codex release and main branch and reproduce both issues on loopback.
- [x] 1.2 Cover idle, disabled, terminal, disconnect and SDK behavior. Restore delayed native HTTP keepalives.
- [x] 1.3 Carry validated retry advice in generated native failures and test both sides of HTTP commitment.

## 2. Verification

- [x] 2.1 Confirm retry timing, liveness and context preservation in the real client, including oversized fallback.
- [x] 2.2 Update operator guidance, synchronize the requirements and run the regression and quality checks.
