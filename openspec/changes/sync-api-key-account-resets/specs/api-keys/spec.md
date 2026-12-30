## ADDED Requirements

### Requirement: Optional synchronization of API-key counters with assigned account resets

The API-key create and update contracts SHALL expose `syncAccountLimitResets`, defaulting to false. The dashboard SHALL offer the checkbox when exactly one account is explicitly selected. Enabling MUST require exactly one assigned account. Changing to zero or multiple assignments MUST disable synchronization, and an explicit invalid enable request MUST be rejected.

#### Scenario: Enable synchronization for a single account

- **GIVEN** an API key has exactly one assigned account
- **WHEN** the operator enables synchronization
- **THEN** the API stores the opt-in policy and the dashboard displays it as enabled

#### Scenario: Invalid scope

- **WHEN** an operator explicitly enables synchronization with zero or multiple assigned accounts
- **THEN** the management API rejects the request
- **AND** clearing the scope without requesting synchronization disables the policy

### Requirement: Matching account quota windows reset opted-in counters

A confirmed reset of the assigned account MUST reset opted-in key counters of the same duration (5h, weekly/7d, monthly, or daily if reported). Confirmation MUST use successive same-duration standard usage observations and evidence of a new window, including early upstream quota restoration. When the rule is still in an older window, its next reset MUST follow the reported account deadline.

#### Scenario: An account quota rolls while a scoped key is exhausted

- **GIVEN** a key assigned to one account with synchronization enabled and a consumed 5h rule
- **WHEN** a new 5h account quota window is confirmed
- **THEN** the key's old 5h counter resets and its next reset deadline follows the confirmed account window
- **AND** its weekly rule retains its current usage

### Requirement: Account-synchronized counter resets preserve unrelated and new usage

Enabling the policy or changing the assigned account MUST preserve current usage and establish a new observation boundary. Duplicate, older, missing, or jitter-only observations MUST NOT clear counters again. Other keys and windows MUST retain their existing counters. Existing independent timer resets and explicit manual reset actions MUST remain available.

#### Scenario: Repeated observation after reset

- **GIVEN** a key has already reset for a confirmed provider window
- **WHEN** usage in the new key window is followed by a duplicate or older observation
- **THEN** that usage is retained

#### Scenario: Existing keys and other accounts

- **GIVEN** a key has synchronization disabled or is assigned to a different account
- **WHEN** the account quota resets
- **THEN** the key's local counters retain their existing reset behavior
