## MODIFIED Requirements

### Requirement: Single-container upgrade instructions

The distribution SHALL document a single-container upgrade that preserves the
existing mounts, environment, published ports, and networks. The instructions
SHALL require a consistent backup of existing data and the encryption key before
cutover, explain that normal startup may update the existing database schema,
and provide rollback using the old image and pre-upgrade backup. An operator
prohibiting schema changes SHALL be able to keep startup migrations disabled;
the instructions SHALL explain that incompatible schemas then prevent startup.

#### Scenario: Existing Docker deployment switches distributions

- **GIVEN** an operator runs the original beta.9 image through `docker run`
- **WHEN** the operator follows the upgrade instructions
- **THEN** only the application image is replaced and the previous configuration and persistent data are retained
- **AND** a backup made before schema updates is available for rollback
- **AND** no PostgreSQL major-version conversion is required or started

#### Scenario: Upgrade an installation with existing API keys to 1.28.0

- **GIVEN** a 1.27.13 installation with configured key limits and an existing global recording policy
- **WHEN** the operator reads the 1.28.0 maintenance steps before switching images
- **THEN** the guide identifies both migrations, the default-off key policies and the preserved global setting
- **AND** it explains how to verify counters and recording scope after restart and how to restore the matching backup
- **AND** it distinguishes file retention from recording and the short-lived proofs used for quota recovery
