from pathlib import Path

from scripts.detect_release_changes import requires_release, write_github_output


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


def test_documentation_tests_and_ci_only_changes_do_not_require_release():
    assert not requires_release(
        [
            "README.md",
            "docs/PRODUCT-ROADMAP.md",
            "tests/test_worker.py",
            ".github/workflows/ci.yml",
            "scripts/detect_release_changes.py",
        ]
    )


def test_mixed_changes_require_release_if_any_shipped_file_changed():
    assert requires_release(["docs/notes.md", "src/poe2_market_terminal/main.py"])


def test_github_output_uses_a_real_line_ending(tmp_path):
    output = tmp_path / "github-output.txt"

    write_github_output(output, True)

    assert output.read_text(encoding="utf-8") == "release_required=true\n"
