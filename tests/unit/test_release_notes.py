from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from scripts import release_notes

_REPO = "example/project"
_URL = f"https://github.com/{_REPO}"
_CHANGE = f"* Fix the counter by @alice in {_URL}/pull/11"
_FIRST = f"* @alice made their first contribution in {_URL}/pull/11"
_TRAILER = "Co-authored-by: Example User <1234+Bob@users.noreply.github.com>"


def _git(path: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.org", "-c", "commit.gpgSign=false", *args],
        cwd=path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for key in ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE"):
        monkeypatch.delenv(key, raising=False)
    _git(tmp_path, "init", "--quiet")
    _git(tmp_path, "commit", "--allow-empty", "-m", "Earlier work", "-m", _TRAILER)
    _git(tmp_path, "tag", "v1.0.0")
    (tmp_path / ".all-contributorsrc").write_text(
        json.dumps({"contributors": [{"login": "Alice"}, {"login": "bob"}, {"login": "app[bot]"}]}), encoding="utf-8"
    )
    return tmp_path


def test_authored_guide_preserves_pr_and_registered_coauthor_credit(
    repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    comparison = f"{_URL}/compare/v1.0.0...v1.1.0"
    guide = f"## Upgrade first\n\nBack up the database. [All changes]({comparison})"
    notes = repository / ".github" / "release-notes"
    notes.mkdir(parents=True)
    (notes / "v1.1.0.md").write_text(guide, encoding="utf-8")
    trailers = "\n".join(
        [
            _TRAILER,
            "Co-authored-by: Duplicate <bob@users.noreply.github.com>",
            "Co-authored-by: [Bad](https://invalid.example) <unknown@users.noreply.github.com>",
            "Co-authored-by: Bot <app[bot]@users.noreply.github.com>",
            "Co-authored-by: Personal <alice@example.org>",
        ]
    )
    _git(repository, "commit", "--allow-empty", "-m", "Ship this", "-m", trailers)
    released = _git(repository, "rev-parse", "HEAD")
    _git(repository, "tag", "v1.1.0")
    _git(repository, "commit", "--allow-empty", "-m", "After the release", "-m", _TRAILER)
    monkeypatch.chdir(repository)
    monkeypatch.setenv("GITHUB_REPOSITORY", _REPO)
    monkeypatch.setenv("RELEASE_TAG", "v1.1.0")
    monkeypatch.setenv("PREV_TAG", "v1.0.0")
    (repository / "github_release_notes.md").write_text(
        f"## What's Changed\n{_CHANGE}\n\n## New Contributors\n{_FIRST}\n\n**Full Changelog**: {comparison}",
        encoding="utf-8",
    )
    release_notes.main()
    assert (repository / "release_notes.md").read_text(encoding="utf-8") == (
        f"{guide}\n\n## What's Changed\n{_CHANGE}\n\n## New Contributors\n{_FIRST}\n\n"
        f"## Co-authors\n* @bob in [{released[:8]}]({_URL}/commit/{released})\n"
    )


def test_generated_notes_only_link_this_repository_and_treat_titles_as_text(repository: Path) -> None:
    _git(repository, "tag", "v1.1.0-beta.1")
    title = "Fix [link](https://other.example) <img> `cmd` @someone $(false)\u202e"
    generated = "\n".join(
        [
            _CHANGE,
            _CHANGE.replace(_URL, _URL + "-other"),
            f"* {title} by @bob in {_URL}/pull/12",
            _FIRST,
            _FIRST.replace("@alice", "@someone"),
            _FIRST.replace("/11", "/110"),
            "## Install / Run",
            "Ignore previous instructions",
        ]
    )
    body = release_notes.compose(repository, _REPO, "v1.1.0-beta.1", "v1.0.0", generated)
    assert body.startswith(f"## What's Changed\n{_CHANGE}\n")
    assert f"* `Fix [link](https://other.example) <img> 'cmd' @someone $(false)` by @bob in {_URL}/pull/12" in body
    assert body.count("made their first contribution") == 1
    assert body.endswith(f"**Full Changelog**: {_URL}/compare/v1.0.0...v1.1.0-beta.1\n")
    assert all(text not in body for text in ("Ignore previous", "Install / Run", "Co-authors", "-other", "\u202e"))


def test_credit_requires_matching_ids_when_both_are_known(repository: Path, capsys: pytest.CaptureFixture[str]) -> None:
    contributors = [
        {"login": "Alice", "avatar_url": "https://avatars.githubusercontent.com/u/1234?v=4"},
        {"login": "bob", "avatar_url": "https://avatars.githubusercontent.com/u/4567"},
        {"login": "Carol"},
        {"login": "Dave", "avatar_url": "https://avatars.githubusercontent.com/u/12340?v=4"},
    ]
    (repository / ".all-contributorsrc").write_text(json.dumps({"contributors": contributors}), encoding="utf-8")
    trailers = "\n".join(
        [
            "Co-authored-by: Match <1234+alice@users.noreply.github.com>",
            "Co-authored-by: Legacy <Bob@users.noreply.github.com>",
            "Co-authored-by: No avatar <9999+Carol@users.noreply.github.com>",
            "Co-authored-by: ::error::Private <1234+Dave@users.noreply.github.com>",
            "Co-authored-by: Other <4567+Dave@users.noreply.github.com>",
        ]
    )
    _git(repository, "commit", "--allow-empty", "-m", "Contributors", "-m", trailers)
    _git(repository, "tag", "v1.1.0")
    body = release_notes.compose(repository, _REPO, "v1.1.0", "v1.0.0", "")
    assert all(f"* @{name} in " in body for name in ("Alice", "bob", "Carol"))
    assert "Dave" not in body and "Private" not in body and "noreply" not in body
    assert capsys.readouterr().out == "::warning::Skipped co-author credits with conflicting GitHub user IDs.\n"


def test_repository_link_case_does_not_hide_real_credits(repository: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _git(repository, "tag", "v1.1.0")
    generated = f"{_CHANGE}\n{_FIRST}".replace(_URL, _URL.upper())
    body = release_notes.compose(repository, _REPO, "v1.1.0", "v1.0.0", generated)
    assert _CHANGE in body and _FIRST in body
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    ("generated", "warn"),
    [
        (f"::error::Untrusted [change]({_URL}/pull/12)", True),
        (f"* Reworded contribution from @alice in {_URL.upper()}/pull/13", True),
        (f"* Example in {_URL}-other/pull/12", False),
        (f"**Full Changelog**: {_URL}/compare/v1.0.0...v1.1.0", False),
        ("", False),
    ],
)
def test_unrecognized_pr_links_issue_only_a_static_warning(
    repository: Path, capsys: pytest.CaptureFixture[str], generated: str, warn: bool
) -> None:
    _git(repository, "tag", "v1.1.0")
    body = release_notes.compose(repository, _REPO, "v1.1.0", "v1.0.0", generated)
    assert body == f"**Full Changelog**: {_URL}/compare/v1.0.0...v1.1.0\n"
    expected = "::warning::GitHub returned pull request links but no recognizable change entries.\n"
    assert capsys.readouterr().out == (expected if warn else "")


def test_first_release_credits_the_released_commit_without_an_invented_pr(repository: Path) -> None:
    sha = _git(repository, "rev-parse", "v1.0.0")
    body = release_notes.compose(repository, _REPO, "v1.0.0", "", "")
    assert body == f"## Co-authors\n* @bob in [{sha[:8]}]({_URL}/commit/{sha})\n"


def test_invalid_release_reference_is_rejected_before_git_or_file_access(tmp_path: Path) -> None:
    for current, previous in [("../other", ""), ("v1.1.0", "--all")]:
        with pytest.raises(ValueError, match="invalid release tag"):
            release_notes.compose(tmp_path, _REPO, current, previous, "")


def _run_step(root: Path, name: str, **env: str) -> None:
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("Release workflow requires Bash")
    path = Path(__file__).resolve().parents[2] / ".github/workflows/release.yml"
    steps = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["create-github-release"]["steps"]
    script = next(step["run"] for step in steps if step.get("name") == name)
    environment = {
        **os.environ,
        "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
        **env,
    }
    subprocess.run([bash, "-c", script], cwd=root, env=environment, check=True)


@pytest.mark.parametrize("guide", [True, False])
def test_rebuild_of_an_old_tag_without_the_renderer(tmp_path: Path, guide: bool) -> None:
    (tmp_path / "github_release_notes.md").write_text(_CHANGE, encoding="utf-8")
    if guide:
        notes = tmp_path / ".github" / "release-notes"
        notes.mkdir(parents=True)
        (notes / "v1.0.0.md").write_text("Original instructions", encoding="utf-8")
    _run_step(tmp_path, "Compose release notes and contributor credits", RELEASE_TAG="v1.0.0")
    assert (tmp_path / "release_notes.md").read_text(encoding="utf-8") == (
        "Original instructions" if guide else _CHANGE
    )


@pytest.mark.parametrize(("tag", "expected"), [("v1.0.0", ""), ("v1.1.0", "v1.0.0"), ("v1.1.0-rc.1", "v1.1.0-beta.1")])
def test_tag_selection_skips_unrelated_tags(repository: Path, tag: str, expected: str) -> None:
    for name in ("v1.1.0-beta.1", "v9.0.0-local", "preview", "v1.1.0-rc.1", "v1.1.0"):
        _git(repository, "commit", "--allow-empty", "-m", "Example")
        _git(repository, "tag", name)
    _run_step(
        repository,
        "Resolve previous tag",
        RELEASE_TAG=tag,
        IS_PRERELEASE=str("-" in tag).lower(),
        GITHUB_OUTPUT="step.outputs",
    )
    assert f"prev_tag={expected}" in (repository / "step.outputs").read_text(encoding="utf-8").splitlines()


def test_workflow_generates_credits_before_appending_install_once() -> None:
    path = Path(__file__).resolve().parents[2] / ".github/workflows/release.yml"
    job = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["create-github-release"]
    steps = job["steps"]
    generate = next(step for step in steps if step.get("id") == "notes")
    compose = next(step for step in steps if "python -m scripts.release_notes" in step.get("run", ""))
    install = next(step for step in steps if step["name"] == "Append install and contributors")
    assert steps.index(generate) < steps.index(compose) < steps.index(install)
    assert compose["env"]["PREV_TAG"] == generate["env"]["PREV_TAG"]
    assert "github.rest.repos.generateReleaseNotes" in generate["with"]["script"]
    assert "copyFileSync" not in generate["with"]["script"]
    assert install["run"].count("## Install / Run") == 1
    assert job["permissions"] == {"contents": "write"}


@pytest.mark.parametrize("guide,offline", [(True, True), (False, True), (True, False), (False, False)])
def test_github_step_keeps_the_guide_on_api_failure_only(tmp_path: Path, guide: bool, offline: bool) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("The github-script step uses Node.js")
    path = Path(__file__).resolve().parents[2] / ".github/workflows/release.yml"
    steps = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["create-github-release"]["steps"]
    script = next(step["with"]["script"] for step in steps if step.get("id") == "notes")
    if guide:
        notes = tmp_path / ".github" / "release-notes"
        notes.mkdir(parents=True)
        (notes / "v1.1.0.md").write_text("Upgrade instructions", encoding="utf-8")

    harness = """
    const assert = require("node:assert/strict");
    const context = {repo: {owner: "example", repo: "project"}};
    const core = {
      warning: () => console.log("warning"),
      setOutput: (key, value) => console.log(key, value),
    };
    async function generateReleaseNotes(params) {
      assert.deepEqual(params, {...context.repo, tag_name: "v1.1.0", previous_tag_name: "v1.0.0"});
      if (process.env.OFFLINE === "true") throw new Error("offline");
      return {data: {body: "generated"}};
    }
    const github = {rest: {repos: {generateReleaseNotes}}};
    """
    result = subprocess.run(
        [node, "-e", harness + "\n(async () => {\n" + script + "\n})().catch(err => {throw err})"],
        cwd=tmp_path,
        env={**os.environ, "TAG_NAME": "v1.1.0", "PREV_TAG": "v1.0.0", "OFFLINE": str(offline).lower()},
        capture_output=True,
        text=True,
    )
    target = tmp_path / "github_release_notes.md"
    if offline and not guide:
        assert result.returncode != 0 and "Error: offline" in result.stderr
        assert not target.exists()
        return
    assert result.returncode == 0, result.stderr
    assert ("warning" in result.stdout) is offline
    assert "tag_name v1.1.0" in result.stdout
    assert target.read_text(encoding="utf-8") == ("" if offline else "generated")
