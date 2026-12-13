## MODIFIED Requirements

### Requirement: Footer version update indicator

The dashboard footer SHALL show the running application version and SHALL display a compact update-available icon next to that version only when the runtime version API confirms a newer stable GitHub release exists.

#### Scenario: Newer release is available

- **WHEN** `GET /api/runtime/version` returns `updateAvailable: true` with a `latestVersion`
- **THEN** the footer renders an accessible update icon beside the current version
- **AND** the icon links to `https://github.com/Lok3rn3t/codexLB-up/releases/latest`
- **AND** the icon title or accessible label includes the latest version

#### Scenario: Version lookup is unavailable

- **WHEN** `GET /api/runtime/version` fails or returns no newer version
- **THEN** the footer continues showing the current version without an update indicator

## REMOVED Requirements

### Requirement: Affected Settings dialogs restore invoker focus
**Reason**: The fork no longer presents a telemetry preview. Password setup still restores focus.
**Migration**: Apply the password-specific requirement below.

## ADDED Requirements

### Requirement: Password setup restores invoker focus

The Settings `Set password` setup dialog SHALL retain its invoking button. Dismissal with Escape or Cancel SHALL restore focus to that connected button without scrolling Settings. Focus MUST NOT remain on `document.body`.

Focus restoration MUST preserve authentication, session refresh, the toast, form reset and conditional mounting. Password change, remove, verify and TOTP dialogs are outside this requirement.

#### Scenario: Password setup closes with Escape

- **GIVEN** an operator opened password setup from the `Set password` button
- **WHEN** the operator presses Escape
- **THEN** the setup dialog closes without submitting password setup
- **AND** focus returns to that exact `Set password` button without scrolling Settings
- **AND** `document.body` is not active

#### Scenario: Password setup closes explicitly

- **GIVEN** an operator opened password setup from the `Set password` button
- **WHEN** the operator activates Cancel
- **THEN** the setup dialog closes without submitting password setup
- **AND** focus returns to that exact `Set password` button without scrolling Settings
- **AND** `document.body` is not active
