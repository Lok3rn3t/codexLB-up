## Why

The bridge bypasses a whole Responses request whenever it includes an inline image. This prevents a pasted screenshot in recent or historical input from reusing an existing session.

## What Changes

- Admit bounded inline PNG and JPEG input through the ordinary bridge routing policy.
- Preserve the existing transport pin and bypass when any image has an unsupported shape or the request exceeds the current WebSocket budget.

## Capabilities

### New Capabilities

### Modified Capabilities

- `responses-api-compat` gains bounded inline image admission on the HTTP responses bridge.

## Impact

HTTP Responses bridge selection changes for qualifying requests.
