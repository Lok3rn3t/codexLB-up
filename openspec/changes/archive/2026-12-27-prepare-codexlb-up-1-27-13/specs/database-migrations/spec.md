## ADDED Requirements

### Requirement: SQLite backup rotation preserves the newest backup within a second

The system SHALL order recognized pre-migration backups by UTC timestamp and numeric sequence and MUST preserve the backup just created even when the clock moves backward.

#### Scenario: Backups collide at the rotation limit
- **WHEN** multiple backups are created within the same second with a limit of one
- **THEN** each returned path exists after its own rotation and contains the latest snapshot
