## Decisions

Validate the provider's image usage as it enters the shared translator. Accept non-negative whole numbers, including integral floats such as 7.0. Never convert a boolean or truncate a fraction to manufacture a count. Treat a bad field as missing so existing partial usage and reservation policies still apply.

For example, a provider reporting a negative input count and 13 output tokens supplies only 13 known output tokens. A limited batch accounts for them and stops before requesting the next image. A malformed optional cached count does not invalidate complete input and output counts.
