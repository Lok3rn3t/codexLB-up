## Why

Some OpenAI SDK clients retrieve a model before using it. A visible model currently returns 404 on the detail route. Operators also cannot opt a key into a Codex shell-command model hidden by the general API flag.

## What Changes

- Use the public model list projection for exact retrieval, including namespaced source IDs, context-window overrides and tier metadata.
- Return a uniform model_not_found error for unknown or inaccessible IDs. Release reservations on all outcomes.
- Offer shell-command models for explicit selection in API key restrictions and label their limited visibility. Keep unrestricted API catalogs and automated-job choices unchanged.

## Impact

Model catalog, dashboard model picker, key policy, API documentation and route tests. Visibility cannot grant an account a new model entitlement.

## References

- [Soju06/codex-lb#2810](https://github.com/Soju06/codex-lb/pull/2810)
- [Soju06/codex-lb#2806](https://github.com/Soju06/codex-lb/pull/2806)
