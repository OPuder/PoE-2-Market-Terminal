"""Optional Windows global hotkey companion for copied in-game item text."""

from __future__ import annotations

import sys
import webbrowser
from urllib.parse import quote


def build_price_check_url(item_text: str, base_url: str = "http://127.0.0.1:8765/") -> str:
    """Build a local UI URL carrying the copied item text."""
    if not item_text.strip():
        raise ValueError("Clipboard does not contain item text.")
    if len(item_text) > 20_000:
        raise ValueError("Copied item text is unexpectedly large.")
    return f"{base_url}?price_check={quote(item_text)}"


def _read_windows_clipboard() -> str:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    if not user32.OpenClipboard(None):
        return ""
    try:
        handle = user32.GetClipboardData(13)  # CF_UNICODETEXT
        if not handle:
            return ""
        kernel32.GlobalLock.restype = wintypes.LPCWSTR
        text = kernel32.GlobalLock(handle)
        if not text:
            return ""
        try:
            return str(text)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def run_hotkey_listener() -> None:
    """Register Ctrl+Shift+D and open the local item price-check workspace."""
    if sys.platform != "win32":
        return

    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    hotkey_id = 0x504F45
    modifiers = 0x0002 | 0x0004  # MOD_CONTROL | MOD_SHIFT
    if not user32.RegisterHotKey(None, hotkey_id, modifiers, ord("D")):
        return
    message = wintypes.MSG()
    try:
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == 0x0312 and message.wParam == hotkey_id:
                item_text = _read_windows_clipboard()
                if item_text.strip():
                    webbrowser.open(build_price_check_url(item_text))
    finally:
        user32.UnregisterHotKey(None, hotkey_id)
