## REMOVED Requirements

### Requirement: Explicitly managed installations
**Reason**: Installation and recovery move back to the deployment owner.
**Migration**: Follow the manual upgrade guide and retire the independent service when idle.

### Requirement: Version selection and scheduling
**Reason**: Installation and recovery move back to the deployment owner.
**Migration**: Follow the manual upgrade guide and retire the independent service when idle.

### Requirement: Independent deployment operator
**Reason**: Installation and recovery move back to the deployment owner.
**Migration**: Follow the manual upgrade guide and retire the independent service when idle.

### Requirement: Recoverable replacement
**Reason**: Installation and recovery move back to the deployment owner.
**Migration**: Follow the manual upgrade guide and retire the independent service when idle.

### Requirement: Bounded local retention
**Reason**: Installation and recovery move back to the deployment owner.
**Migration**: Follow the manual upgrade guide and retire the independent service when idle.

### Requirement: Safe cleanup
**Reason**: Installation and recovery move back to the deployment owner.
**Migration**: Follow the manual upgrade guide and retire the independent service when idle.

## ADDED Requirements

### Requirement: Manual release installation

The application SHALL keep the read-only stable version notification and release link. It MUST NOT expose deployment controls or load an updater credential, initiate an installation, schedule upgrades, manage deployment backups, roll back a deployment or clean up deployment artifacts. Release packages MUST NOT ship the host operator or an installation entry point.

#### Scenario: A newer release is available

- **WHEN** the dashboard learns about a newer stable release
- **THEN** users can follow the release link and update their deployment manually
- **AND** the application makes no deployment changes

#### Scenario: A legacy dashboard requests an operation

- **WHEN** a client requests an old update status, check, installation, schedule, rollback or cleanup route, including a trailing slash
- **THEN** no update endpoint handles the request and no external operator is contacted

### Requirement: Retiring an independent installation

The manual upgrade guide SHALL explain that a separately installed 1.27.7 operator remains independent of the application. It SHALL describe disabling scheduled work and safely retiring the idle service while preserving backups, credentials needed for recovery and any active ingress controls.

#### Scenario: An existing administrator upgrades

- **WHEN** the administrator has previously configured the independent service
- **THEN** the guide identifies how to prevent further installations without discarding recovery state
- **AND** the new application leaves existing deployment data, host services and retained software untouched

### Requirement: In-flight upgrade compatibility

The packaged application SHALL support the existing loopback readiness and drain checks for a release replacement already in progress. These checks MUST NOT start a scheduler, install software, contact a release registry or read operator credentials.

#### Scenario: An earlier service verifies a replacement container

- **WHEN** the legacy probe is invoked inside the replacement
- **THEN** it reports the running version only after the local health and drain checks succeed
- **AND** malformed, oversized or incomplete responses fail closed
