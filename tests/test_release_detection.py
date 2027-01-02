from pathlib import Path

from scripts.detect_release_changes import (
    changed_paths_since_release,
    latest_published_release_tag,
    requires_release,
    write_github_output,
)


def test_application_and_installer_changes_require_release():
    assert requires_release(
        [
            "src/poe2_market_terminal/worker.py",
            "installer/PoE2MarketTerminal.iss",
            "desktop_app.py",
            "launcher.py",
            "pyproject.toml",
        ]
    )


def test_documentation_and_test_only_changes_do_not_require_release():
    assert not requires_release(
        [
            "README.md",
            "docs/PRODUCT-ROADMAP.md",
            "tests/test_worker.py",
            "scripts/detect_release_changes.py",
        ]
    )


def test_packaging_workflow_changes_require_release():
    assert requires_release([".github/workflows/ci.yml"])


def test_mixed_changes_require_release_if_any_shipped_file_changed():
    assert requires_release(["docs/notes.md", "src/poe2_market_terminal/main.py"])


def test_github_output_uses_a_real_line_ending(tmp_path):
    output = tmp_path / "github-output.txt"

    write_github_output(output, True)

    assert output.read_text(encoding="utf-8") == "release_required=true\n"


def test_latest_published_release_tag_ignores_drafts_prereleases_and_orders_versions():
    releases = [
        {"tagName": "v0.1.43", "isDraft": False, "isPrerelease": False},
        {"tagName": "v0.1.44", "isDraft": True, "isPrerelease": False},
        {"tagName": "v0.2.0", "isDraft": False, "isPrerelease": True},
        {"tagName": "v0.1.9", "isDraft": False, "isPrerelease": False},
        {"tagName": "latest", "isDraft": False, "isPrerelease": False},
    ]

    assert latest_published_release_tag(releases) == "v0.1.43"


def test_latest_published_release_tag_returns_none_without_stable_release():
    assert (
        latest_published_release_tag(
            [{"tagName": "v0.1.44", "isDraft": True, "isPrerelease": False}]
        )
        is None
    )


def test_changed_paths_are_compared_with_published_release_not_last_push(monkeypatch):
    from scripts import detect_release_changes

    commands = []

    def fake_check_output(command, text):
        commands.append(command)
        if command[:3] == ["git", "rev-list", "-n"]:
            return "published-release-commit\n"
        return "src/poe2_market_terminal/main.py\ntests/test_worker.py\n"

    monkeypatch.setattr(detect_release_changes.subprocess, "check_output", fake_check_output)

    paths = changed_paths_since_release("v0.1.43", "current-head")

    assert paths == ["src/poe2_market_terminal/main.py", "tests/test_worker.py"]
    assert commands == [
        ["git", "rev-list", "-n", "1", "v0.1.43"],
        ["git", "diff", "--name-only", "published-release-commit", "current-head"],
    ]


def test_workflow_serializes_branch_runs_before_release_detection():
    workflow = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")

    assert "concurrency:\n  group: ci-${{ github.ref }}\n  cancel-in-progress: false" in workflow
