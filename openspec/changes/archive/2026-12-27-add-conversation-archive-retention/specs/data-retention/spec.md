## ADDED Requirements

### Requirement: Dashboard controls automatic conversation archive cleanup

The settings API SHALL resolve `conversationArchiveRetentionDays` (0 through 3650, default 14) and `conversationArchiveMaxMib` (0 through 1048576, default 0) independently as dashboard integers with provenance. Zero SHALL disable the respective rule. An omitted update field MUST preserve its value, null MUST restore the default, and invalid values MUST be rejected atomically. Recording changes MUST NOT modify these limits or trigger deletion.

#### Scenario: Reject invalid limits

- **WHEN** an update includes a negative, fractional or out-of-range value
- **THEN** the server leaves both limits unchanged

### Requirement: Archive policy preview before applying changes

The dashboard SHALL allow editing the limits and require confirmation of a destructive policy change with a read-only estimate for the serving replica. Preview MUST require the existing conversations read permission. Changing either limit MUST require both dashboard write access and conversations read permission.

#### Scenario: Saving a policy

- **WHEN** a user cancels a preview
- **THEN** the policy and files remain unchanged

#### Scenario: Operator lacks archive access

- **WHEN** an operator without permission to read conversations requests a preview or a limit change
- **THEN** both operations are forbidden and unrelated dashboard edits remain available

### Requirement: Archive cleanup applies to existing files

The first scheduled pass MUST apply the effective policy to existing files.

#### Scenario: Existing installation upgrades

- **GIVEN** archive files predate the upgrade and no policy has been saved
- **WHEN** the replica sweeps its archive
- **THEN** fully elapsed buckets at least 14 days old are removed even if recording is off
- **AND** newer files survive regardless of size

#### Scenario: Operator opts out

- **WHEN** both limits are explicitly set to zero
- **THEN** subsequent ticks skip archive cleanup without a restart
- **AND** clearing only the age override restores 14 days

#### Scenario: Policy preview

- **WHEN** an administrator previews a proposed policy
- **THEN** the API returns aggregate file counts and bytes without reading bodies, deleting files or changing settings
- **AND** a guest cannot access the preview

### Requirement: Archive retention operates on complete local files

Every replica MUST check the policy once per minute while running, separately from leader-only database retention. File I/O MUST run off the request event loop.

#### Scenario: Idle replica
- **WHEN** recording is off and no requests arrive
- **THEN** the background loop still checks for eligible files

### Requirement: Safe selection of closed archive files

Only direct, regular, single-link files with a valid UTC hourly or legacy daily JSONL name, optionally gzip-compressed, SHALL be eligible. A pass MUST remove expired files first and then the oldest eligible files until within the configured stored-byte budget or no eligible files remain. The current bucket counts toward the budget but MUST be protected.

#### Scenario: Interrupted sweep
- **WHEN** a file vanishes or a deletion fails
- **THEN** later ticks and archive lookups continue
- **AND** future buckets, queued or writing files, changed files, symlinks, recovery files, nested files and unrelated data survive

#### Scenario: Size pressure during a turn

- **GIVEN** the active file alone exceeds the budget
- **WHEN** a replica without the database lease runs a pass
- **THEN** eligible closed files are removed oldest first and the active file remains
- **AND** database records and session recovery data are unchanged

#### Scenario: Offline preview

- **WHEN** the offline helper runs with a directory and limits
- **THEN** it reports the expected removal count and bytes without deleting files unless explicitly invoked with `--apply`
- **AND** repeating the same applied pass without intervening changes removes nothing
