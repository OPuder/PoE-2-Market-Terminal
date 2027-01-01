"""Decide whether a main-branch change warrants publishing Windows packages."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

RELEASE_FILES = {"desktop_app.py", "launcher.py", "pyproject.toml"}
RELEASE_PREFIXES = ("src/poe2_market_terminal/", "installer/")


def requires_release(paths: list[str]) -> bool:
    """Return true only when shipped application or installer inputs changed."""
    return any(
        path in RELEASE_FILES or path.startswith(RELEASE_PREFIXES)
        for path in paths
    )


def changed_paths(before: str, head: str) -> list[str]:
    """List files changed between a push's before and after commits."""
    if not before or set(before) == {"0"}:
        command = ["git", "ls-tree", "-r", "--name-only", head]
    else:
        command = ["git", "diff", "--name-only", before, head]
    return subprocess.check_output(command, text=True).splitlines()


def write_github_output(path: Path, required: bool) -> None:
    """Write a valid GitHub Actions output value."""
    with path.open("a", encoding="utf-8") as output:
        output.write(f"release_required={str(required).lower()}\\n")


def main() -> None:
    paths = changed_paths(os.environ.get("BEFORE_SHA", ""), os.environ["HEAD_SHA"])
    relevant = [
        path for path in paths
        if path in RELEASE_FILES or path.startswith(RELEASE_PREFIXES)
    ]
    print("Application files requiring a Windows release:")
    print("\\n".join(relevant) if relevant else "(none)")
    write_github_output(Path(os.environ["GITHUB_OUTPUT"]), bool(relevant))


if __name__ == "__main__":
    main()
