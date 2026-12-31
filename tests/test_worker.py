from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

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
    assert store.count() == 1
    assert store.mod_observation_count() == 1
    assert worker.status()["state"] == "idle"
    assert worker.status()["consecutive_failures"] == 0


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
        def current_league(self):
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
    from poe2_market_terminal.config import Settings

    monkeypatch.setenv("POE2_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("POE2_REFRESH_SECONDS", "180")
    assert Settings.from_env().refresh_seconds == 3600
