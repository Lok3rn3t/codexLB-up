## Why

GitHub rejects the privileged PR trigger on this public repository. The labeler never starts, including for changes from regular contributors.

## What Changes

Use the CI request event and the repository API to find open pull requests for the exact head. Keep the existing path rules and minimal permissions.

## Capabilities

### Modified Capabilities

- `contributor-labeling` covers additive PR area labels.

## Impact

Only PR automation and its tests. No application changes.
