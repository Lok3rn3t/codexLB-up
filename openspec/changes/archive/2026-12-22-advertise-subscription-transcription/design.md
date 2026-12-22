## Context

The subscription transcription route recognizes a fixed model ID independently of the Codex model registry. The registry describes Codex generation models.

## Decisions

Build the built-in transcription entry alongside the existing OpenAI-compatible list entries. The same builder serves single-model lookup and applies the same model visibility policy. A visible registry or Model Source entry for the same ID retains its existing metadata.

Use the existing transcription model constant and annotate the synthesized entry with `api_types: ["audio_transcriptions"]`. The built-in route is a static capability. Its account availability is evaluated when a request runs, as it is for the rest of the proxy.

## Risks / Trade-offs

Clients that use the OpenAI-compatible catalog for a chat picker can filter by `api_types`. The Codex-native catalog continues to describe Codex generation models.
