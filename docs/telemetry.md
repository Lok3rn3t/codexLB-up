# Anonymous telemetry

**codexLB-up 1.27.3 disables anonymous installation and usage reporting.** The
application never starts the reporting scheduler. It sends no registration,
activation, usage snapshot or opt-out message to the collector.

This applies on first use and after an upgrade. You can leave
`CODEX_LB_TELEMETRY_ENABLED` and `CODEX_LB_TELEMETRY_ENDPOINT` unset. Neither
an old environment setting nor a saved preference can turn reporting on. The
dashboard has no consent prompt, data preview or reporting switch.

Existing database fields are left in place for compatibility. The authenticated
`/api/settings/telemetry` endpoint still accepts reads and valid updates from
older clients. Both return the same result without saving a decision or
creating an identity.

```json
{"state":"disabled","source":"default","active":false,"preview":null}
```

## What still runs

Request logs, usage accounting and cost estimates continue to work locally.
Operators can still configure Prometheus metrics and OpenTelemetry tracing.
The proxy still contacts its providers, checks [fork releases](distribution.md)
and refreshes public pricing and Codex version metadata. Those lookups are
independent of anonymous reporting. Upgrading cannot remove data that an
earlier installation already sent.

[Implementation contract](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/telemetry/spec.md)
