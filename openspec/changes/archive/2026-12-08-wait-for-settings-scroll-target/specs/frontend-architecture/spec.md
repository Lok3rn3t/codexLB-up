## ADDED Requirements

### Requirement: Settings deep links wait for committed targets

An expanded settings group MUST scroll to its deep-link target once layout queries have settled and the target has mounted. A target missing from the initial animation frame MUST still receive one scroll after mounting. Subsequent DOM updates MUST NOT trigger another scroll. Closing or unmounting the group MUST cancel pending scroll work.

#### Scenario: A target mounts after the initial frame

- **GIVEN** an expanded settings group has completed its layout queries
- **AND** its requested card has not mounted when the first animation frame runs
- **WHEN** the card is committed to the group's DOM
- **THEN** the group scrolls to that card exactly once
- **AND** later DOM updates do not trigger another scroll

#### Scenario: A group closes or unmounts before its target mounts

- **GIVEN** an expanded settings group is waiting for a deep-link target
- **WHEN** the group closes or unmounts
- **THEN** its pending scroll frame is cancelled
- **AND** subsequent DOM changes do not schedule a scroll for that group
