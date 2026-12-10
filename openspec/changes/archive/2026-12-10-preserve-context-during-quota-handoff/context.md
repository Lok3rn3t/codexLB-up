# Quota handoff and context continuity

The observed code pattern excludes a quota-rejected account while retaining its dispatch payload ownership. The correction permits only a self-contained, replay-validated transcript to leave that owner. It preserves conversation messages, supported tool history, model, tools, and reasoning controls, and removes known server bookkeeping that cannot be reused across accounts.

For example, a full user/assistant history ending in a fresh user question can continue on account B after account A rejects it before output. Two tool results without their historical calls are different: the bridge retains their previous-response anchor because removing it would lose required context.

Source attribution:

- [Upstream #2069](https://github.com/Soju06/codex-lb/pull/2069), addressing [#2068](https://github.com/Soju06/codex-lb/issues/2068): conservative unanchored quota replay and shared transcript proof.
- [Upstream #2768](https://github.com/Soju06/codex-lb/pull/2768), addressing [#2269](https://github.com/Soju06/codex-lb/issues/2269): bridge anchor classification, derived upstream from Yannic Charlon's [#2277](https://github.com/Soju06/codex-lb/pull/2277).
- [#2700](https://github.com/Soju06/codex-lb/pull/2700) was reviewed but not adopted: treating unknown opaque input as portable cannot establish context preservation across accounts.

The reviewed heads are `606ec41db4b15ce829150b4049d9be625b5dca9c` for #2069 (msmahdinejad) and `e95f4da287e566d6cc8484b7a45e585c8d6607c0` for #2768 (Komzpa). These MIT-licensed changes retain the repository's existing attribution.

## Fork adaptation and verification

The fork already requires proof that a resend retains the prior output. Two upstream test expectations allowed a long string or incomplete mixed history to proceed after a dead anchor; those expectations conflict with that protection. The adapted public-route tests require HTTP 404 with no replacement dispatch for both incomplete cases. A separate case supplies the actual first response plus a fresh question and verifies successful replay. Parallel outputs, a large single output, and a short normalized string retain their anchor. All six cases pass.

The tests cover both HTTP-status and first-event quota delivery, complete and incomplete histories, malformed automation heartbeats, deterministic failover disabled, owner-bound constraints, and visible-output fences. The combined local candidate passed 2,509 ordinary proxy/bridge tests and 410 bridge/release/balancer tests, including all six adapted public input-shape cases. Test counts overlap. Hypothesis property tests remain unchanged in dedicated modules for normal CI; this Windows host blocks their native extension.

## Deployment and recovery

Use deterministic failover and at least two eligible accounts within the caller's existing account and security scope. A deliberately configured single-account policy still keeps its owner. No new setting or database migration is required.

For staging, submit a full user/assistant transcript ending in a fresh user question. Arrange for account A to return a pre-visible `usage_limit_reached` or `quota_exceeded` error and verify account B receives the conversation and completes once. Repeat with parallel tool outputs alone: their anchor must remain, and missing owner context must produce an explicit failure rather than a fresh empty conversation. A failure after visible output must not duplicate generation.

The added raw-HTTP recovery does not merge account sessions or modify the direct WebSocket replay state machine. The client must retain the full usable transcript when only account-owned references or opaque compaction would otherwise remain. Reasoning ciphertext and server item IDs can be omitted only when the existing proof certifies the retained visible history. Stored files, explicit response/conversation anchors, and turn-state ownership remain fenced. Full replay can consume more input tokens than an anchored continuation.

The user's actual client/version, transport, and error are still unconfirmed. Local synthetic regressions establish the implemented behavior; they do not prove the specific live deployment is repaired.
