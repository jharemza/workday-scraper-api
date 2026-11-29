from pathlib import Path

import yaml


WORKFLOW_PATH = (
    Path(__file__).parents[1] / ".github" / "workflows" / "prepare-release.yml"
)
CI_WORKFLOW_PATH = Path(__file__).parents[1] / ".github" / "workflows" / "ci.yml"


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
    assert workflow["permissions"] == {"contents": "read"}


def test_release_app_token_is_created_before_checkout_with_scoped_permissions():
    workflow = load_workflow()
    steps = workflow["jobs"]["prepare"]["steps"]
    token_index = next(
        index for index, step in enumerate(steps) if step.get("id") == "app-token"
    )
    checkout_index = next(
        index
        for index, step in enumerate(steps)
        if step.get("name") == "Check out latest main"
    )
    token_step = steps[token_index]
    checkout = steps[checkout_index]

    assert token_index < checkout_index
    assert token_step["uses"] == "actions/create-github-app-token@v3"
    assert token_step["with"] == {
        "client-id": "${{ vars.RELEASE_APP_CLIENT_ID }}",
        "private-key": "${{ secrets.RELEASE_APP_PRIVATE_KEY }}",
        "owner": "${{ github.repository_owner }}",
        "repositories": "workday-scraper-api",
        "permission-contents": "write",
        "permission-pull-requests": "write",
    }
    assert checkout["with"]["token"] == "${{ steps.app-token.outputs.token }}"


def test_release_workflow_cli_uses_short_lived_app_token():
    workflow = load_workflow()
    token = "${{ steps.app-token.outputs.token }}"

    assert (
        workflow_step(workflow, "Validate requested version and release state")["env"][
            "GH_TOKEN"
        ]
        == token
    )
    assert (
        workflow_step(workflow, "Create or update release-preparation pull request")[
            "env"
        ]["GH_TOKEN"]
        == token
    )


def test_app_created_release_pr_matches_normal_ci_trigger():
    ci_source = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "pull_request:" in ci_source
    assert "branches: [main]" in ci_source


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
        == "${{ steps.app-token.outputs.token }}"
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
