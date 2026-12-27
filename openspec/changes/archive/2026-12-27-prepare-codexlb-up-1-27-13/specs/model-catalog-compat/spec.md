## ADDED Requirements

### Requirement: Refresh preserves temporarily limited account mappings

The leader MUST fetch models only from active accounts. When updating the catalog it SHALL retain existing plan and account mappings for temporarily rate-limited and quota-exhausted accounts, subject to normal snapshot expiry. Catalog membership MUST NOT grant routing eligibility.

#### Scenario: Quota expires on the only account for a plan
- **WHEN** another plan is refreshed successfully
- **THEN** the limited account keeps its existing model attribution without an upstream fetch
- **AND** paused, deactivated or revoked accounts are excluded from the refresh

#### Scenario: All accounts have temporary limits
- **WHEN** no fetch is possible
- **THEN** the leader reconciles the persisted snapshot without extending its freshness
