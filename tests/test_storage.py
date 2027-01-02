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


def test_repeated_identical_market_observation_is_idempotent(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    observation = MarketObservation(
        source="test",
        source_id="listing-123",
        league="Standard",
        item_name="Divine Orb",
        price_amount=1.2,
        price_currency="Divine",
        observed_at="2027-01-01T12:00:00+00:00",
    )

    first_id, first_inserted = store.add_observation_if_new(observation)
    second_id, second_inserted = store.add_observation_if_new(observation)

    assert first_inserted is True
    assert second_inserted is False
    assert first_id == second_id
    assert store.count() == 1


def test_repeated_identical_mod_observation_is_idempotent(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    observation = ModComboObservation(
        source="test",
        league="Standard",
        item_base="Expert Crossbow",
        item_name="Expert Crossbow",
        item_family="equipment",
        mods=["Attack Speed"],
        price_amount=8,
        price_currency="Divine",
        observed_at="2027-01-01T12:00:00+00:00",
    )

    first_id, first_inserted = store.add_mod_observation_if_new(observation)
    second_id, second_inserted = store.add_mod_observation_if_new(observation)

    assert first_inserted is True
    assert second_inserted is False
    assert first_id == second_id
    assert store.mod_observation_count() == 1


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
        rates={"divine": 1, "exalted": 0.1, "chaos": 0.01},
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
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 5
    first.save_player_profile(7, 8, 9)

    second = MarketStore(database)
    assert second.get_player_profile()["divine_orbs"] == 7
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 5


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
        rates={"divine": 1, "exalted": 0.1, "chaos": 0.01},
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


def test_store_upgrades_v016_database_without_losing_existing_trading_data(tmp_path):
    import sqlite3

    database = tmp_path / "v0.1.6-market.db"
    observation = MarketObservation(
        source="legacy v0.1.6",
        league="Standard",
        item_name="Divine Orb",
        price_amount=1,
        price_currency="Divine",
    )
    with sqlite3.connect(database) as connection:
        connection.executescript(
            """
            CREATE TABLE player_profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                divine_orbs REAL NOT NULL DEFAULT 0,
                exalted_orbs REAL NOT NULL DEFAULT 0,
                chaos_orbs REAL NOT NULL DEFAULT 0,
                configured INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE app_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                league_selection TEXT NOT NULL DEFAULT 'current',
                game_mode TEXT NOT NULL DEFAULT 'softcore',
                hotkey TEXT NOT NULL DEFAULT 'CTRL+SHIFT+D',
                notifications_enabled INTEGER NOT NULL DEFAULT 1,
                sound_enabled INTEGER NOT NULL DEFAULT 1,
                hotkey_status TEXT NOT NULL DEFAULT 'not_started',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE paper_wallet (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                initial_divine REAL NOT NULL,
                initial_exalted REAL NOT NULL,
                initial_chaos REAL NOT NULL,
                divine_balance REAL NOT NULL,
                exalted_balance REAL NOT NULL,
                chaos_balance REAL NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE paper_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL CHECK (action IN ('buy', 'sell')),
                item_name TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit_price REAL NOT NULL,
                price_currency TEXT NOT NULL,
                divine_rate REAL NOT NULL,
                total_divine REAL NOT NULL,
                realized_pnl_divine REAL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE market_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                source_id TEXT,
                league TEXT NOT NULL,
                item_name TEXT NOT NULL,
                category TEXT NOT NULL,
                price_amount REAL NOT NULL,
                price_currency TEXT NOT NULL,
                divine_value REAL,
                price_kind TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE INDEX idx_market_item_time
                ON market_observations (league, item_name, observed_at);
            CREATE TABLE mod_combo_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_base TEXT NOT NULL,
                league TEXT NOT NULL,
                source TEXT NOT NULL,
                price_amount REAL NOT NULL,
                price_currency TEXT NOT NULL,
                divine_value REAL,
                price_kind TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE INDEX idx_mod_combo_base_league_time
                ON mod_combo_observations (item_base, league, observed_at);
            INSERT INTO player_profile (id, divine_orbs, exalted_orbs, chaos_orbs, configured)
                VALUES (1, 21, 34, 567, 1);
            INSERT INTO app_settings (id, league_selection, game_mode, hotkey)
                VALUES (1, 'Standard', 'hardcore', 'ALT+Q');
            INSERT INTO paper_wallet (
                id, initial_divine, initial_exalted, initial_chaos,
                divine_balance, exalted_balance, chaos_balance
            ) VALUES (1, 21, 34, 567, 19, 34, 567);
            INSERT INTO paper_transactions (
                action, item_name, quantity, unit_price, price_currency,
                divine_rate, total_divine, realized_pnl_divine
            ) VALUES ('buy', 'Legacy item', 1, 2, 'Divine', 1, 2, NULL);
            """
        )
        connection.execute(
            """
            INSERT INTO market_observations (
                source, source_id, league, item_name, category, price_amount,
                price_currency, divine_value, price_kind, observed_at, payload
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                observation.source,
                observation.source_id,
                observation.league,
                observation.item_name,
                observation.category.value,
                observation.price_amount,
                observation.price_currency,
                observation.divine_value,
                observation.price_kind.value,
                observation.observed_at.isoformat(),
                observation.model_dump_json(),
            ),
        )
        connection.execute(
            """
            INSERT INTO mod_combo_observations (
                item_base, league, source, price_amount, price_currency,
                divine_value, price_kind, observed_at, payload
            ) VALUES ('Expert Regalia', 'Standard', 'legacy', 2, 'Divine',
                      2, 'listing', '2026-12-01T00:00:00+00:00', '{}')
            """
        )

    upgraded = MarketStore(database)

    assert upgraded.get_player_profile()["divine_orbs"] == 21
    assert upgraded.get_player_profile()["chaos_orbs"] == 567
    assert upgraded.get_app_settings()["league_selection"] == "Standard"
    assert upgraded.get_app_settings()["hotkey"] == "ALT+Q"
    assert upgraded.get_paper_wallet()["divine_balance"] == 19
    assert upgraded.paper_transactions()[0]["item_name"] == "Legacy item"
    assert upgraded.recent_observations()[0].source == "legacy v0.1.6"
    assert upgraded.mod_observation_count() == 1
    assert upgraded.list_research_tasks() == []
    assert upgraded.list_crafting_recipes() == []
    assert upgraded.get_paper_risk_settings()["preset"] == "balanced"
    assert upgraded.list_price_alerts() == []
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 5
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    assert {
        "mod_research_queue",
        "crafting_recipes",
        "paper_risk_settings",
        "price_alerts",
    } <= tables


def test_farm_research_runs_persist_update_and_delete(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    request = {
        "activity_name": "Breachstone",
        "league": "Standard",
        "runs_completed": 10,
        "duration_minutes": 60,
        "entry_cost_per_run_divine": 0.1,
        "additional_cost_total_divine": 0,
        "rewards": [
            {
                "name": "Splinter",
                "quantity": 100,
                "unit_value_divine": 0.01,
                "value_basis": "completed_trade",
                "source_note": "",
            }
        ],
    }
    result = {"total_cost_divine": 1.0, "net_result_divine": 0.0, "roi_pct": 0.0}
    created = store.create_farm_research_run(request, result)
    assert created["id"] > 0
    assert created["request"] == request
    assert store.list_farm_research_runs()[0]["result"] == result

    changed = {**request, "runs_completed": 12}
    changed_result = {**result, "net_result_divine": 0.2}
    updated = store.update_farm_research_run(created["id"], changed, changed_result)
    assert updated is not None
    assert updated["request"]["runs_completed"] == 12
    assert updated["net_result_divine"] == 0.2

    reopened = MarketStore(tmp_path / "market.db")
    assert reopened.list_farm_research_runs()[0]["request"]["runs_completed"] == 12
    assert reopened.delete_farm_research_run(created["id"]) is True
    assert reopened.delete_farm_research_run(created["id"]) is False
    assert reopened.list_farm_research_runs() == []


def test_store_upgrades_v3_database_without_losing_existing_market_data(tmp_path):
    import sqlite3

    database = tmp_path / "v3-market.db"
    store = MarketStore(database)
    store.save_player_profile(3, 4, 5)
    store.add_observation(
        MarketObservation(
            source="legacy v3",
            league="Standard",
            item_name="Divine Orb",
            price_amount=1.5,
            price_currency="Divine",
        )
    )

    # Version 3 predates persisted Farm Research runs.
    with sqlite3.connect(database) as connection:
        connection.execute("DROP TABLE farm_research_runs")
        connection.execute("PRAGMA user_version = 3")

    upgraded = MarketStore(database)
    assert upgraded.get_player_profile()["divine_orbs"] == 3
    assert upgraded.get_player_profile()["exalted_orbs"] == 4
    assert upgraded.get_player_profile()["chaos_orbs"] == 5
    assert upgraded.count() == 1
    assert upgraded.recent_observations()[0].source == "legacy v3"
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 5
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    assert "farm_research_runs" in tables


def test_paper_risk_settings_survive_store_restart_and_reject_invalid_values(tmp_path):
    database = tmp_path / "paper-risk-settings.db"
    store = MarketStore(database)
    saved = store.save_paper_risk_settings(
        preset="custom",
        reserve_mode="percent",
        reserve_value=32.5,
        max_position_divine=12.0,
        max_invested_divine=64.0,
        max_loss_per_position_divine=2.25,
        max_open_positions=6,
    )

    reopened = MarketStore(database)
    assert reopened.get_paper_risk_settings() == saved

    invalid_settings = (
        {"reserve_value": 101.0},
        {"max_position_divine": 65.0},
        {"max_invested_divine": 0.0},
        {"max_loss_per_position_divine": -0.1},
        {"max_open_positions": 0},
        {"reserve_value": float("nan")},
        {"reserve_value": float("inf")},
        {"max_position_divine": float("inf"), "max_invested_divine": float("inf")},
        {"max_loss_per_position_divine": float("nan")},
    )
    baseline = reopened.get_paper_risk_settings()
    for override in invalid_settings:
        values = {
            "preset": "custom",
            "reserve_mode": "percent",
            "reserve_value": 32.5,
            "max_position_divine": 12.0,
            "max_invested_divine": 64.0,
            "max_loss_per_position_divine": 2.25,
            "max_open_positions": 6,
            **override,
        }
        try:
            reopened.save_paper_risk_settings(**values)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Invalid risk settings were accepted: {override}")
        assert reopened.get_paper_risk_settings() == baseline


def test_retention_report_is_read_only_and_counts_only_observation_candidates(tmp_path):
    store = MarketStore(tmp_path / "retention.db")
    store.add_observation(
        MarketObservation(
            source="test",
            league="Standard",
            item_name="Old Divine Orb",
            price_amount=1.0,
            price_currency="Divine",
            observed_at="2025-01-01T00:00:00+00:00",
        )
    )

    report = store.data_retention_report(older_than_days=90)

    assert report["retention_days"] == 90
    assert report["deletion_performed"] is False
    assert report["policy"].startswith("Read-only preview")
    assert report["tables"]["market_observations"]["older_than_cutoff"] == 1
    assert report["tables"]["market_observations"]["retention_candidate"] is True
    assert report["tables"]["price_alert_events"]["older_than_cutoff"] == 0
    assert report["tables"]["price_alert_events"]["retention_candidate"] is False
    assert store.count() == 1


def test_retention_report_rejects_unsafe_age_values(tmp_path):
    store = MarketStore(tmp_path / "retention-validation.db")

    for invalid_age in (0, -1, 3651, True):
        try:
            store.data_retention_report(invalid_age)
        except (TypeError, ValueError):
            pass
        else:
            raise AssertionError(f"Invalid retention age was accepted: {invalid_age!r}")



def test_store_upgrades_v4_database_with_missing_settings_and_fx_columns(tmp_path):
    import sqlite3

    database = tmp_path / "v4-market.db"
    store = MarketStore(database)
    store.save_player_profile(21, 34, 567)
    store.add_observation(
        MarketObservation(
            source="legacy v4",
            league="Standard",
            item_name="Divine Orb",
            price_amount=1.25,
            price_currency="Divine",
        )
    )
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO app_settings (
                id, league_selection, game_mode, hotkey,
                notifications_enabled, sound_enabled
            ) VALUES (1, 'Standard', 'hardcore', 'ALT+Q', 1, 0)
            """
        )
        connection.execute(
            """
            INSERT INTO paper_transactions (
                action, item_name, quantity, unit_price, price_currency,
                divine_rate, total_divine
            ) VALUES ('buy', 'Legacy item', 1, 2, 'Divine', 1, 2)
            """
        )
        connection.execute("ALTER TABLE app_settings DROP COLUMN experience_mode")
        connection.execute(
            "ALTER TABLE app_settings DROP COLUMN league_start_guide_enabled"
        )
        for column in ("fx_source", "fx_price_kind", "fx_observed_at", "fx_league"):
            connection.execute(f"ALTER TABLE paper_transactions DROP COLUMN {column}")
        connection.execute("PRAGMA user_version = 4")

    upgraded = MarketStore(database)

    assert upgraded.get_player_profile()["divine_orbs"] == 21
    assert upgraded.get_player_profile()["chaos_orbs"] == 567
    assert upgraded.get_app_settings()["league_selection"] == "Standard"
    assert upgraded.get_app_settings()["game_mode"] == "hardcore"
    assert upgraded.get_app_settings()["hotkey"] == "ALT+Q"
    assert upgraded.get_app_settings()["experience_mode"] == "guided"
    assert upgraded.get_app_settings()["league_start_guide_enabled"] is True
    transaction = upgraded.paper_transactions()[0]
    assert transaction["item_name"] == "Legacy item"
    assert transaction["fx_source"] == "legacy/unknown"
    assert transaction["fx_price_kind"] == "unknown"
    assert transaction["fx_observed_at"] is None
    assert transaction["fx_league"] == ""
    assert upgraded.recent_observations()[0].source == "legacy v4"
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 5
