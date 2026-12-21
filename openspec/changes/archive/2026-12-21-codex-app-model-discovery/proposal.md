# Configure model discovery for the Codex app

## Why

The Codex quick start omits the native catalog URL and disables sign-in.
Readers who copy it into the app can miss models available from their proxy.

## What Changes

Show the signed-in loopback configuration in the client guide, both quick
starts and the downloadable example. Distinguish it from the protected
proxy configuration and explain how to merge existing TOML tables. Use
lowercase `openai` in the traffic and WebSocket examples as well.

## Capabilities

### Modified Capabilities

- `user-documentation` covers the Codex configuration and authentication choices.

## Impact

Only client examples and their checks change. Proxy authentication, account
routing, release versions and the model catalog stay unchanged.
