## ADDED Requirements

### Requirement: Sliding idle windows have stable stagger slots

The warm-up scheduler SHALL use stable UTC cycle slots for an unused primary window whose reset follows the observation time. It MUST preserve fixed-window anchoring and the original reset metadata, avoid duplicate prestarts in a rolling window, and exclude observed long-only accounts from the short-window roster. Each refresh slice MUST read only the selected account's usage.

#### Scenario: An unused five-hour window moves during polling

- **WHEN** multiple eligible accounts report a reset five hours after every poll
- **THEN** each account has a reachable slot and repeated polls in the same slot cannot send duplicate requests
