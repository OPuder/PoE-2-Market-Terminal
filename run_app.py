"""PyInstaller entry point for the packaged application."""

import threading

from poe2_market_terminal.ingame_companion import run_hotkey_listener
from poe2_market_terminal.main import run

if __name__ == "__main__":
    threading.Thread(target=run_hotkey_listener, daemon=True, name="poe2-ingame-hotkey").start()
    run()
