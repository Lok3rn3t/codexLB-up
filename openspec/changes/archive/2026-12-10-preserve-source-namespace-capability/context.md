# Declared multi-agent source capability

Source-routed Responses can drop collaboration namespace tools even though a model advertises multi-agent support.

A source model declaring multi_agent_version v2 retains collaboration tools and matching tool choices on both public Responses routes, including trailing slashes. Blank or non-string metadata does not opt in.

## Attribution

Adapted from [Soju06/codex-lb#2724](https://github.com/Soju06/codex-lb/pull/2724) by bhanusupraja, reviewed head fec483b34fa21fb40c4ad4be51b87d6a49f943de. Partial coverage of upstream issue #2499.

The MIT-licensed upstream implementation was reviewed and adapted to this fork. Existing license notices remain. Local candidate validation included 2,509 ordinary bridge/proxy tests, a 410-test bridge/release/balancer selection, and focused public-route checks; counts overlap. Each PR must additionally pass its own current-head CI before merge.
