"""Decide whether unreleased application changes warrant Windows packages."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

RELEASE_FILES = {"desktop_app.py", "launcher.py", "pyproject.toml", ".github/workflows/ci.yml"}
RELEASE_PREFIXES = ("src/poe2_market_terminal/", "installer/")
RELEASE_TAG_PATTERN = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


def latest_published_release_tag(releases: list[dict[str, object]]) -> str | None:
    """Return the highest stable published semver tag, excluding drafts/prereleases."""
    versions: list[tuple[tuple[int, int, int], str]] = []
    for release in releases:
        tag = str(release.get("tagName", ""))
        match = RELEASE_TAG_PATTERN.fullmatch(tag)
        if not match or release.get("isDraft") or release.get("isPrerelease"):
            continue
        versions.append(((int(match[1]), int(match[2]), int(match[3])), tag))
    return max(versions, default=(None, None), key=lambda entry: entry[0] or (0, 0, 0))[1]


def requires_release(paths: list[str]) -> bool:
    """Return true when shipped application, installer, or packaging workflow inputs changed."""
    return any(path in RELEASE_FILES or path.startswith(RELEASE_PREFIXES) for path in paths)


def changed_paths_since_release(release_tag: str | None, head: str) -> list[str]:
    """List all paths changed since the latest published release, not just last push."""
    if release_tag:
        base = subprocess.check_output(
            ["git", "rev-list", "-n", "1", release_tag], text=True
        ).strip()
        command = ["git", "diff", "--name-only", base, head]
    else:
        command = ["git", "ls-tree", "-r", "--name-only", head]
    return subprocess.check_output(command, text=True).splitlines()


def write_github_output(path: Path, required: bool) -> None:
    """Write a valid GitHub Actions output value."""
    with path.open("a", encoding="utf-8") as output:
        output.write(f"release_required={str(required).lower()}\n")


def main() -> None:
    releases = json.loads(
        subprocess.check_output(
            ["gh", "release", "list", "--limit", "100", "--json", "tagName,isDraft,isPrerelease"],
            text=True,
        )
    )
    release_tag = latest_published_release_tag(releases)
    paths = changed_paths_since_release(release_tag, os.environ["HEAD_SHA"])
    relevant = [
        path for path in paths if path in RELEASE_FILES or path.startswith(RELEASE_PREFIXES)
    ]
    print(f"Latest published release: {release_tag or '(none)'}")
    print("Unreleased application files requiring a Windows release:")
    print("\n".join(relevant) if relevant else "(none)")
    write_github_output(Path(os.environ["GITHUB_OUTPUT"]), bool(relevant))


if __name__ == "__main__":
    main()
