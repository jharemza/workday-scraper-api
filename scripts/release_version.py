#!/usr/bin/env python3
"""Validate and update the project version used by release workflows.

The release-preparation and tag-triggered workflows use this module instead of
duplicating semantic-version parsing in shell. It deliberately supports only
the project's MAJOR.MINOR.PATCH release policy: pre-release and build metadata
are not accepted for published releases.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:  # Python 3.10 does not include tomllib.
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - exercised by Python 3.10 CI
    import tomli as tomllib


SEMVER_PATTERN = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
PROJECT_VERSION_PATTERN = re.compile(
    r'^(?P<prefix>version\s*=\s*")(?P<version>[^"]+)(?P<suffix>"\s*)$', re.MULTILINE
)


class ReleaseVersionError(ValueError):
    """Raised when release metadata violates the project release policy."""


def parse_version(value: str) -> tuple[int, int, int]:
    """Return a SemVer tuple or raise a helpful policy error."""
    match = SEMVER_PATTERN.fullmatch(value)
    if not match:
        raise ReleaseVersionError(
            f"{value!r} must match MAJOR.MINOR.PATCH with non-negative integers"
        )
    return tuple(int(component) for component in match.groups())


def read_project_version(pyproject_path: Path) -> str:
    """Read and validate the authoritative ``project.version`` field."""
    try:
        document = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ReleaseVersionError(f"unable to read {pyproject_path}: {exc}") from exc

    version = document.get("project", {}).get("version")
    if not isinstance(version, str):
        raise ReleaseVersionError(f"{pyproject_path} is missing project.version")
    parse_version(version)
    return version


def require_greater_version(requested: str, current: str) -> None:
    """Reject equal or lower release requests."""
    if parse_version(requested) <= parse_version(current):
        raise ReleaseVersionError(
            "requested version "
            f"{requested} must be greater than current version {current}"
        )


def update_project_version(pyproject_path: Path, requested: str) -> None:
    """Replace the one authoritative project version without changing other TOML."""
    parse_version(requested)
    content = pyproject_path.read_text(encoding="utf-8")
    match = PROJECT_VERSION_PATTERN.search(content)
    if not match:
        raise ReleaseVersionError(
            f"{pyproject_path} is missing a writable project.version"
        )

    updated = (
        content[: match.start()]
        + (f'{match.group("prefix")}{requested}{match.group("suffix")}')
        + content[match.end() :]
    )
    pyproject_path.write_text(updated, encoding="utf-8")
    if read_project_version(pyproject_path) != requested:
        raise ReleaseVersionError("project.version did not match the requested version")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pyproject", type=Path, default=Path("pyproject.toml"), help="metadata file"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate", help="validate a requested version")
    validate.add_argument("version")

    compare = subparsers.add_parser(
        "require-greater", help="require requested > current"
    )
    compare.add_argument("requested")
    compare.add_argument("current")

    project = subparsers.add_parser("project-version", help="print project.version")
    project.set_defaults(command="project-version")

    verify = subparsers.add_parser(
        "verify-project", help="require project.version match"
    )
    verify.add_argument("version")

    set_version = subparsers.add_parser("set-project", help="set project.version")
    set_version.add_argument("version")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        if args.command == "validate":
            parse_version(args.version)
        elif args.command == "require-greater":
            require_greater_version(args.requested, args.current)
        elif args.command == "project-version":
            print(read_project_version(args.pyproject))
        elif args.command == "verify-project":
            if read_project_version(args.pyproject) != args.version:
                raise ReleaseVersionError(
                    f"project.version must equal requested version {args.version}"
                )
        elif args.command == "set-project":
            update_project_version(args.pyproject, args.version)
        else:  # pragma: no cover - argparse prevents this path
            raise ReleaseVersionError(f"unknown command: {args.command}")
    except ReleaseVersionError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
