## MODIFIED Requirements

### Requirement: OAuth token exchange must use a proxy pool when active proxy bindings exist

OAuth code exchange, device-code requests and device polling MUST use the intended account's active binding if present and fail closed if its pool is unavailable. Otherwise, if any active binding exists, these calls MUST use the configured default pool or fail before connecting. With no active bindings, the dashboard routing policy governs direct egress.

#### Scenario: OAuth fails closed when bindings exist but no default pool is configured

- **GIVEN** an active binding exists and no default pool is configured
- **WHEN** OAuth enrollment or reauthentication of an unbound account is attempted
- **THEN** the operation MUST fail before contacting the provider and report the unavailable route

#### Scenario: OAuth uses default pool when bindings exist and pool is configured

- **GIVEN** an active binding exists and a default pool has a usable endpoint
- **WHEN** OAuth enrollment or reauthentication of an unbound account is attempted
- **THEN** the request MUST use the default pool's endpoint

#### Scenario: OAuth preserves direct egress when no proxy bindings exist

- **GIVEN** no active bindings exist and strict routing is disabled
- **WHEN** an OAuth request is attempted
- **THEN** the request MAY use direct egress or an environment proxy

#### Scenario: An account binding takes priority

- **GIVEN** an account has an active binding and no default pool is configured
- **WHEN** the service reauthenticates that account
- **THEN** it MUST use the bound pool and MUST NOT fall back to direct egress
