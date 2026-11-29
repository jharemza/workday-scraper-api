from pathlib import Path

import yaml


WORKFLOW_PATH = Path(__file__).parents[1] / ".github" / "workflows" / "release.yml"
REQUIREMENTS_PATH = Path(__file__).parents[1] / "requirements.txt"


def load_release_workflow():
    with WORKFLOW_PATH.open(encoding="utf-8") as workflow_file:
        return yaml.safe_load(workflow_file)


def workflow_step(workflow, name):
    return next(
        step
        for step in workflow["jobs"]["update-changelog"]["steps"]
        if step.get("name") == name
    )


def test_git_changelog_dependency_is_pinned():
    workflow = load_release_workflow()
    pinned_version = workflow["env"]["GIT_CHANGELOG_VERSION"]
    install_step = workflow_step(workflow, "Install git-changelog")
    requirements = REQUIREMENTS_PATH.read_text(encoding="utf-8").splitlines()

    assert pinned_version.count(".") == 2
    assert f"git-changelog=={pinned_version}" in requirements
    assert '"git-changelog==$GIT_CHANGELOG_VERSION"' in install_step["run"]


def test_release_runs_are_serialized_and_not_cancelled():
    workflow = load_release_workflow()

    assert workflow["concurrency"] == {
        "group": "release-changelog",
        "cancel-in-progress": False,
    }


def test_release_creation_verifies_existing_tag():
    workflow = load_release_workflow()
    release_step = workflow_step(workflow, "Create GitHub Release")

    assert "--verify-tag" in release_step["run"]
    assert "gh release view" in release_step["run"]


def test_release_retry_reuses_changelog_and_existing_github_release():
    workflow = load_release_workflow()
    changelog = workflow_step(workflow, "Generate changelog for release tag")
    release = workflow_step(workflow, "Create GitHub Release")

    assert "CHANGELOG.md already contains $TAG" in changelog["run"]
    assert "gh release view" in release["run"]
    assert "action=reused" in release["run"]


def test_release_workflow_validates_tagged_project_metadata_before_release():
    workflow = load_release_workflow()
    checkout = workflow_step(workflow, "Checkout repository")
    resolve = workflow_step(workflow, "Resolve release tag")

    assert checkout["with"]["ref"] == "${{ github.ref }}"
    assert 'git show "$TAG:pyproject.toml"' in resolve["run"]
    assert "scripts/release_version.py --pyproject" in resolve["run"]
    assert "git checkout main" in resolve["run"]
    assert "git merge-base --is-ancestor" in resolve["run"]
    assert "GH_TOKEN" in resolve["env"]


def test_release_workflow_uses_gh_token_and_only_creates_after_confirmed_404():
    workflow = load_release_workflow()
    release = workflow_step(workflow, "Create GitHub Release")

    assert release["env"]["GH_TOKEN"] == "${{ secrets.GITHUB_TOKEN }}"
    assert "gh auth status" in release["run"]
    assert "HTTP 404" in release["run"]
    assert "grep -Eq" in release["run"]
    assert "gh release create" in release["run"]
