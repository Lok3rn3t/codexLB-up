## Why

The Python service, dashboard and native egress worker have new compatible
releases. Each deployment should use the same tested resolution for its
platform.

## What Changes

- Refresh supported Python, Bun and Cargo dependencies and the generated Nix files.
- Check container platforms, build tools, CI actions and chart dependencies.
- Retain existing TLS trust settings, WebSocket extensions, database layout and installation commands.

## Impact

This is a build input refresh. It adds no setting, API, database migration or
manual upgrade step.
