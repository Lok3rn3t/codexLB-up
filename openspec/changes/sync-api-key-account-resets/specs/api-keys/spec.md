## ADDED Requirements

### Requirement: Optional synchronization of API-key counters with assigned account resets

The API-key create and update contracts SHALL expose `syncAccountLimitResets`, defaulting to false. The dashboard SHALL offer the checkbox when exactly one account is explicitly selected. Enabling the policy MUST require exactly one assigned account. A change to zero or multiple assignments MUST disable the policy unless an explicit invalid enable request is rejected. Enabling the policy or changing the assigned account MUST preserve current usage and establish a new observation boundary.

For an opted-in key, a confirmed account quota reset in persisted standard usage observations MUST reset the counters for local rules of the same duration (5h, weekly/7d, monthly, or daily if reported). A confirmed reset MUST use successive same-duration observations and evidence of a new window, including early upstream quota restoration. A reset MUST advance the applicable counter window to the reported deadline when the key is still in an older window. Duplicate, older, missing, or jitter-only observations MUST NOT clear counters again. Other keys and windows MUST retain their existing counters. Existing independent timer resets and explicit manual reset actions MUST remain available.

#### Scenario: An account quota rolls while a scoped key is exhausted

- **GIVEN** a key assigned to one account with synchronization enabled and a consumed 5h rule
- **WHEN** a new 5h account quota window is confirmed
- **THEN** the key's old 5h counter resets and its next reset deadline follows the confirmed account window
- **AND** its weekly rule retains its current usage

#### Scenario: Repeated observation after reset

- **GIVEN** a key has already reset for a confirmed provider window
- **WHEN** usage in the new key window is followed by a duplicate or older observation
- **THEN** that usage is retained

#### Scenario: Invalid scope

- **WHEN** an operator explicitly enables synchronization with zero or multiple assigned accounts
- **THEN** the management API rejects the request
- **AND** clearing the scope without requesting synchronization disables the policy

#### Scenario: Existing keys and other accounts

- **GIVEN** a key has synchronization disabled or is assigned to a different account
- **WHEN** the account quota resets
- **THEN** the key's local counters retain their existing reset behavior
