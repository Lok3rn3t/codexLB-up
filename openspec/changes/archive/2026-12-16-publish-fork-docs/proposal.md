# Publish the fork's documentation

## Why

The project links to the upstream site, several quick starts install upstream
packages and the deploy job expects a branch that does not exist in this fork.
Readers also need to distinguish contributions to each project.

## What Changes

- Publish strict documentation builds from the fork's default branch.
- Use the fork's packages, source links and screenshots on the site and README.
- Credit the original project and fork contributors separately.
- Refresh Codex, OpenCode, OpenClaw, Hermes Agent and Python client examples.

## Capabilities

### Modified Capabilities

- `user-documentation` defines publication, attribution and the quick start.
- `deployment-installation` identifies the distributions used in examples.

## Impact

Documentation, site theme, deployment workflow, generated reference links
and contributor metadata only. No release or runtime change.
