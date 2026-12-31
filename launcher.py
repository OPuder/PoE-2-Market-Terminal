"""Windows bootstrap launcher with automatic GitHub Releases updates.

Install by extracting the setup ZIP and starting PoE2MarketTerminalLauncher.exe.
The application payload is updated before the main executable is started.
"""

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

REPOSITORY = "OPuder/PoE-2-Market-Terminal"
API_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
ASSET_NAME = "poe2-market-terminal-win-x64.zip"
CHECKSUM_NAME = f"{ASSET_NAME}.sha256"
APP_DIRECTORY = "app"
APP_EXECUTABLE = "poe2-market-terminal.exe"
USER_AGENT = "PoE-2-Market-Terminal-Updater"


def _request(url: str, *, accept: str = "application/vnd.github+json") -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": accept},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def _version_tuple(value: str) -> tuple[int, int, int]:
    normalized = value.removeprefix("v")
    parts = normalized.split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        raise ValueError(f"Unsupported release version: {value}")
    return tuple(int(part) for part in parts)  # type: ignore[return-value]


def _safe_extract(archive: Path, destination: Path) -> None:
    root = destination.resolve()
    with zipfile.ZipFile(archive) as zipped:
        for member in zipped.infolist():
            member_path = PurePosixPath(member.filename)
            if member_path.is_absolute() or ".." in member_path.parts:
                raise ValueError("Update archive contains an unsafe path.")
            target = (destination / Path(*member_path.parts)).resolve()
            if root not in target.parents and target != root:
                raise ValueError("Update archive attempts to write outside staging.")
        zipped.extractall(destination)


def _download_latest_release(install_root: Path) -> bool:
    try:
        release = json.loads(_request(API_URL))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Update check unavailable; starting installed version. ({exc})")
        return False

    tag = release.get("tag_name", "")
    assets = {asset.get("name"): asset for asset in release.get("assets", [])}
    if ASSET_NAME not in assets or CHECKSUM_NAME not in assets:
        print(f"Release {tag} has no Windows update package yet.")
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
        print(f"Already up to date ({installed_version}).")
        return False

    print(f"Update available: {installed_version} -> {tag}")
    with tempfile.TemporaryDirectory(prefix="poe2-update-") as temporary:
        temp = Path(temporary)
        archive_path = temp / ASSET_NAME
        checksum_path = temp / CHECKSUM_NAME
        archive_path.write_bytes(_request(assets[ASSET_NAME]["browser_download_url"]))
        checksum_path.write_bytes(_request(assets[CHECKSUM_NAME]["browser_download_url"]))

        expected = checksum_path.read_text(encoding="utf-8").strip().split()[0].lower()
        actual = hashlib.sha256(archive_path.read_bytes()).hexdigest()
        if not expected or actual != expected:
            raise ValueError("Update checksum mismatch; refusing to install package.")

        staging = temp / "staging"
        staging.mkdir()
        _safe_extract(archive_path, staging)
        new_executable = staging / APP_EXECUTABLE
        if not new_executable.is_file():
            raise ValueError("Update package does not contain the application executable.")

        backup = install_root / "app.previous"
        if backup.exists():
            shutil.rmtree(backup)
        if app_dir.exists():
            app_dir.rename(backup)
        try:
            staging.rename(app_dir)
        except (OSError, ValueError, TypeError):
            if backup.exists() and not app_dir.exists():
                backup.rename(app_dir)
            raise
        if backup.exists():
            shutil.rmtree(backup, ignore_errors=True)

    print(f"Updated successfully to {tag}.")
    return True


def main() -> int:
    install_root = (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent
    )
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
    ) as exc:  # Keep the last known-good installation usable.
        print(f"Update failed; keeping the installed version. ({exc})")

    executable = install_root / APP_DIRECTORY / APP_EXECUTABLE
    if not executable.is_file():
        print("The application is not installed. Please extract the complete setup ZIP again.")
        input("Press Enter to close...")
        return 1

    try:
        return subprocess.call([str(executable)], cwd=str(executable.parent))
    except OSError as exc:
        print(f"Could not start the application: {exc}")
        input("Press Enter to close...")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
