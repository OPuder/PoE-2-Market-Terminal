from poe2_market_terminal.market import MarketObservation
from poe2_market_terminal.storage import MarketStore


def test_store_round_trip(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    observation = MarketObservation(
        source="test",
        league="Standard",
        item_name="Divine Orb",
        price_amount=1.2,
        price_currency="Divine",
    )
    inserted_id = store.add_observation(observation)

    assert inserted_id > 0
    assert store.count() == 1
    loaded = store.recent_observations()[0]
    assert loaded.item_name == "Divine Orb"
    assert loaded.price_amount == 1.2
    assert loaded.source == "test"


def test_player_profile_starts_unconfigured_and_persists_inventory(tmp_path):
    store = MarketStore(tmp_path / "market.db")

    initial = store.get_player_profile()
    assert initial["configured"] is False
    assert initial["divine_orbs"] == 0
    assert initial["exalted_orbs"] == 0
    assert initial["chaos_orbs"] == 0

    saved = store.save_player_profile(12, 345, 6789)
    assert saved["configured"] is True
    assert saved["divine_orbs"] == 12
    assert saved["exalted_orbs"] == 345
    assert saved["chaos_orbs"] == 6789

    reopened = MarketStore(tmp_path / "market.db")
    assert reopened.get_player_profile() == saved


def test_player_profile_can_be_updated(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    store.save_player_profile(1, 2, 3)

    updated = store.save_player_profile(4, 5, 6)

    assert updated["divine_orbs"] == 4
    assert updated["exalted_orbs"] == 5
    assert updated["chaos_orbs"] == 6


def test_store_migrates_legacy_price_alerts_without_losing_existing_alerts(tmp_path):
    import sqlite3

    database = tmp_path / "legacy-market.db"
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            CREATE TABLE price_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_query TEXT NOT NULL,
                league TEXT NOT NULL,
                target_divine REAL NOT NULL,
                max_age_hours INTEGER NOT NULL DEFAULT 24,
                price_kind TEXT NOT NULL DEFAULT 'any',
                enabled INTEGER NOT NULL DEFAULT 1,
                armed INTEGER NOT NULL DEFAULT 1,
                expires_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            "INSERT INTO price_alerts (item_query, league, target_divine) VALUES (?, ?, ?)",
            ("Temporalis", "Standard", 12),
        )

    store = MarketStore(database)
    alerts = store.list_price_alerts()

    assert len(alerts) == 1
    assert alerts[0]["item_query"] == "Temporalis"
    assert alerts[0]["target_divine"] == 12
    assert alerts[0]["item_base"] == ""
    assert alerts[0]["item_family"] == ""
    assert alerts[0]["tier"] is None
    assert alerts[0]["mods"] == []
    assert alerts[0]["mods_match"] == "contains"

    reopened = MarketStore(database)
    assert reopened.list_price_alerts() == alerts
