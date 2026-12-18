## Why

The release workflow copies a handwritten upgrade guide over the generated release notes. Readers lose the pull request links, author credits and first contributions that GitHub would otherwise display. Co-authors of a maintainer's follow-up commit can also be absent from GitHub's pull request list.

## What Changes

- Keep upgrade instructions first and include GitHub's pull request and first-contribution credits for the selected tag range.
- Link registered co-authors to their released commits without exposing email addresses.
- Skip conflicting GitHub user IDs and warn if GitHub supplies local pull request links in an unrecognized format.
- Reuse the release workflow's tag selection and installation commands.

## Impact

Only the GitHub release body and renderer warnings change. The release triggers, permissions, package versions and publication order stay the same.
