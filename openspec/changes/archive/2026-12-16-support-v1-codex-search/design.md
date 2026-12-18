## Context

Clients resolve standalone search relative to their configured base URL. The dashboard catch-all returned a method error when a POST reached the versioned path.

## Decisions

Register both prefixes and their trailing-slash forms on the existing control handler. Hide slash aliases from generated API documentation. Route every variant through the same authentication, capability checks, selection and upstream response filtering.

## Verification

Exercise all four paths without following redirects. Check raw request bytes, repeated query parameters, media type, authorization and normalized upstream errors. A local HTTP fixture verifies the outbound path without a live subscription.
