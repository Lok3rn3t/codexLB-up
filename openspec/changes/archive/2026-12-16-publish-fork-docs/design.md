# Documentation design

## Context

The GitHub Pages site lives under a case-sensitive project path. Keep the original
Material theme, search, navigation, home page layout and screenshot tables.
Retain strict link validation and preserve page paths and section anchors.

## Decisions

Use GitHub's workflow deployment and restrict it to the default branch.
Pull requests only build the content. Keep deploy permissions out of the build.
Use real screenshots of the released dashboard with synthetic records.
Credit fork and upstream contributions in the existing contributor table.

## Risks and rollback

Broken links can send readers to a different binary or a different repository.
Check the rendered output under the project subdirectory, including search
and both themes. A revert and redeployment restores the preceding site.
The repository homepage should change only after a successful public deploy.
