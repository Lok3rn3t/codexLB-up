## ADDED Requirements

### Requirement: Select and identify upstreams in request history

The dashboard SHALL offer an upstream multi-select for operations administrators when external sources are present or selected. It SHALL persist repeated upstream IDs, preserve independent tier and status filters, reset pagination on selection and clear the upstream on reset. Users without operations permission MUST NOT see source inventory or send a hidden upstream restriction.

#### Scenario: Distinguish shared model names
- **WHEN** retained requests include external sources sharing a model slug
- **THEN** operators can select one or more sources and the subscription pool using stable IDs
- **AND** external rows show their source label in place of an unassigned account, with the exact ID available in details

#### Scenario: Follow an old bookmark
- **WHEN** the selected upstream is missing from current choices
- **THEN** the operator can remove the stale selection
- **AND** an unauthorized viewer opening that URL loses the hidden filter without sending it
