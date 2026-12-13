## ADDED Requirements

### Requirement: PostgreSQL upgrade helper updates preserve supported platforms

The opt-in Compose PostgreSQL upgrade service MUST pin the selected PostgreSQL major by a verified image index digest. An image refresh MUST preserve the supported Linux amd64 and arm64 targets and keep the existing database volume layout intact.

#### Scenario: Refresh the optional PostgreSQL upgrade image
- **WHEN** a patch release refreshes the opt-in upgrade helper
- **THEN** the pinned index resolves to both Linux architectures and the ordinary PostgreSQL service continues using its existing major and data volume
