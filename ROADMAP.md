# codexLB-up roadmap

## 1.28.0 · Continue a Codex thread after a quota limit

Start from [1.27.13](https://github.com/Lok3rn3t/codexLB-up/releases/tag/v1.27.13).
The target is a complete second turn on another eligible account when the
client supplies verifiable history. A partial request must never silently
start a new conversation.

### Recovery

- [x] Reproduce the owner-unavailable 502 with an actual Codex client, a simulated provider and two accounts. Compare native WebSocket, direct HTTP and HTTP fallback through the session bridge.
- [x] Verify the prior conversation before moving a turn. Preserve the model, API key scope, developer instructions, user input and previous answer.
- [x] Accept supported Codex developer messages and `all_turns` metadata without relaxing checks for unknown state, changed history or account-owned files.
- [x] Carry completed calls and results in order exactly once. Reject ambiguous tool histories and prevent repeated actions.
- [x] Report HTTP 429 with `usage_limit_reached` and a verified reset time when all eligible accounts are out of quota.
- [x] Check reused connections before dispatch. If both accounts reject a turn live, return the first usable reset across WebSocket, direct HTTP and the HTTP session bridge.
- [x] Stop repeated reconnects when safe recovery is impossible. Give the client a useful next step.
- [x] Stop waiting when the session owner is outside the key's fixed account scope. Keep recovery waits for temporary saturation.

### API key policies

- [x] [#85](https://github.com/Lok3rn3t/codexLB-up/pull/85) lets a key follow confirmed quota resets from one assigned account. Each rule follows its own window.
- [x] [#86](https://github.com/Lok3rn3t/codexLB-up/pull/86) lets an authorized operator record a selected key's conversations. [#87](https://github.com/Lok3rn3t/codexLB-up/pull/87) verifies that existing keys stay opted out and the migration preserves the reset policy.

### Verification and release

- [x] Review [upstream commits](https://github.com/Soju06/codex-lb/commits/main/), [pull requests](https://github.com/Soju06/codex-lb/pulls) and [issues](https://github.com/Soju06/codex-lb/issues), including [#1707](https://github.com/Soju06/codex-lb/issues/1707), [#2875](https://github.com/Soju06/codex-lb/pull/2875), [#2885](https://github.com/Soju06/codex-lb/issues/2885) and [#2888](https://github.com/Soju06/codex-lb/pull/2888).
- [x] [#89](https://github.com/Lok3rn3t/codexLB-up/pull/89) refreshes compatible backend, dashboard and native dependencies. Check lockfiles, container build inputs and advisories.
- [x] [#90](https://github.com/Lok3rn3t/codexLB-up/pull/90) keeps a fast SSE consumer from falling behind buffered bursts. Adapted from [upstream #2896](https://github.com/Soju06/codex-lb/pull/2896).
- [x] Run focused regressions and repeat the client scenarios with conversation recording disabled. Check both a healthy alternative and an exhausted pool.
- [x] Validate OpenSpec and document [quota recovery](docs/routing.md#codex-quota-recovery). Check SQLite and PostgreSQL upgrades, rollback and repeat upgrades.
- [ ] Review the release artifacts and upgrade notes.
- [ ] Review the pull requests, resolve findings and merge after CI passes.
- [ ] Publish stable 1.28.0 and verify the tag, packages and container images.

The [routing guide](docs/routing.md#codex-quota-recovery) describes supported
recovery paths. [GitHub releases](https://github.com/Lok3rn3t/codexLB-up/releases)
record completed publications.
