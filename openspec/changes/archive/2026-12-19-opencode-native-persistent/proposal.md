# Enable OpenCode's native Persistent mode in the client example

## Why

The custom provider sends the disabled effort but misses the OpenCode
session instructions. The guide also says OpenCode cannot set a deadline.
OpenCode 2.6.4 adds those instructions when the provider is `openai` and
the selected variant is `persistent`.

## What Changes

Use separate Astra entries for ordinary and Persistent work. Keep Max as a
variant. Document how to isolate saved credentials, switch profiles, verify
the active variant and display reasoning summaries.

## Capabilities

### Modified Capabilities

- `user-documentation` covers the published configuration, guide and example checks.

## Impact

The downloadable example reroutes the built-in OpenAI provider. The guide
shows how to keep a direct OpenAI login separate. The change leaves the
proxy, existing installations and release artifacts untouched.
