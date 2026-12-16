# deployment-updates Specification

## Purpose

Define how an administrator reviews, installs and rolls back a release through
a separate operator, including recovery after interruption and limits on local
storage.

## Requirements

### Requirement: Explicitly managed installations
The dashboard SHALL preserve manual release access without a configured updater.
The application MUST NOT start a privileged updater, install packages or obtain
deployment credentials by default. Managed changes MUST require an authenticated
administrator with security permissions, the existing step-up policy, and a
separately authenticated operator-controlled service. Browser requests MUST NOT
select arbitrary commands, paths, package sources, container names or endpoints.

#### Scenario: No updater is configured
- **WHEN** an operator opens Updates on an unmanaged deployment
- **THEN** current and latest stable versions, the release link and setup guidance are available
- **AND** installation, policy changes, rollback and cleanup are unavailable

#### Scenario: Unauthorized write
- **WHEN** an anonymous, guest or insufficiently privileged caller attempts a managed action
- **THEN** the action is denied before contacting the operator service

### Requirement: Version selection and scheduling
The operator SHALL be able to refresh release information, choose stable or beta,
review release notes, explicitly confirm a target and optionally enable automatic
installation immediately or at a daily UTC time. Stable SHALL be the default.
Automatic installation MUST default off. The updater MUST limit new installations
to a newer matching release from this fork and reject stale confirmations.

#### Scenario: Target changed
- **WHEN** the selected release no longer matches the confirmed version
- **THEN** no installation starts and a fresh selection is required

#### Scenario: Maintenance time
- **WHEN** a scheduled check is due and an eligible release exists
- **THEN** one installation attempt can run in that window
- **AND** a restart or simultaneous manual action cannot start a duplicate

### Requirement: Independent deployment operator
The updater SHALL serialize deployment changes outside the application, keep
a durable journal and retain up to 50 finished jobs. It MUST support a fixed
choice of Docker Compose, standalone Docker, local Portainer Compose, Python
or uv under systemd, or Helm. An interrupted operation with uncertain effects
MUST block destructive work until the operator verifies and reconciles it.

#### Scenario: Restart during replacement
- **WHEN** the updater starts with an unfinished job
- **THEN** it records the interruption and rejects deployment and cleanup commands
- **AND** a host acknowledgement requires a matching ready version and disables automatic installation

### Requirement: Recoverable replacement
The updater MUST verify the candidate, quiesce writers, create a checked
recovery point for data and running version, and verify readiness and version
before reopening traffic. A failed deployment MUST preserve recovery material
and attempt recovery when safe. Successful manual rollback MUST disable
automatic installation.

#### Scenario: Failure after migration
- **WHEN** the replacement fails health or version verification
- **THEN** the updater attempts recovery using the pre-operation backup and previous deployment
- **AND** it records failure, reports recovery status and skips automatic cleanup

#### Scenario: Manual rollback
- **WHEN** an administrator confirms a retained recovery point and acknowledges possible data loss
- **THEN** rollback creates a safety backup before restoring the matched data and software
- **AND** the dashboard displays the verified result after reconnecting

### Requirement: Bounded local retention
Operators SHALL be able to view managed storage and history, request cleanup
and enable automatic cleanup after successful replacement. Defaults SHALL
keep one previous version and three backups with a seven-day age limit.
Allowed ranges SHALL be 0–10 versions, 1–100 backups and 1–365 days.
Missing, expired or retired material MUST NOT be offered for rollback.

#### Scenario: Clean up after a successful change
- **WHEN** a verified replacement has completed and automatic cleanup is enabled
- **THEN** expired or excess unprotected local materials are reclaimed within the configured limits
- **AND** remaining usable recovery points and storage usage reflect the result

#### Scenario: No previous versions
- **WHEN** the operator requests zero retained previous versions
- **THEN** no unprotected old software is kept for rollback after cleanup
- **AND** independent backup limits and in-progress recovery protections still apply

### Requirement: Safe cleanup
Cleanup MUST protect current, active and recovery-critical resources. It SHALL
remove only operator-owned local artifacts. It MUST NOT prune globally,
delete shared volumes or remove remote releases. A cleanup failure MUST
remain visible without changing the result of a verified replacement.

#### Scenario: Damaged recovery material
- **WHEN** the newest backup is corrupt or its software is unavailable
- **THEN** cleanup stops before removing any older working pair

#### Scenario: Retrying a partial cleanup
- **WHEN** cleanup stops after releasing only some of its selected resources
- **THEN** the updater remembers the pending removals and can finish them on retry
