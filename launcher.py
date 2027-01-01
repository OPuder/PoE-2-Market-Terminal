"""Windows bootstrap launcher with automatic GitHub Releases updates."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from tkinter import messagebox

REPOSITORY = "OPuder/PoE-2-Market-Terminal"
API_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
ASSET_NAME = "PoE2MarketTerminal-Portable-win-x64.zip"
APP_DIRECTORY = "app"
APP_EXECUTABLE = "poe2-market-terminal.exe"
USER_AGENT = "PoE-2-Market-Terminal-Updater"


def _request(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def _version_tuple(value: str) -> tuple[int, int, int]:
    parts = value.removeprefix("v").split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        raise ValueError(f"Unsupported release version: {value}")
    return tuple(int(part) for part in parts)  # type: ignore[return-value]


def _safe_extract(archive: Path, destination: Path) -> None:
    root = destination.resolve()
    with zipfile.ZipFile(archive) as zipped:
        for member in zipped.infolist():
            member_path = PurePosixPath(member.filename.replace("\\", "/"))
            if member_path.is_absolute() or ".." in member_path.parts:
                raise ValueError("Update archive contains an unsafe path.")
            target = (destination / Path(*member_path.parts)).resolve()
            if root not in target.parents and target != root:
                raise ValueError("Update archive attempts to write outside staging.")
        zipped.extractall(destination)


def _download_latest_release(install_root: Path) -> bool:
    try:
        release = json.loads(_request(API_URL))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return False

    tag = release.get("tag_name", "")
    assets = {asset.get("name"): asset for asset in release.get("assets", [])}
    asset = assets.get(ASSET_NAME)
    if not asset:
        return False

    app_dir = install_root / APP_DIRECTORY
    version_file = app_dir / "version.json"
    installed_version = "0.0.0"
    if version_file.exists():
        try:
            installed_version = json.loads(version_file.read_text(encoding="utf-8")).get(
                "version", "0.0.0"
            )
        except (OSError, json.JSONDecodeError):
            pass
    if _version_tuple(tag) <= _version_tuple(installed_version):
        return False

    expected_digest = asset.get("digest", "")
    if not expected_digest.startswith("sha256:"):
        raise ValueError("GitHub did not provide a SHA-256 digest for the update.")

    with tempfile.TemporaryDirectory(prefix="poe2-update-") as temporary:
        temp = Path(temporary)
        archive_path = temp / ASSET_NAME
        archive_path.write_bytes(_request(asset["browser_download_url"]))
        actual_digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
        if actual_digest != expected_digest.removeprefix("sha256:").lower():
            raise ValueError("Update checksum mismatch; refusing to install package.")

        staging = temp / "staging"
        staging.mkdir()
        _safe_extract(archive_path, staging)
        staged_app = staging / APP_DIRECTORY
        if not (staged_app / APP_EXECUTABLE).is_file():
            raise ValueError("Portable package does not contain the application executable.")

        backup = install_root / "app.previous"
        if backup.exists():
            shutil.rmtree(backup)
        if app_dir.exists():
            app_dir.rename(backup)
        try:
            staged_app.rename(app_dir)
        except (OSError, ValueError, TypeError):
            if backup.exists() and not app_dir.exists():
                backup.rename(app_dir)
            raise
        if backup.exists():
            shutil.rmtree(backup, ignore_errors=True)
    return True


def _error(title: str, message: str) -> None:
    messagebox.showerror(title, message)


def main() -> int:
    if getattr(sys, "frozen", False):
        install_root = Path(sys.executable).resolve().parent
    else:
        install_root = Path(__file__).resolve().parent

    try:
        _download_latest_release(install_root)
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        TimeoutError,
        urllib.error.URLError,
        zipfile.BadZipFile,
    ) as exc:
        _error(
            "PoE 2 Market Terminal update",
            f"Update failed; the installed version will be started.\\n\\n{exc}",
        )

    executable = install_root / APP_DIRECTORY / APP_EXECUTABLE
    if not executable.is_file():
        _error(
            "PoE 2 Market Terminal",
            "Application files are missing. Please reinstall from the Windows setup package.",
        )
        return 1
    try:
        subprocess.Popen(
            [str(executable)],
            cwd=str(executable.parent),
            close_fds=True,
        )
    except OSError as exc:
        _error(
            "PoE 2 Market Terminal",
            f"The application could not be started.\\n\\n{exc}",
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
