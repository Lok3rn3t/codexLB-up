"""Compose the GitHub release body from the checked-out tag and GitHub's PR list."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from scripts.release_versions import parse_tag, run_git

_LOGIN = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?"
_NOREPLY = re.compile(
    rf"[^<>\n]*<(?:(?P<id>[0-9]+)\+)?(?P<login>{_LOGIN})@users\.noreply\.github\.com>", re.IGNORECASE | re.ASCII
)
_AVATAR = re.compile(r"https://avatars\.githubusercontent\.com/u/([0-9]+)(?:\?[^\s#]*)?", re.IGNORECASE | re.ASCII)


def _title(value: str) -> str:
    # Treat links, mentions and Markdown in a PR title as literal text.
    title = "".join(c for c in value if c.isprintable()).strip()
    if re.search(r"[@<>`\[\]\\*_~|#&]|://|www\.", title, re.IGNORECASE):
        return "`" + title.replace("`", "'") + "`"
    return title


def _pull_requests(generated: str, url: str) -> list[str]:
    """Accept only GitHub's author and first-contribution entries for this repository."""
    link = rf"(?ai:{re.escape(url)}/pull/)([1-9][0-9]*)"
    change = re.compile(rf"[*-] (.+) by @({_LOGIN}(?:\[bot\])?) in {link}")
    first = re.compile(rf"[*-] @({_LOGIN}) made their first contribution in {link}")
    entries: dict[str, tuple[str, str]] = {}
    newcomers: dict[str, str] = {}
    for line in generated.split("\n"):
        if match := change.fullmatch(line.rstrip()):
            title, login, number = match.groups()
            entries[number] = (login, _title(title))
        elif match := first.fullmatch(line.rstrip()):
            login, number = match.groups()
            if number in entries and entries[number][0].lower() == login.lower():
                newcomers[login.lower()] = f"* @{login} made their first contribution in {url}/pull/{number}"

    sections = []
    if entries:
        changes = [f"* {title} by @{login} in {url}/pull/{number}" for number, (login, title) in entries.items()]
        sections.append("## What's Changed\n" + "\n".join(changes))
    elif re.search(link + r"\b", generated):
        print("::warning::GitHub returned pull request links but no recognizable change entries.")
    if newcomers:
        sections.append("## New Contributors\n" + "\n".join(newcomers.values()))
    return sections


def _coauthors(root: Path, url: str, revision: str) -> list[str]:
    registered = json.loads((root / ".all-contributorsrc").read_text(encoding="utf-8"))["contributors"]
    identities: dict[str, tuple[str, str | None]] = {}
    for contributor in registered:
        login = contributor["login"]
        if re.fullmatch(_LOGIN, login):
            avatar = _AVATAR.fullmatch(contributor.get("avatar_url") or "")
            identities[login.lower()] = (login, avatar[1] if avatar else None)
    # Ask Git for trailers only. Names, subjects and arbitrary body text must stay out of the notes.
    fmt = "%H%x00%(trailers:key=Co-authored-by,valueonly,separator=%x00)"
    history = run_git(root, "log", f"--format={fmt}", revision, "--").stdout
    commits: dict[str, list[str]] = {}
    conflicting_ids = False
    for line in history.split("\n"):
        sha, *trailers = line.split("\0")
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            continue
        for trailer in trailers:
            match = _NOREPLY.fullmatch(trailer)
            if not match or not (identity := identities.get(match["login"].lower())):
                continue
            login, user_id = identity
            # Legacy noreply addresses and some registry entries lack an ID.
            if match["id"] and user_id and match["id"] != user_id:
                conflicting_ids = True
                continue
            links = commits.setdefault(login, [])
            link = f"[{sha[:8]}]({url}/commit/{sha})"
            if link not in links:
                links.append(link)
    if conflicting_ids:
        print("::warning::Skipped co-author credits with conflicting GitHub user IDs.")
    return [f"* @{name} in {', '.join(links)}" for name, links in commits.items()]


def compose(root: Path, repository: str, tag: str, previous: str, generated: str) -> str:
    parse_tag(tag)
    if previous:
        parse_tag(previous)
    url = f"https://github.com/{repository}"
    guide = root / ".github" / "release-notes" / f"{tag}.md"
    authored = guide.read_text(encoding="utf-8").rstrip() if guide.is_file() else ""
    parts = [authored] if authored else []
    parts.extend(_pull_requests(generated, url))
    credits = _coauthors(root, url, f"{previous}..{tag}" if previous else tag)
    if credits:
        parts.append("## Co-authors\n" + "\n".join(credits))
    if previous:
        comparison = f"{url}/compare/{previous}...{tag}"
        if comparison not in authored:
            parts.append(f"**Full Changelog**: {comparison}")
    return "\n\n".join(parts) + "\n"


def main() -> None:
    root = Path.cwd()
    body = compose(
        root,
        os.environ["GITHUB_REPOSITORY"],
        os.environ["RELEASE_TAG"],
        os.environ.get("PREV_TAG", ""),
        (root / "github_release_notes.md").read_text(encoding="utf-8"),
    )
    (root / "release_notes.md").write_text(body, encoding="utf-8")


if __name__ == "__main__":
    main()
