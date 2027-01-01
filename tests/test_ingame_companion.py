import pytest

from poe2_market_terminal.ingame_companion import (
    build_price_check_url,
    normalize_hotkey,
    parse_hotkey,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("shift+ctrl+d", "CTRL+SHIFT+D"),
        ("alt+q", "ALT+Q"),
        ("win+ctrl+f12", "CTRL+WIN+F12"),
        ("ctrl+alt+pageup", "CTRL+ALT+PAGEUP"),
        ("ctrl+shift+1", "CTRL+SHIFT+1"),
    ],
)
def test_normalize_hotkey_accepts_supported_shortcuts(raw, expected):
    assert normalize_hotkey(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "D",
        "CTRL",
        "CTRL+D+F",
        "CTRL+CTRL+D",
        "CTRL+SHIFT+F13",
        "ALT+",
        "CTRL+NOT_A_KEY",
        "CTRL+SHIFT+SPACE+ENTER",
    ],
)
def test_normalize_hotkey_rejects_invalid_or_ambiguous_shortcuts(raw):
    with pytest.raises(ValueError):
        normalize_hotkey(raw)


def test_parse_hotkey_maps_modifier_flags_and_function_key():
    modifiers, virtual_key = parse_hotkey("SHIFT+CTRL+F2")

    assert modifiers & 0x0002  # MOD_CONTROL
    assert modifiers & 0x0004  # MOD_SHIFT
    assert modifiers & 0x4000  # MOD_NOREPEAT
    assert virtual_key == 0x71


def test_parse_hotkey_maps_named_navigation_key():
    modifiers, virtual_key = parse_hotkey("ALT+PAGEUP")

    assert modifiers & 0x0001  # MOD_ALT
    assert virtual_key == 0x21


def test_price_check_handoff_encodes_complete_item_text_and_custom_base_url():
    item_text = "Rarity: Rare\nDoom Grip\nExpert Ring\n+120 to maximum Life"
    url = build_price_check_url(item_text, "http://127.0.0.1:8765/")

    assert url.startswith("http://127.0.0.1:8765/?price_check=")
    assert "Rarity%3A%20Rare" in url
    assert "%2B120%20to%20maximum%20Life" in url


@pytest.mark.parametrize("item_text", ["", " ", "\n\t"])
def test_price_check_handoff_rejects_empty_clipboard(item_text):
    with pytest.raises(ValueError, match="Clipboard"):
        build_price_check_url(item_text)


def test_price_check_handoff_rejects_unexpectedly_large_clipboard():
    with pytest.raises(ValueError, match="large"):
        build_price_check_url("x" * 20_001)


def test_hotkey_listener_marks_non_windows_platform_unsupported(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from poe2_market_terminal import config, ingame_companion, storage

    class FakeStore:
        def __init__(self, _database_path):
            self.status = None

        def set_hotkey_status(self, status):
            self.status = status

    fake_store = FakeStore(tmp_path / "market.db")
    monkeypatch.setattr(
        config.Settings, "from_env", lambda: SimpleNamespace(database_path=tmp_path / "market.db")
    )
    monkeypatch.setattr(storage, "MarketStore", lambda _path: fake_store)
    monkeypatch.setattr(ingame_companion.sys, "platform", "linux")

    ingame_companion.run_hotkey_listener()

    assert fake_store.status == "unsupported"


def test_hotkey_listener_registers_opens_price_check_and_unregisters(monkeypatch, tmp_path):
    import ctypes
    from types import SimpleNamespace

    from poe2_market_terminal import config, ingame_companion, storage

    class FakeStore:
        def __init__(self, _database_path):
            self.status = None

        def get_app_settings(self):
            return {"hotkey": "CTRL+SHIFT+D"}

        def set_hotkey_status(self, status):
            self.status = status

    class FakeUser32:
        def __init__(self):
            self.unregistered = False
            self.messages = 0

        def RegisterHotKey(self, _window, hotkey_id, modifiers, virtual_key):
            assert hotkey_id == 0x504F45
            assert modifiers & 0x0002
            assert modifiers & 0x0004
            assert virtual_key == ord("D")
            return 1

        def GetMessageW(self, message_pointer, _window, _minimum, _maximum):
            self.messages += 1
            if self.messages == 1:
                message = message_pointer._obj
                message.message = 0x0312
                message.wParam = 0x504F45
                return 1
            return 0

        def UnregisterHotKey(self, _window, hotkey_id):
            assert hotkey_id == 0x504F45
            self.unregistered = True
            return 1

    fake_store = FakeStore(tmp_path / "market.db")
    user32 = FakeUser32()
    monkeypatch.setattr(
        config.Settings, "from_env", lambda: SimpleNamespace(database_path=tmp_path / "market.db")
    )
    monkeypatch.setattr(storage, "MarketStore", lambda _path: fake_store)
    monkeypatch.setattr(ingame_companion.sys, "platform", "win32")
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(user32=user32), raising=False)
    monkeypatch.setattr(
        ingame_companion, "_read_windows_clipboard", lambda: "Rarity: Rare\\nDoom Grip"
    )
    opened = []
    monkeypatch.setattr(ingame_companion.webbrowser, "open", opened.append)

    ingame_companion.run_hotkey_listener()

    assert fake_store.status == "registered"
    assert len(opened) == 1
    assert opened[0].startswith("http://127.0.0.1:8765/?price_check=")
    assert "Doom%20Grip" in opened[0]
    assert user32.unregistered is True


def test_hotkey_listener_marks_registration_conflict(monkeypatch, tmp_path):
    import ctypes
    from types import SimpleNamespace

    from poe2_market_terminal import config, ingame_companion, storage

    class FakeStore:
        def __init__(self, _database_path):
            self.status = None

        def get_app_settings(self):
            return {"hotkey": "CTRL+SHIFT+D"}

        def set_hotkey_status(self, status):
            self.status = status

    class FakeUser32:
        def RegisterHotKey(self, *_args):
            return 0

    fake_store = FakeStore(tmp_path / "market.db")
    monkeypatch.setattr(
        config.Settings, "from_env", lambda: SimpleNamespace(database_path=tmp_path / "market.db")
    )
    monkeypatch.setattr(storage, "MarketStore", lambda _path: fake_store)
    monkeypatch.setattr(ingame_companion.sys, "platform", "win32")
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(user32=FakeUser32()), raising=False)

    ingame_companion.run_hotkey_listener()

    assert fake_store.status == "conflict"


def test_windows_clipboard_reads_unicode_with_pointer_sized_handles(monkeypatch):
    import ctypes
    from types import SimpleNamespace

    from poe2_market_terminal import ingame_companion

    class Api:
        def __init__(self, callback):
            self.callback = callback
            self.argtypes = None
            self.restype = None

        def __call__(self, *args):
            return self.callback(*args)

    buffer = ctypes.create_unicode_buffer("Rarity: Rare\\nDoom Grip")
    clipboard_handle = 0x123456789
    unlocked = []
    closed = []
    user32 = SimpleNamespace(
        OpenClipboard=Api(lambda _owner: 1),
        GetClipboardData=Api(lambda format_id: clipboard_handle if format_id == 13 else 0),
        CloseClipboard=Api(lambda: closed.append(True) or 1),
    )
    kernel32 = SimpleNamespace(
        GlobalLock=Api(
            lambda handle: ctypes.addressof(buffer) if handle == clipboard_handle else 0
        ),
        GlobalUnlock=Api(lambda handle: unlocked.append(handle) or 1),
    )
    monkeypatch.setattr(
        ctypes, "windll", SimpleNamespace(user32=user32, kernel32=kernel32), raising=False
    )

    assert ingame_companion._read_windows_clipboard() == "Rarity: Rare\\nDoom Grip"
    assert user32.GetClipboardData.restype is ctypes.c_void_p
    assert kernel32.GlobalLock.restype is ctypes.c_void_p
    assert unlocked == [clipboard_handle]
    assert closed == [True]


def test_windows_clipboard_returns_empty_when_clipboard_cannot_be_opened(monkeypatch):
    import ctypes
    from types import SimpleNamespace

    from poe2_market_terminal import ingame_companion

    class Api:
        def __init__(self, callback):
            self.callback = callback

        def __call__(self, *args):
            return self.callback(*args)

    closed = []
    user32 = SimpleNamespace(
        OpenClipboard=Api(lambda _owner: 0),
        GetClipboardData=Api(lambda _format: 1),
        CloseClipboard=Api(lambda: closed.append(True) or 1),
    )
    kernel32 = SimpleNamespace(
        GlobalLock=Api(lambda _handle: 1),
        GlobalUnlock=Api(lambda _handle: 1),
    )
    monkeypatch.setattr(
        ctypes, "windll", SimpleNamespace(user32=user32, kernel32=kernel32), raising=False
    )

    assert ingame_companion._read_windows_clipboard() == ""
    assert closed == []
