## ADDED Requirements

### Requirement: Fork installation examples

Published quick starts SHALL distinguish the fork's distribution name from
the shared `codex-lb` command. Docker, Python, Nix and Helm examples for new
installations MUST select the fork. Documented migrations from upstream MAY
name an older upstream source explicitly.

#### Scenario: Installing from the published guides

- **WHEN** an operator chooses a quick start
- **THEN** its image, package, source or chart belongs to Lok3rn3t/codexLB-up
- **AND** an existing operator can find the upgrade and backup instructions
