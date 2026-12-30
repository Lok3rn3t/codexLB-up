## ADDED Requirements

### Requirement: Area classification uses trusted CI metadata

The labeler SHALL run from the default branch for requested pull request CI runs. It SHALL read only repository metadata and trusted configuration. It MUST limit labels to open pull requests with a matching head repository, branch and SHA.

#### Scenario: Fork has no embedded PR reference

- **WHEN** a CI request from a fork has no embedded pull request list
- **THEN** an open pull request with the same head repository, ref and commit receives path labels

#### Scenario: Late CI request

- **WHEN** the branch advanced, the pull request closed or the fork was deleted
- **THEN** the delayed event adds no labels
