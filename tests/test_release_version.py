import importlib.util
import sys
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).parents[1] / "scripts" / "release_version.py"
SPEC = importlib.util.spec_from_file_location("release_version", MODULE_PATH)
release_version = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(release_version)


def write_pyproject(path, version="0.5.1"):
    path.write_text(
        '[project]\nname = "release-test"\nversion = "%s"\n' % version,
        encoding="utf-8",
    )


@pytest.mark.parametrize("version", ["0.7", "v0.7.0", "01.7.0", "0.7.0-rc.1"])
def test_parse_version_rejects_non_release_semver(version):
    with pytest.raises(release_version.ReleaseVersionError):
        release_version.parse_version(version)


def test_parse_version_accepts_semantic_release_version():
    assert release_version.parse_version("0.7.0") == (0, 7, 0)


def test_toml_reader_uses_tomli_fallback_when_tomllib_is_missing(monkeypatch):
    import builtins

    original_import = builtins.__import__

    def import_without_tomllib(name, *args, **kwargs):
        if name == "tomllib":
            raise ModuleNotFoundError("tomllib is absent")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", import_without_tomllib)
    source = MODULE_PATH.read_text(encoding="utf-8")
    assert "import tomli as tomllib" in source
    assert 'tomli==2.2.1; python_version < "3.11"' in (
        MODULE_PATH.parents[1] / "requirements.txt"
    ).read_text(encoding="utf-8")


@pytest.mark.parametrize("requested", ["0.5.1", "0.5.0"])
def test_require_greater_version_rejects_equal_or_lower_versions(requested):
    with pytest.raises(release_version.ReleaseVersionError):
        release_version.require_greater_version(requested, "0.5.1")


def test_update_project_version_preserves_other_metadata(tmp_path):
    pyproject = tmp_path / "pyproject.toml"
    write_pyproject(pyproject)

    release_version.update_project_version(pyproject, "0.7.0")

    assert release_version.read_project_version(pyproject) == "0.7.0"
    assert 'name = "release-test"' in pyproject.read_text(encoding="utf-8")


def test_read_project_version_rejects_missing_version(tmp_path):
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nname = "release-test"\n', encoding="utf-8")

    with pytest.raises(
        release_version.ReleaseVersionError, match="missing project.version"
    ):
        release_version.read_project_version(pyproject)


def test_cli_rejects_tag_version_that_does_not_match_project_metadata(
    monkeypatch, tmp_path
):
    pyproject = tmp_path / "pyproject.toml"
    write_pyproject(pyproject, version="0.7.0")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "release_version.py",
            "--pyproject",
            str(pyproject),
            "verify-project",
            "0.7.1",
        ],
    )

    assert release_version.main() == 1
