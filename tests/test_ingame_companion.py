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
