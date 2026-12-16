## ADDED Requirements

### Requirement: Account reserve and expiry data survive upgrades

Accounts SHALL retain their existing identity and credentials on upgrade. A manually set subscription end date MUST be nullable. Both standard-window reserve percentages MUST default to zero. Downgrade SHALL remove the new fields without deleting accounts.

#### Scenario: An operator upgrades an existing account

- **WHEN** the account is migrated without a configured policy
- **THEN** it has no subscription date and its routing behavior remains unchanged
