## Context

An exception escaping an ASGI body after HTTP 200 can truncate chunk framing.
Codex 0.179.0 distinguishes a decoder error from EOF before
`response.completed`. A transport failure before the first event can still
mean that the upstream received the POST.

## Decisions

- Keep the existing startup classification. Actual HTTP rejections such as
  a rate limit retain their status and safe retry hint. Ambiguous native
  transport failures keep their missing-terminal lifecycle even if they
  arrive during the initial probe.
- Catch only recognized transport failures at the external native HTTP body
  boundary. Allow the server to write the final HTTP chunk without inventing
  a terminal SSE event. Propagate cancellation and unrelated exceptions.
- Close the underlying service iterator when the normalizer stops on an
  internal failure marker. Honor service and forwarded-owner settlement.
  The internal owner protocol continues to use HTTP 200 for ownership.
- Keep SDK and source routes unchanged. Verify the native route with a real
  client on loopback and synthetic input, including an oversized turn.

## Risks and rollback

A trial that returned HTTP 502 for an ambiguous startup failure activated
both client retry loops. With request and stream retries each set to one,
Codex sent four POSTs on a persistent 502 and two on an incomplete SSE stream.
The chosen behavior avoids adding request retries for this failure. Client
recovery can still retry a generation. A network reset outside the proxy can
still break framing. Reverting the delivery change restores the old behavior.
