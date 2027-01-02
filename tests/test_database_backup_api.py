from dataclasses import replace
from types import SimpleNamespace

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.main import app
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


def test_restore_rejects_malformed_content_length_without_touching_database(
    tmp_path, monkeypatch
):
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
