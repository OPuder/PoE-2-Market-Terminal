from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.config import RiskProfile, Settings
from poe2_market_terminal.market import MarketCategory, MarketObservation
from poe2_market_terminal.mod_valuation import ModComboObservation
from poe2_market_terminal.poe_ninja import PoeNinjaRateLimitError
from poe2_market_terminal.storage import MarketStore
from poe2_market_terminal.worker import MarketBackgroundWorker


def make_settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path,
        database_path=tmp_path / "worker.db",
        league="Standard",
        refresh_seconds=3600,
        risk=RiskProfile(),
    )


class SuccessfulClient:
    def current_league(self):
        return "Standard"

    def collect(self, league):
        observation = MarketObservation(
            source="poe.ninja economy API",
            league=league,
            item_name="Dread Tablet",
            category=MarketCategory.TABLET,
            price_amount=2.0,
            price_currency="Divine",
        )
        combo = ModComboObservation(
            source="poe.ninja economy API",
            league=league,
            item_base="Precursor Tablet",
            item_name="Dread Tablet",
            item_family="tablet",
            mods=["Area contains an Expedition"],
            price_amount=2.0,
            price_currency="Divine",
        )
        return [observation], [combo], {"PrecursorTablets": 1}


def test_worker_persists_supported_market_snapshot(tmp_path):
    store = MarketStore(tmp_path / "worker.db")
    worker = MarketBackgroundWorker(store, make_settings(tmp_path), SuccessfulClient)

    result = worker.run_once()

    assert result["market_observations_added"] == 1
    assert result["mod_combinations_added"] == 1
    assert result["price_kind_counts"] == {"listing": 1}
    assert store.count() == 1
    assert store.mod_observation_count() == 1
    assert worker.status()["state"] == "idle"
    assert worker.status()["consecutive_failures"] == 0


def test_worker_reports_duplicate_snapshots_without_growing_history(tmp_path):
    observation = MarketObservation(
        source="poe.ninja economy API",
        league="Standard",
        item_name="Dread Tablet",
        category=MarketCategory.TABLET,
        price_amount=2.0,
        price_currency="Divine",
        observed_at="2027-01-01T12:00:00+00:00",
    )
    combination = ModComboObservation(
        source="poe.ninja economy API",
        league="Standard",
        item_base="Precursor Tablet",
        item_name="Dread Tablet",
        item_family="tablet",
        mods=["Area contains an Expedition"],
        price_amount=2.0,
        price_currency="Divine",
        observed_at="2027-01-01T12:00:00+00:00",
    )

    class RepeatedClient:
        def collect(self, league):
            return [observation], [combination], {"PrecursorTablets": 1}

    store = MarketStore(tmp_path / "duplicate-sync.db")
    worker = MarketBackgroundWorker(store, make_settings(tmp_path), RepeatedClient)

    first = worker.run_once()
    second = worker.run_once()

    assert first["market_observations_added"] == 1
    assert first["market_observations_duplicate"] == 0
    assert first["mod_combinations_added"] == 1
    assert first["mod_combinations_duplicate"] == 0
    assert second["market_observations_added"] == 0
    assert second["market_observations_duplicate"] == 1
    assert second["mod_combinations_added"] == 0
    assert second["mod_combinations_duplicate"] == 1
    assert store.count() == 1
    assert store.mod_observation_count() == 1


def test_worker_reports_mixed_price_kinds_without_collapsing_estimates(tmp_path):
    from poe2_market_terminal.market import PriceKind

    class MixedClient:
        def collect(self, league):
            return (
                [
                    MarketObservation(
                        source="poe.ninja economy API",
                        league=league,
                        item_name="Listed item",
                        price_amount=2,
                        price_currency="Divine",
                        price_kind=PriceKind.LISTING,
                    ),
                    MarketObservation(
                        source="poe.ninja economy API",
                        league=league,
                        item_name="Estimated unique",
                        price_amount=3,
                        price_currency="Divine",
                        price_kind=PriceKind.ESTIMATE,
                    ),
                    MarketObservation(
                        source="poe.ninja economy API",
                        league=league,
                        item_name="Currency exchange",
                        price_amount=0.1,
                        price_currency="Divine",
                        price_kind=PriceKind.COMPLETED_TRADE,
                    ),
                ],
                [],
                {"Currency": 1, "UniqueWeapons": 1},
            )

    worker = MarketBackgroundWorker(
        MarketStore(tmp_path / "price-kinds.db"),
        make_settings(tmp_path),
        MixedClient,
    )
    result = worker.run_once()
    assert result["price_kind_counts"] == {
        "listing": 1,
        "estimate": 1,
        "completed_trade": 1,
    }


def test_worker_honours_rate_limit_cooldown(tmp_path):
    class LimitedClient:
        def current_league(self):
            return "Standard"

        def collect(self, league):
            raise PoeNinjaRateLimitError("currency", 7200)

    worker = MarketBackgroundWorker(
        MarketStore(tmp_path / "limited.db"), make_settings(tmp_path), LimitedClient
    )

    with pytest.raises(PoeNinjaRateLimitError):
        worker.run_once()

    status = worker.status()
    assert status["state"] == "rate_limited"
    assert status["consecutive_failures"] == 1
    next_run = datetime.fromisoformat(status["next_run_at"])
    assert next_run >= datetime.now(UTC) + timedelta(seconds=7190)


def test_worker_applies_exponential_backoff_after_other_errors(tmp_path):
    class BrokenClient:
        def collect(self, league):
            raise RuntimeError("temporary network failure")

    worker = MarketBackgroundWorker(
        MarketStore(tmp_path / "broken.db"), make_settings(tmp_path), BrokenClient
    )

    with pytest.raises(RuntimeError):
        worker.run_once()

    status = worker.status()
    assert status["state"] == "error"
    assert status["consecutive_failures"] == 1
    next_run = datetime.fromisoformat(status["next_run_at"])
    assert next_run >= datetime.now(UTC) + timedelta(seconds=7190)


def test_worker_settings_enforce_hourly_minimum(monkeypatch, tmp_path):
    monkeypatch.setenv("POE2_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("POE2_REFRESH_SECONDS", "180")
    assert Settings.from_env().refresh_seconds == 3600


def test_worker_rejects_overlapping_manual_refresh(tmp_path):
    worker = MarketBackgroundWorker(
        MarketStore(tmp_path / "overlap.db"), make_settings(tmp_path), SuccessfulClient
    )
    worker._run_lock.acquire()
    try:
        with pytest.raises(RuntimeError, match="already running"):
            worker.run_once()
    finally:
        worker._run_lock.release()


def test_worker_uses_saved_league_selection_when_current_is_not_selected(monkeypatch, tmp_path):
    store = MarketStore(tmp_path / "league.db")
    monkeypatch.setattr(store, "get_app_settings", lambda: {"league_selection": "Hardcore"})

    class LeagueClient:
        def current_league(self):
            raise AssertionError("current league should not be queried")

        def collect(self, league):
            assert league == "Hardcore"
            return [], [], {}

    worker = MarketBackgroundWorker(
        store,
        replace(make_settings(tmp_path), league=None),
        LeagueClient,
    )

    result = worker.run_once()

    assert result["league"] == "Hardcore"


def test_worker_settings_league_override_takes_precedence_over_saved_selection(
    monkeypatch, tmp_path
):
    store = MarketStore(tmp_path / "league-override.db")
    monkeypatch.setattr(store, "get_app_settings", lambda: {"league_selection": "Hardcore"})

    class LeagueClient:
        def current_league(self):
            raise AssertionError("explicit settings league should take precedence")

        def collect(self, league):
            assert league == "Dawn of the Hunt"
            return [], [], {}

    worker = MarketBackgroundWorker(
        store,
        replace(make_settings(tmp_path), league="Dawn of the Hunt"),
        LeagueClient,
    )

    assert worker.run_once()["league"] == "Dawn of the Hunt"


def test_worker_success_rearms_status_after_previous_failure(tmp_path):
    class FlakyClient:
        attempts = 0

        def collect(self, league):
            self.attempts += 1
            if self.attempts == 1:
                raise RuntimeError("temporary failure")
            return [], [], {}

    client = FlakyClient()
    worker = MarketBackgroundWorker(
        MarketStore(tmp_path / "recovery.db"),
        make_settings(tmp_path),
        lambda: client,
    )

    with pytest.raises(RuntimeError):
        worker.run_once()
    assert worker.status()["consecutive_failures"] == 1

    worker.run_once()

    status = worker.status()
    assert status["state"] == "idle"
    assert status["consecutive_failures"] == 0
    assert status["last_error"] is None
    assert status["last_success_at"] is not None


def test_worker_caps_exponential_backoff_at_six_hours(tmp_path):
    class BrokenClient:
        def collect(self, league):
            raise RuntimeError("offline")

    worker = MarketBackgroundWorker(
        MarketStore(tmp_path / "backoff-cap.db"), make_settings(tmp_path), BrokenClient
    )

    for _ in range(5):
        with pytest.raises(RuntimeError):
            worker.run_once()

    status = worker.status()
    next_run = datetime.fromisoformat(status["next_run_at"])
    assert status["consecutive_failures"] == 5
    assert next_run <= datetime.now(UTC) + timedelta(hours=6, seconds=1)


def test_worker_start_is_idempotent_and_can_restart_after_stop(monkeypatch, tmp_path):
    threads = []

    class FakeThread:
        def __init__(self, *, target, name, daemon):
            self.target = target
            self.name = name
            self.daemon = daemon
            self.alive = False
            self.join_timeout = None
            threads.append(self)

        def is_alive(self):
            return self.alive

        def start(self):
            self.alive = True

        def join(self, timeout=None):
            self.join_timeout = timeout
            self.alive = False

    monkeypatch.setattr("poe2_market_terminal.worker.threading.Thread", FakeThread)
    worker = MarketBackgroundWorker(
        MarketStore(tmp_path / "lifecycle.db"), make_settings(tmp_path), SuccessfulClient
    )

    worker.start()
    worker.start()
    assert len(threads) == 1

    worker.stop()
    assert threads[0].join_timeout == 3
    assert worker.status()["state"] == "stopped"

    worker.start()
    assert len(threads) == 2
    worker.stop()


def test_worker_refresh_triggers_matching_price_alert(tmp_path):
    store = MarketStore(tmp_path / "worker-alert.db")
    store.create_price_alert(
        item_query="Dread Tablet",
        league="Standard",
        target_divine=3,
        max_age_hours=24,
    )
    worker = MarketBackgroundWorker(store, make_settings(tmp_path), SuccessfulClient)

    worker.run_once()

    events = store.list_price_alert_events()
    assert len(events) == 1
    assert events[0]["price_divine"] == 2.0
    assert events[0]["item_name"] == "Dread Tablet"


def test_worker_rate_limit_uses_refresh_interval_when_retry_hint_is_short(tmp_path):
    class LimitedClient:
        def current_league(self):
            return "Standard"

        def collect(self, league):
            raise PoeNinjaRateLimitError("currency", 60)

    worker = MarketBackgroundWorker(
        MarketStore(tmp_path / "short-cooldown.db"),
        make_settings(tmp_path),
        LimitedClient,
    )

    with pytest.raises(PoeNinjaRateLimitError):
        worker.run_once()

    next_run = datetime.fromisoformat(worker.status()["next_run_at"])
    assert next_run >= datetime.now(UTC) + timedelta(seconds=3590)


def test_worker_marks_partial_sync_without_hiding_category_errors(tmp_path):
    class PartialClient(SuccessfulClient):
        def __init__(self):
            self.last_collection_errors = {"Breach": "HTTP 500 Internal Server Error"}

    worker = MarketBackgroundWorker(
        MarketStore(tmp_path / "partial.db"), make_settings(tmp_path), PartialClient
    )

    result = worker.run_once()
    status = worker.status()

    assert result["partial"] is True
    assert result["category_errors"] == {"Breach": "HTTP 500 Internal Server Error"}
    assert status["state"] == "partial"
    assert "1 categories failed" in status["last_error"]
    assert status["last_success_at"] is not None


def test_partial_sync_api_returns_category_errors_and_worker_status(monkeypatch):
    partial_result = {
        "source": "poe.ninja economy API",
        "league": "Standard",
        "market_observations_added": 12,
        "mod_combinations_added": 3,
        "price_kind_counts": {},
        "categories": {"Currency": 12, "PrecursorTablets": 3},
        "category_errors": {"Breach": "HTTP 500 Internal Server Error"},
        "partial": True,
    }

    class PartialWorker:
        def run_once(self):
            return partial_result

        def status(self):
            return {
                "enabled": True,
                "state": "partial",
                "last_error": "Partial poe.ninja sync: 1 categories failed.",
                "last_result": partial_result,
                "last_success_at": "2027-01-01T00:00:00+00:00",
                "next_run_at": "2027-01-01T01:00:00+00:00",
            }

    monkeypatch.setattr(main, "market_worker", PartialWorker())
    client = TestClient(main.app)
    sync = client.post("/api/sources/poe-ninja/sync")
    assert sync.status_code == 200
    assert sync.json()["partial"] is True
    assert sync.json()["category_errors"] == partial_result["category_errors"]
    assert "price_kind" not in sync.json()
    assert sync.json()["price_kind_counts"] == {}

    status = client.get("/api/worker/status")
    assert status.status_code == 200
    assert status.json()["state"] == "partial"
    assert status.json()["last_result"]["category_errors"] == partial_result["category_errors"]


def test_sync_api_maps_provider_failure_to_gateway_error(monkeypatch):
    class BrokenWorker:
        def run_once(self):
            raise RuntimeError("poe.ninja HTTP 500 Internal Server Error")

    monkeypatch.setattr(main, "market_worker", BrokenWorker())
    response = TestClient(main.app).post("/api/sources/poe-ninja/sync")
    assert response.status_code == 502
    assert "HTTP 500" in response.json()["detail"]


def test_sync_api_returns_json_gateway_error_for_unexpected_worker_exception(monkeypatch):
    class BrokenWorker:
        def run_once(self):
            raise ValueError("database serialization failed")

    monkeypatch.setattr(main, "market_worker", BrokenWorker())
    response = TestClient(main.app).post("/api/sources/poe-ninja/sync")

    assert response.status_code == 502
    assert response.headers["content-type"].startswith("application/json")
    assert "database serialization failed" in response.json()["detail"]


def test_sync_api_preserves_rate_limit_retry_after(monkeypatch):
    class LimitedWorker:
        def run_once(self):
            raise PoeNinjaRateLimitError("Currency", 1800)

    monkeypatch.setattr(main, "market_worker", LimitedWorker())
    response = TestClient(main.app).post("/api/sources/poe-ninja/sync")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "1800"
    assert "rate limit" in response.json()["detail"]


def test_worker_stop_can_wait_for_full_background_exit(monkeypatch, tmp_path):
    threads = []

    class FakeThread:
        def __init__(self, *, target, name, daemon):
            self.alive = False
            self.join_timeout = "not-called"
            threads.append(self)

        def is_alive(self):
            return self.alive

        def start(self):
            self.alive = True

        def join(self, timeout=None):
            self.join_timeout = timeout
            self.alive = False

    monkeypatch.setattr("poe2_market_terminal.worker.threading.Thread", FakeThread)
    worker = MarketBackgroundWorker(
        MarketStore(tmp_path / "worker-stop-wait.db"),
        make_settings(tmp_path),
        SuccessfulClient,
    )
    worker.start()

    assert worker.stop(timeout=None) is True
    assert threads[0].join_timeout is None
    assert worker.status()["state"] == "stopped"


def test_manual_sync_returns_structured_json_error_when_provider_fails(monkeypatch):
    message = (
        "poe.ninja returned invalid JSON for exchange/current/overview "
        "(HTTP 500, content-type text/plain); response: Internal Server"
    )

    def fail_sync():
        raise RuntimeError(message)

    monkeypatch.setattr(main.market_worker, "start", lambda: None)
    monkeypatch.setattr(main.market_worker, "stop", lambda: True)
    monkeypatch.setattr(main.market_worker, "run_once", fail_sync)

    with TestClient(main.app) as client:
        response = client.post("/api/sources/poe-ninja/sync")

    assert response.status_code == 502
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["detail"] == message


def test_settings_api_league_change_flows_through_worker_into_market_api(monkeypatch, tmp_path):
    """Prove the saved league reaches the next sync and its persisted UI data."""
    store = MarketStore(tmp_path / "settings-worker-integration.db")
    monkeypatch.setattr(main, "store", store)

    class RecordingClient:
        def __init__(self):
            self.requested_leagues = []

        def collect(self, league):
            self.requested_leagues.append(league)
            observation = MarketObservation(
                source="poe.ninja economy API",
                league=league,
                item_name="League-specific Dread Tablet",
                category=MarketCategory.TABLET,
                price_amount=2.5,
                price_currency="Divine",
            )
            return [observation], [], {"PrecursorTablets": 1}

    provider = RecordingClient()
    worker = MarketBackgroundWorker(
        store,
        replace(make_settings(tmp_path), league=None),
        lambda: provider,
    )
    monkeypatch.setattr(main, "market_worker", worker)
    client = TestClient(main.app)

    saved = client.put(
        "/api/settings",
        json={
            "league_selection": "Hardcore",
            "game_mode": "hardcore",
            "hotkey": "CTRL+SHIFT+D",
            "notifications_enabled": True,
            "sound_enabled": True,
            "experience_mode": "guided",
            "league_start_guide_enabled": True,
        },
    )
    assert saved.status_code == 200
    assert saved.json()["active_league"] == "Hardcore"

    synced = client.post("/api/sources/poe-ninja/sync")
    assert synced.status_code == 200
    assert synced.json()["league"] == "Hardcore"
    assert provider.requested_leagues == ["Hardcore"]

    observations = client.get("/api/market/observations").json()
    assert len(observations) == 1
    assert observations[0]["league"] == "Hardcore"
    assert observations[0]["item_name"] == "League-specific Dread Tablet"


def test_worker_advances_only_exact_fresh_research_tasks(tmp_path):
    store = MarketStore(tmp_path / "research-worker.db")
    common = {
        "item_family": "tablet",
        "item_base": "Precursor Tablet",
        "tier": 15,
        "mods": ["Area contains an Expedition", "Area contains a Boss"],
        "league": "Standard",
    }
    exact = store.add_research_task(**common, priority=80)
    wrong_tier = store.add_research_task(**{**common, "tier": 14}, priority=70)
    wrong_mods = store.add_research_task(
        **{**common, "mods": ["Area contains a Breach"]}, priority=60
    )
    wrong_league = store.add_research_task(**{**common, "league": "Hardcore"}, priority=50)

    class ResearchClient:
        def collect(self, league):
            return (
                [],
                [
                    ModComboObservation(
                        source="poe.ninja economy API",
                        league=league,
                        item_base="Precursor Tablet",
                        item_name="Precursor Tablet of Expedition",
                        item_family="tablet",
                        tier=15,
                        mods=["area contains an expedition", "AREA CONTAINS A BOSS"],
                        price_amount=2.0,
                        price_currency="Divine",
                        price_kind="listing",
                        observed_at=datetime.now(UTC),
                    )
                ],
                {"PrecursorTablets": 1},
            )

    worker = MarketBackgroundWorker(store, make_settings(tmp_path), ResearchClient)
    result = worker.run_once()
    tasks = {task["id"]: task for task in store.list_research_tasks()}

    assert result["research_queue_updates"] == {"ready_for_review": 1, "stale": 0}
    assert tasks[exact["id"]]["status"] == "ready_for_review"
    assert tasks[wrong_tier["id"]]["status"] == "queued"
    assert tasks[wrong_mods["id"]]["status"] == "queued"
    assert tasks[wrong_league["id"]]["status"] == "queued"
    assert tasks[exact["id"]]["reviewed_at"] is None


def test_worker_does_not_promote_estimate_or_stale_research_observations(tmp_path):
    store = MarketStore(tmp_path / "research-worker-quality.db")
    task = store.add_research_task(
        item_family="tablet",
        item_base="Precursor Tablet",
        tier=15,
        mods=["Area contains an Expedition"],
        league="Standard",
    )
    now = datetime.now(UTC)

    class UnreliableClient:
        def collect(self, league):
            return (
                [],
                [
                    ModComboObservation(
                        source="estimate",
                        league=league,
                        item_base="Precursor Tablet",
                        item_family="tablet",
                        tier=15,
                        mods=["Area contains an Expedition"],
                        price_amount=2.0,
                        price_currency="Divine",
                        price_kind="estimate",
                        observed_at=now,
                    ),
                    ModComboObservation(
                        source="old listing",
                        league=league,
                        item_base="Precursor Tablet",
                        item_family="tablet",
                        tier=15,
                        mods=["Area contains an Expedition"],
                        price_amount=2.0,
                        price_currency="Divine",
                        price_kind="listing",
                        observed_at=now - timedelta(days=2),
                    ),
                ],
                {},
            )

    worker = MarketBackgroundWorker(store, make_settings(tmp_path), UnreliableClient)
    result = worker.run_once()

    assert result["research_queue_updates"] == {"ready_for_review": 0, "stale": 0}
    assert store.list_research_tasks()[0]["id"] == task["id"]
    assert store.list_research_tasks()[0]["status"] == "queued"


def test_research_queue_ready_status_becomes_stale_when_evidence_expires(tmp_path):
    store = MarketStore(tmp_path / "research-expiry.db")
    task = store.add_research_task(
        item_family="tablet",
        item_base="Precursor Tablet",
        tier=15,
        mods=["Area contains an Expedition"],
        league="Standard",
    )
    store.update_research_task(task["id"], status="ready_for_review")
    expired = store.refresh_research_tasks_from_observations(
        [],
        now=datetime.now(UTC) + timedelta(days=2),
    )
    refreshed = store.list_research_tasks()[0]

    assert expired == {"ready_for_review": 0, "stale": 1}
    assert refreshed["status"] == "stale"
    assert refreshed["reviewed_at"] is None


def test_partial_sync_does_not_mark_research_tasks_stale(tmp_path):
    store = MarketStore(tmp_path / "research-partial.db")
    task = store.add_research_task(
        item_family="tablet",
        item_base="Precursor Tablet",
        tier=15,
        mods=["Area contains an Expedition"],
        league="Standard",
    )
    store.update_research_task(task["id"], status="ready_for_review")

    class PartialResearchClient:
        def __init__(self):
            self.last_collection_errors = {"PrecursorTablets": "HTTP 503"}

        def collect(self, league):
            return [], [], {"Currency": 12}

    worker = MarketBackgroundWorker(store, make_settings(tmp_path), PartialResearchClient)
    result = worker.run_once()

    assert result["partial"] is True
    assert result["research_queue_updates"] == {"ready_for_review": 0, "stale": 0}
    assert store.list_research_tasks()[0]["status"] == "ready_for_review"
