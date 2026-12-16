## Context

This fork already scans input and reserves envelope headroom before bridge admission. Its direct WebSocket path handles inline images within the current frame budget.

## Decisions

Extend the bridge gate to accept syntactically valid inline PNG and JPEG data when every image part fits the per-image decoded-size limit and the whole request fits the existing frame budget. Keep current socket and IPC limits.

The gate checks the image envelope after strict base64 decoding. A PNG signature by itself or a JPEG cut off during a scan takes the raw path, even in an earlier turn. Pixel decoding, full chunk validation and checksum verification stay outside the bridge admission path.

## Attribution

Adapted from [@SantaDiegoKairos's Soju06/codex-lb#2534](https://github.com/Soju06/codex-lb/pull/2534) and [@Frozen811's integration in Frozen811/codex-lb@66873657](https://github.com/Frozen811/codex-lb/commit/66873657).
