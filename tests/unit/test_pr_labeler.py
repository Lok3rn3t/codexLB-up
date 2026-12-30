import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml


def test_pr_labeler_uses_only_ci_metadata() -> None:
    workflow = Path(__file__).parents[2] / ".github/workflows/pr-labeler.yml"
    config = yaml.safe_load(workflow.read_text())
    # PyYAML parses unquoted "on" as True under YAML 1.1.
    assert config[True] == {"workflow_run": {"workflows": ["CI"], "types": ["requested"]}}
    assert config["permissions"] == {"contents": "read", "pull-requests": "write"}
    job = config["jobs"]["label"]
    assert job["if"] == "github.event.workflow_run.event == 'pull_request'"
    lookup, label = job["steps"]
    assert lookup["uses"].startswith("actions/github-script@")
    assert label["uses"].startswith("actions/labeler@")
    assert label["if"] == "steps.target.outputs.result != ''"
    assert label["with"] == {
        "pr-number": "${{ steps.target.outputs.result }}",
        "configuration-path": ".github/labeler.yml",
        "sync-labels": False,
    }

    node = shutil.which("node")
    if node is None:
        pytest.skip("node is required to execute the GitHub script contract")
    result = subprocess.run(
        [
            node,
            "-e",
            """
const script = JSON.parse(process.argv[1]);
const lookup = new (Object.getPrototypeOf(async function(){}).constructor)('github', 'context', script);
const repo = {owner: 'base', repo: 'project'};
const calls = [];
const head = {repo: {id: 2, owner: {login: 'fork'}}, ref: 'branch', sha: 'current'};
const pulls = [
  {number: 1, head, state: 'open'},
  {number: 2, head, state: 'closed'},
  {number: 3, head: {...head, sha: 'newer'}, state: 'open'},
  {number: 4, head: {...head, ref: 'other'}, state: 'open'},
  {number: 5, head: {...head, repo: null}, state: 'open'},
  {number: 6, head: {...head, repo: {id: 1}}, state: 'open'}
];
const github = {rest: {pulls: {list: 'list'}}, paginate: async (op, args) => {
  calls.push([op, args]); return pulls;
}};
const run = (head_repository, head_sha = head.sha) => lookup(github, {repo, payload: {
  workflow_run: {head_repository, head_branch: head.ref, head_sha, pull_requests: []}
}});
(async () => {
  const results = [await run(head.repo), await run(null), await run(head.repo, 'old'),
    await run({id: 1, owner: {login: 'base'}})];
  console.log(JSON.stringify({results, calls}));
})();
""",
            json.dumps(lookup["with"]["script"]),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    output = json.loads(result.stdout)
    assert output["results"] == ["1", "", "", "6"]
    assert output["calls"] == [
        ["list", {"owner": "base", "repo": "project", "state": "open", "head": head, "per_page": 100}]
        for head in ["fork:branch", "fork:branch", "base:branch"]
    ]
