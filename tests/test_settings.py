import pytest
from fastapi.testclient import TestClient

from poe2_market_terminal.ingame_companion import normalize_hotkey, parse_hotkey
from poe2_market_terminal.main import app
from poe2_market_terminal.storage import MarketStore


def test_hotkey_normalizes_modifier_order_and_key():
    assert normalize_hotkey("shift+ctrl+d") == "CTRL+SHIFT+D"
    modifiers, virtual_key = parse_hotkey("CTRL+SHIFT+D")
    assert modifiers & 0x0002
    assert modifiers & 0x0004
    assert modifiers & 0x4000
    assert virtual_key == ord("D")


@pytest.mark.parametrize("value", ["D", "CTRL+D+F", "CTRL+CTRL+D", "CTRL+SHIFT+F13", "ALT+"])
def test_hotkey_rejects_unsupported_or_ambiguous_shortcuts(value):
    with pytest.raises(ValueError):
        normalize_hotkey(value)


def test_app_settings_persist_and_hotkey_change_requires_restart(tmp_path):
    store = MarketStore(tmp_path / "settings.db")
    defaults = store.get_app_settings()
    assert defaults["league_selection"] == "current"
    assert defaults["game_mode"] == "softcore"
    assert defaults["hotkey"] == "CTRL+SHIFT+D"
    assert defaults["experience_mode"] == "guided"
    assert defaults["league_start_guide_enabled"] is True

    saved = store.save_app_settings(
        league_selection="Standard",
        game_mode="hardcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=False,
        sound_enabled=True,
        experience_mode="pro",
        league_start_guide_enabled=False,
    )
    assert saved["league_selection"] == "Standard"
    assert saved["game_mode"] == "hardcore"
    assert saved["notifications_enabled"] is False
    assert saved["experience_mode"] == "pro"
    assert saved["league_start_guide_enabled"] is False

    changed = store.save_app_settings(
        league_selection="Standard",
        game_mode="hardcore",
        hotkey="ALT+Q",
        notifications_enabled=False,
        sound_enabled=False,
    )
    assert changed["hotkey"] == "ALT+Q"
    assert changed["hotkey_status"] == "restart_required"
    assert MarketStore(tmp_path / "settings.db").get_app_settings()["hotkey"] == "ALT+Q"


def test_settings_api_saves_selected_league_and_mode(tmp_path, monkeypatch):
    from poe2_market_terminal import main

    store = MarketStore(tmp_path / "settings-api.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(app)

    response = client.put(
        "/api/settings",
        json={
            "league_selection": "Standard",
            "game_mode": "hardcore",
            "hotkey": "ALT+Q",
            "notifications_enabled": True,
            "sound_enabled": False,
            "experience_mode": "pro",
            "league_start_guide_enabled": False,
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["active_league"] == "Standard"
    assert result["game_mode"] == "hardcore"
    assert result["hotkey"] == "ALT+Q"
    assert result["sound_enabled"] is False
    assert result["experience_mode"] == "pro"
    assert result["league_start_guide_enabled"] is False


def test_schema_v2_settings_migrate_to_guided_defaults_without_losing_preferences(tmp_path):
    import sqlite3

    database = tmp_path / "schema-v2-settings.db"
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            CREATE TABLE app_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                league_selection TEXT NOT NULL,
                game_mode TEXT NOT NULL,
                hotkey TEXT NOT NULL,
                notifications_enabled INTEGER NOT NULL DEFAULT 1,
                sound_enabled INTEGER NOT NULL DEFAULT 1,
                hotkey_status TEXT NOT NULL DEFAULT 'registered',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            """
            INSERT INTO app_settings (
                id, league_selection, game_mode, hotkey,
                notifications_enabled, sound_enabled
            ) VALUES (1, 'Standard', 'hardcore', 'ALT+Q', 0, 1)
            """
        )
        connection.execute("PRAGMA user_version = 2")

    upgraded = MarketStore(database)
    settings = upgraded.get_app_settings()
    assert settings["league_selection"] == "Standard"
    assert settings["game_mode"] == "hardcore"
    assert settings["hotkey"] == "ALT+Q"
    assert settings["notifications_enabled"] is False
    assert settings["sound_enabled"] is True
    assert settings["experience_mode"] == "guided"
    assert settings["league_start_guide_enabled"] is True
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 5


def test_settings_api_rejects_unknown_experience_mode(tmp_path, monkeypatch):
    from poe2_market_terminal import main

    monkeypatch.setattr(main, "store", MarketStore(tmp_path / "invalid-mode.db"))
    response = TestClient(main.app).put(
        "/api/settings",
        json={
            "league_selection": "current",
            "game_mode": "softcore",
            "hotkey": "CTRL+SHIFT+D",
            "experience_mode": "automatic-ai",
        },
    )
    assert response.status_code == 422
