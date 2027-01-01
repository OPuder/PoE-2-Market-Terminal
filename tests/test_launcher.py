import zipfile

import pytest

from launcher import _safe_extract, _version_tuple


def test_version_tuple_compares_semantic_versions():
    assert _version_tuple("v0.1.12") > _version_tuple("v0.1.9")
    assert _version_tuple("0.2.0") > _version_tuple("v0.1.99")


def test_version_tuple_rejects_unexpected_format():
    with pytest.raises(ValueError):
        _version_tuple("latest")


def test_safe_extract_rejects_parent_traversal(tmp_path):
    archive = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("../outside.txt", "not allowed")

    destination = tmp_path / "staging"
    destination.mkdir()
    with pytest.raises(ValueError):
        _safe_extract(archive, destination)
    assert not (tmp_path / "outside.txt").exists()


def make_portable_archive(*, executable=True):
    import io
    import json

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zipped:
        if executable:
            zipped.writestr("app/poe2-market-terminal.exe", b"new executable")
            zipped.writestr("app/version.json", json.dumps({"version": "1.2.0"}))
        else:
            zipped.writestr("README.txt", "missing application")
    return buffer.getvalue()


def configure_release_request(monkeypatch, archive, *, tag="v1.2.0", digest=None):
    import hashlib
    import json

    import launcher

    checksum = digest or "sha256:" + hashlib.sha256(archive).hexdigest()
    release = {
        "tag_name": tag,
        "assets": [
            {
                "name": launcher.ASSET_NAME,
                "browser_download_url": "https://example.invalid/portable.zip",
                "digest": checksum,
            }
        ],
    }
    calls = []

    def fake_request(url):
        calls.append(url)
        return json.dumps(release).encode() if url == launcher.API_URL else archive

    monkeypatch.setattr(launcher, "_request", fake_request)
    return calls


def test_download_latest_release_replaces_app_and_preserves_version_metadata(monkeypatch, tmp_path):
    import json

    import launcher

    app_dir = tmp_path / "app"
    app_dir.mkdir()
    (app_dir / "poe2-market-terminal.exe").write_bytes(b"old executable")
    (app_dir / "version.json").write_text(json.dumps({"version": "1.0.0"}), encoding="utf-8")
    archive = make_portable_archive()
    calls = configure_release_request(monkeypatch, archive)

    assert launcher._download_latest_release(tmp_path) is True

    assert (app_dir / "poe2-market-terminal.exe").read_bytes() == b"new executable"
    assert json.loads((app_dir / "version.json").read_text(encoding="utf-8"))["version"] == "1.2.0"
    assert not (tmp_path / "app.previous").exists()
    assert len(calls) == 2


def test_download_latest_release_skips_when_installed_version_is_current(monkeypatch, tmp_path):
    import json

    import launcher

    app_dir = tmp_path / "app"
    app_dir.mkdir()
    (app_dir / "version.json").write_text(json.dumps({"version": "1.2.0"}), encoding="utf-8")
    archive = make_portable_archive()
    calls = configure_release_request(monkeypatch, archive)

    assert launcher._download_latest_release(tmp_path) is False
    assert len(calls) == 1
    assert not (app_dir / "poe2-market-terminal.exe").exists()


def test_download_latest_release_rejects_bad_checksum_without_touching_installed_app(
    monkeypatch, tmp_path
):
    import launcher

    app_dir = tmp_path / "app"
    app_dir.mkdir()
    installed = app_dir / "poe2-market-terminal.exe"
    installed.write_bytes(b"keep this version")
    archive = make_portable_archive()
    configure_release_request(monkeypatch, archive, digest="sha256:" + "0" * 64)

    with pytest.raises(ValueError, match="checksum"):
        launcher._download_latest_release(tmp_path)

    assert installed.read_bytes() == b"keep this version"


def test_download_latest_release_rejects_archive_without_executable(monkeypatch, tmp_path):
    import launcher

    app_dir = tmp_path / "app"
    app_dir.mkdir()
    installed = app_dir / "poe2-market-terminal.exe"
    installed.write_bytes(b"keep this version")
    archive = make_portable_archive(executable=False)
    configure_release_request(monkeypatch, archive)

    with pytest.raises(ValueError, match="executable"):
        launcher._download_latest_release(tmp_path)

    assert installed.read_bytes() == b"keep this version"


def test_download_latest_release_rolls_back_when_staged_app_cannot_be_installed(
    monkeypatch, tmp_path
):
    import json
    from pathlib import Path

    import launcher

    app_dir = tmp_path / "app"
    app_dir.mkdir()
    installed = app_dir / "poe2-market-terminal.exe"
    installed.write_bytes(b"keep this version")
    (app_dir / "version.json").write_text(json.dumps({"version": "1.0.0"}), encoding="utf-8")
    archive = make_portable_archive()
    configure_release_request(monkeypatch, archive)

    original_rename = Path.rename

    def fail_staged_install(source, target):
        if source.parent.name == "staging" and source.name == "app":
            raise OSError("simulated locked executable")
        return original_rename(source, target)

    monkeypatch.setattr(Path, "rename", fail_staged_install)

    with pytest.raises(OSError, match="locked"):
        launcher._download_latest_release(tmp_path)

    assert installed.read_bytes() == b"keep this version"
    assert json.loads((app_dir / "version.json").read_text(encoding="utf-8"))["version"] == "1.0.0"
    assert not (tmp_path / "app.previous").exists()


def test_launcher_starts_existing_app_when_update_fails_and_formats_error(monkeypatch, tmp_path):
    import launcher

    executable = tmp_path / "app" / launcher.APP_EXECUTABLE
    executable.parent.mkdir()
    executable.write_bytes(b"installed app")
    errors = []
    launches = []
    monkeypatch.setattr(launcher.sys, "frozen", True, raising=False)
    monkeypatch.setattr(launcher.sys, "executable", str(tmp_path / "launcher.exe"))
    monkeypatch.setattr(
        launcher,
        "_download_latest_release",
        lambda _root: (_ for _ in ()).throw(ValueError("checksum mismatch")),
    )
    monkeypatch.setattr(launcher, "_error", lambda title, message: errors.append((title, message)))
    monkeypatch.setattr(
        launcher.subprocess,
        "Popen",
        lambda args, **kwargs: launches.append((args, kwargs)),
    )

    assert launcher.main() == 0

    assert len(launches) == 1
    assert launches[0][0] == [str(executable)]
    assert "Update failed" in errors[0][1]
    assert "\\n\\n" in errors[0][1]


def test_launcher_reports_missing_installed_executable(monkeypatch, tmp_path):
    import launcher

    monkeypatch.setattr(launcher.sys, "frozen", True, raising=False)
    monkeypatch.setattr(launcher.sys, "executable", str(tmp_path / "launcher.exe"))
    monkeypatch.setattr(launcher, "_download_latest_release", lambda _root: False)
    errors = []
    monkeypatch.setattr(launcher, "_error", lambda title, message: errors.append((title, message)))

    assert launcher.main() == 1

    assert "Application files are missing" in errors[0][1]


def test_launcher_reports_process_start_failure_with_line_breaks(monkeypatch, tmp_path):
    import launcher

    executable = tmp_path / "app" / launcher.APP_EXECUTABLE
    executable.parent.mkdir()
    executable.write_bytes(b"installed app")
    monkeypatch.setattr(launcher.sys, "frozen", True, raising=False)
    monkeypatch.setattr(launcher.sys, "executable", str(tmp_path / "launcher.exe"))
    monkeypatch.setattr(launcher, "_download_latest_release", lambda _root: False)
    monkeypatch.setattr(
        launcher.subprocess,
        "Popen",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("access denied")),
    )
    errors = []
    monkeypatch.setattr(launcher, "_error", lambda title, message: errors.append((title, message)))

    assert launcher.main() == 1

    assert "could not be started" in errors[0][1]
    assert "\\n\\n" in errors[0][1]
