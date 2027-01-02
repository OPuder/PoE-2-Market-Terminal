"""Native Windows desktop shell for the local PoE 2 Market Terminal."""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
from pathlib import Path
from tkinter import messagebox
from urllib.request import urlopen

import uvicorn

from poe2_market_terminal.config import Settings
from poe2_market_terminal.ingame_companion import run_hotkey_listener
from poe2_market_terminal.main import app

HOST = "127.0.0.1"
PORT = 8765
URL = f"http://{HOST}:{PORT}"


def _error(title: str, message: str) -> None:
    messagebox.showerror(title, message)


def main() -> int:
    smoke_test = "--smoke-test" in sys.argv
    if not smoke_test:
        try:
            import webview
        except ImportError:
            _error(
                "PoE 2 Market Terminal",
                "The desktop runtime is missing. Please reinstall the latest release.",
            )
            return 1

    settings = Settings.from_env()
    webview_data = Path(settings.data_dir) / "webview2"
    webview_data.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("WEBVIEW2_USER_DATA_FOLDER", str(webview_data))

    with socket.socket() as probe:
        try:
            probe.bind((HOST, PORT))
        except OSError:
            _error(
                "PoE 2 Market Terminal",
                f"Another application is already using {URL}.",
            )
            return 1

    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host=HOST,
            port=PORT,
            log_level="warning",
            access_log=False,
            log_config=None,
        )
    )
    server_thread = threading.Thread(
        target=server.run,
        daemon=True,
        name="poe2-api",
    )
    server_thread.start()
    if not smoke_test:
        threading.Thread(
            target=run_hotkey_listener,
            daemon=True,
            name="poe2-ingame-hotkey",
        ).start()

    deadline = time.monotonic() + 30
    ready = False
    while time.monotonic() < deadline and not server.should_exit:
        if server.started:
            try:
                with urlopen(f"{URL}/api/health", timeout=1) as response:
                    ready = response.status == 200
            except OSError:
                pass
            if ready:
                break
        time.sleep(0.2)

    if not ready:
        server.should_exit = True
        server_thread.join(timeout=10)
        if not smoke_test:
            _error(
                "PoE 2 Market Terminal",
                "The local market service did not start. Please restart the app.",
            )
        return 1

    if smoke_test:
        server.should_exit = True
        server_thread.join(timeout=10)
        return 0 if not server_thread.is_alive() else 1

    try:
        webview.create_window(
            "PoE 2 Market Terminal",
            URL,
            width=1440,
            height=960,
            min_size=(1024, 700),
            background_color="#101014",
        )
        webview.start()
    except Exception as exc:  # noqa: BLE001 - surface native WebView backend failures to the user.
        _error(
            "Desktop window could not start",
            "The Microsoft Edge WebView2 Runtime may be missing. "
            "Install it and restart.\n\n"
            f"Details: {exc}",
        )
        return 1
    finally:
        server.should_exit = True
        server_thread.join(timeout=10)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
