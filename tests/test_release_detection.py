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
    assert latest_published_release_tag(
        [{"tagName": "v0.1.44", "isDraft": True, "isPrerelease": False}]
    ) is None
