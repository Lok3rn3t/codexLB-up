## ADDED Requirements

### Requirement: Inspect the provider response separately from the requested service tier

When a request specifies a service tier, the dashboard SHALL display an actual tier only from the upstream-reported value. A missing returned tier SHALL be visibly unconfirmed. Rows with neither requested nor actual tiers MAY retain a historical service label. Request details SHALL expose queue, first upstream event, response creation and first token times independently and preserve missing and zero measurements.

#### Scenario: Fast request receives default
- **WHEN** the requested tier is priority and the returned tier is default
- **THEN** the row shows default with a separate priority request label and matches the different-tier filter

#### Scenario: No confirmation
- **WHEN** the request specifies a tier but the provider omits it
- **THEN** the row shows the requested value as unconfirmed even when the local service tier equals the requested value

### Requirement: Filter complete request history by service tier confirmation

The list and filter options endpoints MUST accept an optional tierStatus of matched, different or unconfirmed. Each selection MUST require a nonblank requested tier and apply before pagination and aggregation. Comparison MUST ignore surrounding spaces and case and treat fast as priority. The dashboard MUST preserve the filter in the URL and clear it on reset.

#### Scenario: Unconfirmed results span multiple pages
- **WHEN** two visible requests lack confirmation and the client asks for a one-row page
- **THEN** the total is two, options reflect the filtered rows and a later unfiltered request has its own count

#### Scenario: No service tier was requested
- **WHEN** only a returned or legacy tier is recorded
- **THEN** the row appears without a tier filter and matches none of the explicit confirmation states
