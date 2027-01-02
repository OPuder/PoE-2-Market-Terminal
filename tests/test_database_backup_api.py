import sqlite3
from dataclasses import replace
from types import SimpleNamespace

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.main import app
from poe2_market_terminal.market import MarketObservation
from poe2_market_terminal.storage import MarketStore


def _configure_backup_api(tmp_path, monkeypatch):
    database = tmp_path / "market.db"
    store = MarketStore(database)
    settings = replace(main.settings, data_dir=tmp_path, database_path=database)
    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(main, "settings", settings)
    monkeypatch.setattr(main, "market_worker", SimpleNamespace(is_running=False))
    return store, TestClient(app)


def test_backup_download_and_restore_api_round_trip_with_safety_copy(tmp_path, monkeypatch):
    store, client = _configure_backup_api(tmp_path, monkeypatch)
    store.save_player_profile(50, 20, 300)
    farm_request = {
        "activity_name": "Breachstone",
        "league": "Standard",
        "runs_completed": 5,
        "duration_minutes": 30,
        "entry_cost_per_run_divine": 0.1,
        "additional_cost_total_divine": 0,
        "rewards": [
            {
                "name": "Splinter",
                "quantity": 50,
                "unit_value_divine": 0.02,
                "value_basis": "completed_trade",
                "source_note": "",
            }
        ],
    }
    store.create_farm_research_run(farm_request, {"net_result_divine": 0.5})

    backup = client.get("/api/data/backup")
    assert backup.status_code == 200
    assert backup.headers["content-type"].startswith("application/vnd.sqlite3")
    assert backup.content.startswith(b"SQLite format 3")

    store.save_player_profile(1, 2, 3)
    response = client.post(
        "/api/data/restore",
        content=backup.content,
        headers={"content-type": "application/octet-stream"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "restored"
    assert result["safety_backup"]
    assert (tmp_path / "market.db").exists()
    assert (tmp_path / result["safety_backup"]).is_file()
    assert store.get_player_profile()["divine_orbs"] == 50
    assert store.get_player_profile()["chaos_orbs"] == 300
    restored_runs = store.list_farm_research_runs()
    assert len(restored_runs) == 1
    assert restored_runs[0]["activity_name"] == "Breachstone"
    assert restored_runs[0]["request"]["runs_completed"] == 5


def test_restore_api_rejects_invalid_file_without_changing_live_data(tmp_path, monkeypatch):
    store, client = _configure_backup_api(tmp_path, monkeypatch)
    store.save_player_profile(88, 0, 0)

    response = client.post(
        "/api/data/restore",
        content=b"not a sqlite database",
        headers={"content-type": "application/octet-stream"},
    )

    assert response.status_code == 422
    assert store.get_player_profile()["divine_orbs"] == 88
    assert not list((tmp_path / "backups").glob("market.db.pre-restore-*.bak"))


def test_restore_waits_for_worker_to_stop_before_replacing_database(tmp_path, monkeypatch):
    store, client = _configure_backup_api(tmp_path, monkeypatch)
    store.save_player_profile(42, 0, 0)
    backup = client.get("/api/data/backup")
    store.save_player_profile(7, 0, 0)

    calls = []

    class RunningWorker:
        is_running = True

        def stop(self, *, timeout):
            calls.append(("stop", timeout))
            return True

        def start(self):
            calls.append(("start",))

    monkeypatch.setattr(main, "market_worker", RunningWorker())
    response = client.post(
        "/api/data/restore",
        content=backup.content,
        headers={"content-type": "application/octet-stream"},
    )

    assert response.status_code == 200
    assert calls == [("stop", None), ("start",)]
    assert store.get_player_profile()["divine_orbs"] == 42


def test_retention_report_is_read_only_and_only_marks_market_observations_as_candidates(
    tmp_path, monkeypatch
):
    store, client = _configure_backup_api(tmp_path, monkeypatch)
    farm_request = {
        "activity_name": "Breachstone",
        "league": "Standard",
        "runs_completed": 5,
        "duration_minutes": 30,
        "entry_cost_per_run_divine": 0.1,
        "additional_cost_total_divine": 0,
        "rewards": [
            {
                "name": "Splinter",
                "quantity": 50,
                "unit_value_divine": 0.02,
                "value_basis": "completed_trade",
                "source_note": "",
            }
        ],
    }
    store.create_farm_research_run(farm_request, {"net_result_divine": 0.5})

    response = client.get("/api/data/retention?older_than_days=90")

    assert response.status_code == 200
    report = response.json()
    assert report["deletion_performed"] is False
    assert report["tables"]["farm_research_runs"]["rows"] == 1
    assert report["tables"]["farm_research_runs"]["retention_candidate"] is False
    assert report["tables"]["market_observations"]["retention_candidate"] is True
    assert report["tables"]["mod_combo_observations"]["retention_candidate"] is True
    assert report["tables"]["market_observations"]["referenced_by_alert_events"] == 0
    assert report["tables"]["market_observations"]["eligible_after_reference_check"] == 0
    assert report["cleanup_safety"]["mod_combo_observations_policy"] == "protected"
    assert store.list_farm_research_runs()[0]["activity_name"] == "Breachstone"


def test_retention_report_rejects_out_of_range_age(tmp_path, monkeypatch):
    _, client = _configure_backup_api(tmp_path, monkeypatch)

    response = client.get("/api/data/retention?older_than_days=0")

    assert response.status_code == 422


def test_restore_restarts_worker_when_validated_restore_fails(tmp_path, monkeypatch):
    store, client = _configure_backup_api(tmp_path, monkeypatch)
    store.save_player_profile(42, 0, 0)
    backup = client.get("/api/data/backup")
    calls = []

    class RunningWorker:
        is_running = True

        def stop(self, *, timeout):
            calls.append(("stop", timeout))
            return True

        def start(self):
            calls.append(("start",))

    def reject_restore(_source):
        raise ValueError("simulated schema validation failure")

    monkeypatch.setattr(main, "market_worker", RunningWorker())
    monkeypatch.setattr(store, "restore_from", reject_restore)
    response = client.post(
        "/api/data/restore",
        content=backup.content,
        headers={"content-type": "application/octet-stream"},
    )

    assert response.status_code == 422
    assert "schema validation failure" in response.json()["detail"]
    assert calls == [("stop", None), ("start",)]
    assert store.get_player_profile()["divine_orbs"] == 42


def test_restore_rejects_malformed_content_length_without_touching_database(tmp_path, monkeypatch):
    store, client = _configure_backup_api(tmp_path, monkeypatch)
    store.save_player_profile(73, 0, 0)

    response = client.post(
        "/api/data/restore",
        content=b"not a database",
        headers={
            "content-type": "application/octet-stream",
            "content-length": "not-a-number",
        },
    )

    assert response.status_code == 400
    assert store.get_player_profile()["divine_orbs"] == 73


def test_restore_api_migrates_v3_backup_and_preserves_existing_data(tmp_path, monkeypatch):
    store, client = _configure_backup_api(tmp_path, monkeypatch)
    store.save_player_profile(31, 42, 53)
    store.add_observation(
        MarketObservation(
            source="legacy v3",
            league="Standard",
            item_name="Divine Orb",
            price_amount=1.4,
            price_currency="Divine",
        )
    )
    backup = tmp_path / "legacy-v3.sqlite3"
    store.backup_to(backup)
    with sqlite3.connect(backup) as connection:
        connection.execute("DROP TABLE farm_research_runs")
        connection.execute("PRAGMA user_version = 3")

    store.save_player_profile(1, 2, 3)
    response = client.post(
        "/api/data/restore",
        content=backup.read_bytes(),
        headers={"content-type": "application/octet-stream"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "restored"
    assert store.get_player_profile()["divine_orbs"] == 31
    assert store.get_player_profile()["chaos_orbs"] == 53
    assert store.count() == 1
    assert store.recent_observations()[0].source == "legacy v3"
    with sqlite3.connect(store.database_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 5
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    assert "farm_research_runs" in tables


def test_retention_report_protects_old_observations_referenced_by_alert_events(
    tmp_path, monkeypatch
):
    from datetime import UTC, datetime, timedelta

    store, client = _configure_backup_api(tmp_path, monkeypatch)
    old_observation_id = store.add_observation(
        MarketObservation(
            source="test-feed",
            league="Standard",
            item_name="Referenced Unique",
            price_amount=1.0,
            price_currency="Divine",
            observed_at=datetime.now(UTC) - timedelta(days=120),
        )
    )
    alert = store.create_price_alert(
        item_query="Referenced Unique",
        league="Standard",
        target_divine=1.0,
    )
    with store._connect() as connection:
        connection.execute(
            """
            INSERT INTO price_alert_events (
                alert_id, observation_id, item_name, league, price_divine,
                price_kind, source, observed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                alert["id"],
                old_observation_id,
                "Referenced Unique",
                "Standard",
                1.0,
                "listing",
                "test-feed",
                (datetime.now(UTC) - timedelta(days=120)).isoformat(),
            ),
        )

    response = client.get("/api/data/retention?older_than_days=90")

    assert response.status_code == 200
    safety = response.json()["cleanup_safety"]
    assert safety["old_market_observations"] == 1
    assert safety["referenced_by_alert_events"] == 1
    assert safety["eligible_market_observations"] == 0
