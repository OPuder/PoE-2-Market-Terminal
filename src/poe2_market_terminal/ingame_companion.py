"""Optional Windows global hotkey companion for copied in-game item text."""

from __future__ import annotations

import sys
import webbrowser
from urllib.parse import quote

_MODIFIERS = {
    "CTRL": 0x0002,
    "ALT": 0x0001,
    "SHIFT": 0x0004,
    "WIN": 0x0008,
}
_KEY_NAMES = {
    "SPACE": 0x20,
    "TAB": 0x09,
    "ESC": 0x1B,
    "ENTER": 0x0D,
    "INSERT": 0x2D,
    "DELETE": 0x2E,
    "HOME": 0x24,
    "END": 0x23,
    "PAGEUP": 0x21,
    "PAGEDOWN": 0x22,
    "UP": 0x26,
    "DOWN": 0x28,
    "LEFT": 0x25,
    "RIGHT": 0x27,
}


def normalize_hotkey(value: str) -> str:
    """Validate and normalize a global shortcut such as CTRL+SHIFT+D."""
    tokens = [token.strip().upper() for token in value.split("+") if token.strip()]
    if len(tokens) < 2:
        raise ValueError("A hotkey needs at least one modifier and one key.")
    modifiers = [token for token in tokens if token in _MODIFIERS]
    keys = [token for token in tokens if token not in _MODIFIERS]
    if not modifiers or len(keys) != 1 or len(set(modifiers)) != len(modifiers):
        raise ValueError("Use one key and one or more modifiers: CTRL, ALT, SHIFT or WIN.")
    key = keys[0]
    if not (
        (len(key) == 1 and key.isalnum())
        or key in _KEY_NAMES
        or (key.startswith("F") and key[1:].isdigit() and 1 <= int(key[1:]) <= 12)
    ):
        raise ValueError("Unsupported hotkey key. Use A-Z, 0-9, F1-F12 or a named navigation key.")
    order = ("CTRL", "ALT", "SHIFT", "WIN")
    return "+".join([name for name in order if name in modifiers] + [key])


def parse_hotkey(value: str) -> tuple[int, int]:
    """Return Win32 modifier flags and virtual-key code for a validated shortcut."""
    normalized = normalize_hotkey(value)
    tokens = normalized.split("+")
    modifiers = 0x4000  # MOD_NOREPEAT
    for token in tokens[:-1]:
        modifiers |= _MODIFIERS[token]
    key = tokens[-1]
    if key in _KEY_NAMES:
        virtual_key = _KEY_NAMES[key]
    elif key.startswith("F"):
        virtual_key = 0x70 + int(key[1:]) - 1
    else:
        virtual_key = ord(key)
    return modifiers, virtual_key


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

    # Declare pointer-sized Win32 signatures explicitly. ctypes otherwise assumes
    # a 32-bit int return value, which truncates clipboard handles on 64-bit Windows.
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = ctypes.c_void_p
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalUnlock.restype = wintypes.BOOL

    if not user32.OpenClipboard(None):
        return ""
    try:
        handle = user32.GetClipboardData(13)  # CF_UNICODETEXT
        if not handle:
            return ""
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            return ""
        try:
            return ctypes.wstring_at(pointer)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def run_hotkey_listener() -> None:
    """Register the persisted shortcut and open the local item price-check workspace."""
    from .config import Settings
    from .storage import MarketStore

    store = MarketStore(Settings.from_env().database_path)
    if sys.platform != "win32":
        store.set_hotkey_status("unsupported")
        return

    import ctypes
    from ctypes import wintypes

    preferences = store.get_app_settings()
    try:
        modifiers, virtual_key = parse_hotkey(str(preferences["hotkey"]))
    except ValueError:
        store.set_hotkey_status("conflict")
        return

    user32 = ctypes.windll.user32
    hotkey_id = 0x504F45
    if not user32.RegisterHotKey(None, hotkey_id, modifiers, virtual_key):
        store.set_hotkey_status("conflict")
        return

    store.set_hotkey_status("registered")
    message = wintypes.MSG()
    try:
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == 0x0312 and message.wParam == hotkey_id:
                item_text = _read_windows_clipboard()
                if item_text.strip():
                    webbrowser.open(build_price_check_url(item_text))
    finally:
        user32.UnregisterHotKey(None, hotkey_id)
