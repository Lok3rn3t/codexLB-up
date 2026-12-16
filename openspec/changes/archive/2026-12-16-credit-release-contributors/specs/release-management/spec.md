## ADDED Requirements

### Requirement: Release notes credit the contributors to the published version

GitHub release notes MUST preserve handwritten upgrade instructions and include the pull request authors and first contributions reported by GitHub for the selected release range. The workflow MUST credit registered co-authors identified by GitHub noreply addresses in commit trailers from that range. It MUST NOT publish trailer names, email addresses or executable input from pull request titles.

#### Scenario: A maintainer writes a custom upgrade guide

- **WHEN** GitHub supplies pull request and first-contribution entries for a release with a handwritten guide
- **THEN** the guide appears first, followed by contributor credits and the installation commands
- **AND** an existing link to the same comparison is not repeated

#### Scenario: A maintainer incorporates a contributor's work

- **WHEN** a released commit identifies a registered contributor in a Co-authored-by trailer
- **THEN** the notes link the contributor's public GitHub login to the commit
- **AND** a repeated trailer on the same commit produces only one credit
- **AND** unreleased branches and commits already included in the previous tag supply no credits

#### Scenario: A co-author's numeric GitHub ID conflicts with the registered login

- **WHEN** a noreply address and the registered GitHub avatar URL identify different numeric user IDs for the same login
- **THEN** the renderer MUST skip that trailer and issue a fixed warning containing no trailer content
- **AND** it MUST accept a registered login when either numeric ID is unavailable

#### Scenario: GitHub changes the generated pull request format

- **WHEN** generated notes contain pull request links for this repository but no recognized change entries
- **THEN** the renderer MUST issue a fixed warning containing no generated text
- **AND** it MUST recognize this repository's links regardless of letter case

#### Scenario: Generated notes have no handwritten introduction

- **WHEN** a release has no handwritten notes
- **THEN** GitHub's pull request entries and first contributions still appear
- **AND** the release retains a single installation section

#### Scenario: GitHub cannot generate the pull request list

- **WHEN** the notes API fails and a handwritten guide exists
- **THEN** the workflow warns the maintainer and keeps the guide and locally verifiable co-author credits

#### Scenario: An older release is rebuilt

- **WHEN** the selected tag predates the notes renderer
- **THEN** the workflow MUST retain the tag's original handwritten or generated notes
- **AND** a non-release tag MUST NOT become the comparison boundary
