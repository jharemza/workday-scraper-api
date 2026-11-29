from pathlib import Path

import yaml


WORKFLOW_PATH = (
    Path(__file__).parents[1] / ".github" / "workflows" / "prepare-release.yml"
)


def load_workflow():
    with WORKFLOW_PATH.open(encoding="utf-8") as workflow_file:
        return yaml.safe_load(workflow_file)


def workflow_step(workflow, name):
    return next(
        step
        for step in workflow["jobs"]["prepare"]["steps"]
        if step.get("name") == name
    )


def test_prepare_release_is_manual_and_creates_no_tag_or_release():
    workflow = load_workflow()
    source = WORKFLOW_PATH.read_text(encoding="utf-8")

    assert "workflow_dispatch" in source
    assert "push:" not in source
    assert "git tag" not in source
    assert "gh release create" not in source
    assert "HEAD:main" not in source
    assert workflow["permissions"] == {"contents": "write", "pull-requests": "write"}


def test_prepare_release_validates_metadata_and_fails_on_existing_release_state():
    workflow = load_workflow()
    validation = workflow_step(
        workflow, "Validate requested version and release state"
    )["run"]

    assert "scripts/release_version.py validate" in validation
    assert "scripts/release_version.py require-greater" in validation
    assert "git ls-remote --exit-code --tags" in validation
    assert "gh api" in validation
    assert "gh auth status" in validation
    assert (
        workflow_step(workflow, "Validate requested version and release state")["env"][
            "GH_TOKEN"
        ]
        == "${{ secrets.GITHUB_TOKEN }}"
    )
    assert "RELEASE_STATUS" in validation
    assert "HTTP 404" in validation
    assert "grep -Eq" in validation
    assert 'TAG_STATUS" -ne 2' in validation
    assert "git rev-parse origin/main" in validation


def test_prepare_release_reuses_one_branch_and_one_open_pull_request():
    workflow = load_workflow()
    source = WORKFLOW_PATH.read_text(encoding="utf-8")
    branch = workflow_step(workflow, "Create or refresh release-preparation branch")[
        "run"
    ]
    pull_request = workflow_step(
        workflow, "Create or update release-preparation pull request"
    )["run"]

    assert "branch=release/version-$REQUESTED_VERSION" in source
    assert "git switch --force-create" in branch
    assert "--force-with-lease=refs/heads/$BRANCH" in branch
    assert 'git push "${LEASE[@]}" origin' in branch
    assert "gh pr list --base main --head" in pull_request
    assert "gh pr edit" in pull_request
    assert "gh pr create --base main --head" in pull_request


def test_existing_release_branch_is_checked_for_only_expected_version_change():
    workflow = load_workflow()
    branch = workflow_step(workflow, "Create or refresh release-preparation branch")[
        "run"
    ]

    assert 'git diff --name-only "origin/main...origin/$BRANCH"' in branch
    assert '!= "pyproject.toml"' in branch
    assert "git diff --unified=0" in branch
    assert "added != [requested]" in branch
    assert "removed" in branch
    assert 'git rev-list --count "origin/main..origin/$BRANCH"' in branch
    assert "--force-with-lease=refs/heads/$BRANCH" in branch
