from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.mod_valuation import ModComboObservation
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


def test_store_reopen_preserves_trading_settings_history_and_research(tmp_path):
    database = tmp_path / "restart-preservation.db"
    store = MarketStore(database)

    profile = store.save_player_profile(100, 0, 0)
    settings = store.save_app_settings(
        league_selection="Standard",
        game_mode="hardcore",
        hotkey="CTRL+SHIFT+F",
        notifications_enabled=True,
        sound_enabled=False,
    )
    store.set_hotkey_status("registered")
    risk = store.save_paper_risk_settings(
        preset="aggressive",
        reserve_mode="amount",
        reserve_value=25,
        max_position_divine=15,
        max_invested_divine=75,
        max_loss_per_position_divine=3,
        max_open_positions=8,
    )
    wallet = store.initialize_paper_wallet()
    store.execute_paper_trade(
        action="buy",
        item_name="Expert Crossbow",
        quantity=1,
        unit_price=8,
        price_currency="Divine",
        rates={"divine": 1},
    )
    alert = store.create_price_alert(
        item_query="Expert Crossbow",
        league="Standard",
        target_divine=10,
        price_kind="listing",
    )
    observation = MarketObservation(
        source="user verified",
        league="Standard",
        item_name="Expert Crossbow",
        category=MarketCategory.RARE,
        price_amount=8,
        price_currency="Divine",
        item_base="Expert Crossbow",
        item_family="equipment",
        mods=["Attack Speed"],
        price_kind=PriceKind.LISTING,
    )
    store.add_observation(observation)
    store.add_mod_observation(
        ModComboObservation(
            source="user verified",
            league="Standard",
            item_base="Expert Crossbow",
            item_name="Expert Crossbow",
            item_family="equipment",
            mods=["Attack Speed"],
            price_amount=8,
            price_currency="Divine",
            divine_value=8,
            price_kind=PriceKind.LISTING,
        )
    )
    task = store.add_research_task(
        item_family="equipment",
        item_base="Expert Crossbow",
        tier=1,
        mods=["Attack Speed"],
        league="Standard",
        priority=80,
        notes="Check exact mod combination",
    )
    recipe = store.save_crafting_recipe(
        "Crossbow test",
        {"item_base": "Expert Crossbow", "steps": ["essence", "check mods"]},
    )

    reopened = MarketStore(database)

    assert reopened.get_player_profile()["divine_orbs"] == profile["divine_orbs"] == 100
    reopened_settings = reopened.get_app_settings()
    assert reopened_settings["league_selection"] == settings["league_selection"] == "Standard"
    assert reopened_settings["hotkey"] == "CTRL+SHIFT+F"
    assert reopened_settings["hotkey_status"] == "registered"
    assert reopened_settings["sound_enabled"] is False
    assert reopened.get_paper_risk_settings()["preset"] == risk["preset"] == "aggressive"
    reopened_wallet = reopened.get_paper_wallet()
    assert reopened_wallet is not None
    assert reopened_wallet["initial_divine"] == wallet["initial_divine"] == 100
    assert reopened_wallet["divine_balance"] == 92
    assert len(reopened.paper_transactions()) == 1
    assert reopened.paper_transactions()[0]["total_divine"] == 8
    assert reopened.list_price_alerts()[0]["id"] == alert["id"]
    events = reopened.list_price_alert_events(unread_only=True)
    assert len(events) == 1
    assert events[0]["item_name"] == "Expert Crossbow"
    assert len(reopened.recent_observations()) == 1
    assert reopened.recent_observations()[0].item_name == "Expert Crossbow"
    assert reopened.mod_observation_count() == 1
    assert reopened.recent_mod_observations()[0].mods == ["Attack Speed"]
    reopened_tasks = reopened.list_research_tasks()
    assert len(reopened_tasks) == 1
    assert reopened_tasks[0]["id"] == task["id"]
    assert reopened_tasks[0]["notes"] == "Check exact mod combination"
    reopened_recipes = reopened.list_crafting_recipes()
    assert len(reopened_recipes) == 1
    assert reopened_recipes[0]["id"] == recipe["id"]
    assert reopened_recipes[0]["request"]["steps"] == ["essence", "check mods"]


def test_store_migrates_legacy_alerts_and_preserves_existing_events(tmp_path):
    import sqlite3

    database = tmp_path / "legacy-alert-history.db"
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
        connection.execute(
            """
            CREATE TABLE price_alert_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_id INTEGER NOT NULL REFERENCES price_alerts(id) ON DELETE CASCADE,
                observation_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                league TEXT NOT NULL,
                price_divine REAL NOT NULL,
                price_kind TEXT NOT NULL,
                source TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                read_at TEXT,
                UNIQUE(alert_id, observation_id)
            )
            """
        )
        connection.execute(
            """
            INSERT INTO price_alert_events (
                alert_id, observation_id, item_name, league, price_divine,
                price_kind, source, observed_at
            ) VALUES (1, 42, 'Temporalis', 'Standard', 10, 'listing',
                      'legacy import', '2026-12-31T12:00:00+00:00')
            """
        )

    store = MarketStore(database)

    alerts = store.list_price_alerts()
    events = store.list_price_alert_events(unread_only=True)
    assert len(alerts) == 1
    assert alerts[0]["item_query"] == "Temporalis"
    assert alerts[0]["mods"] == []
    assert alerts[0]["mods_match"] == "contains"
    assert len(events) == 1
    assert events[0]["alert_id"] == alerts[0]["id"]
    assert events[0]["item_name"] == "Temporalis"
    assert events[0]["price_divine"] == 10
    assert events[0]["source"] == "legacy import"
    assert events[0]["read"] is False

    reopened = MarketStore(database)
    assert reopened.list_price_alert_events(unread_only=True) == events
    assert reopened.mark_price_alert_event_read(events[0]["id"]) is True
    assert reopened.list_price_alert_events(unread_only=True) == []


def test_database_schema_version_is_set_and_initialization_is_idempotent(tmp_path):
    import sqlite3

    database = tmp_path / "versioned.db"
    first = MarketStore(database)
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
    first.save_player_profile(7, 8, 9)

    second = MarketStore(database)
    assert second.get_player_profile()["divine_orbs"] == 7
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1


def test_database_rejects_newer_schema_without_modifying_it(tmp_path):
    import sqlite3

    import pytest

    database = tmp_path / "future-schema.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE sentinel (value TEXT NOT NULL)")
        connection.execute("INSERT INTO sentinel VALUES ('keep')")
        connection.execute("PRAGMA user_version = 99")

    with pytest.raises(RuntimeError, match="newer than supported"):
        MarketStore(database)

    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 99
        assert connection.execute("SELECT value FROM sentinel").fetchone()[0] == "keep"


def test_database_backup_and_restore_preserve_data_and_create_safety_copy(tmp_path):
    import sqlite3

    database = tmp_path / "market.db"
    backup = tmp_path / "backups" / "market.sqlite3"
    original = MarketStore(database)
    original.save_player_profile(123, 45, 678)
    original.save_app_settings(
        league_selection="Standard",
        game_mode="hardcore",
        hotkey="ALT+Q",
        notifications_enabled=False,
        sound_enabled=True,
    )
    original.initialize_paper_wallet()
    original.execute_paper_trade(
        action="buy",
        item_name="Temporalis",
        quantity=1,
        unit_price=9,
        price_currency="Divine",
        rates={"divine": 1},
    )
    original.create_price_alert(
        item_query="Temporalis",
        league="Standard",
        target_divine=12,
        price_kind="listing",
    )
    original.add_observation(
        MarketObservation(
            source="backup-test",
            league="Standard",
            item_name="Temporalis",
            category=MarketCategory.RARE,
            price_amount=9,
            price_currency="Divine",
            price_kind=PriceKind.LISTING,
        )
    )
    original.add_mod_observation(
        ModComboObservation(
            source="backup-test",
            league="Standard",
            item_base="Expert Regalia",
            item_name="Temporalis",
            item_family="equipment",
            mods=["maximum life"],
            price_amount=9,
            price_currency="Divine",
            divine_value=9,
            price_kind=PriceKind.LISTING,
        )
    )
    original.add_research_task(
        item_family="equipment",
        item_base="Expert Regalia",
        tier=1,
        mods=["maximum life"],
        league="Standard",
    )
    original.save_crafting_recipe("Backup recipe", {"steps": ["test"]})
    original.backup_to(backup)

    live = MarketStore(database)
    live.save_player_profile(1, 2, 3)
    live.add_observation(
        MarketObservation(
            source="after-backup",
            league="Standard",
            item_name="Temporary item",
            category=MarketCategory.RARE,
            price_amount=1,
            price_currency="Divine",
        )
    )

    safety = live.restore_from(backup)
    assert safety is not None and safety.is_file()
    restored = MarketStore(database)
    assert restored.get_player_profile()["divine_orbs"] == 123
    assert restored.get_player_profile()["chaos_orbs"] == 678
    assert restored.get_app_settings()["hotkey"] == "ALT+Q"
    assert restored.get_paper_wallet()["divine_balance"] == 114
    assert len(restored.paper_transactions()) == 1
    assert restored.count() == 1
    assert restored.recent_observations()[0].source == "backup-test"
    assert restored.mod_observation_count() == 1
    assert len(restored.list_research_tasks()) == 1
    assert len(restored.list_crafting_recipes()) == 1
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    with sqlite3.connect(safety) as connection:
        assert connection.execute("SELECT divine_orbs FROM player_profile").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM market_observations").fetchone()[0] == 2


def test_restore_rejects_invalid_backup_without_changing_live_database(tmp_path):
    import pytest

    database = tmp_path / "live.db"
    store = MarketStore(database)
    store.save_player_profile(77, 0, 0)
    invalid = tmp_path / "not-a-database.sqlite3"
    invalid.write_text("not sqlite", encoding="utf-8")

    with pytest.raises(ValueError, match="recognized|valid SQLite"):
        store.restore_from(invalid)
    assert MarketStore(database).get_player_profile()["divine_orbs"] == 77
    assert not list(tmp_path.glob("live.db.pre-restore-*.bak"))
