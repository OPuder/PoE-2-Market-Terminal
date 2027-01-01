from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.market import MarketCategory, MarketObservation
from poe2_market_terminal.storage import MarketStore


def test_currency_pulse_api_returns_source_backed_signal(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "currency-pulse-api.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    now = datetime.now(UTC)
    for index, price in enumerate([10, 10, 10, 10, 10, 10, 8]):
        store.add_observation(
            MarketObservation(
                source="test-exchange-feed",
                league="Standard",
                item_name="Example Catalyst",
                category=MarketCategory.CURRENCY,
                price_amount=price,
                price_currency="Chaos",
                observed_at=now - timedelta(hours=7 - index),
            )
        )

    response = client.get("/api/market/currency-pulse?league=%20Standard%20")

    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 1
    assert payload["signals"][0]["signal"] == "buy_watch"
    assert payload["signals"][0]["item_name"] == "Example Catalyst"
    assert payload["signals"][0]["source"] == "test-exchange-feed"
    assert "not executable" in " ".join(payload["limitations"]).lower()


def test_currency_pulse_api_rejects_invalid_threshold(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "store", MarketStore(tmp_path / "currency-pulse-invalid.db"))
    response = TestClient(main.app).get(
        "/api/market/currency-pulse?league=Standard&min_change_pct=120"
    )
    assert response.status_code == 422


def test_currency_pulse_api_does_not_merge_sources_into_a_false_signal(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "currency-pulse-source-isolation.db")
    monkeypatch.setattr(main, "store", store)
    now = datetime.now(UTC)
    for hour in range(7, 0, -1):
        store.add_observation(
            MarketObservation(
                source="poe.ninja economy API",
                league="Standard",
                item_name="Chaos Orb",
                category=MarketCategory.CURRENCY,
                price_amount=10,
                price_currency="Divine",
                observed_at=now - timedelta(hours=hour),
            )
        )
    store.add_observation(
        MarketObservation(
            source="manual listing",
            league="Standard",
            item_name="Chaos Orb",
            category=MarketCategory.CURRENCY,
            price_amount=8,
            price_currency="Divine",
            observed_at=now,
        )
    )

    response = TestClient(main.app).get("/api/market/currency-pulse?league=Standard")

    assert response.status_code == 200
    signals = response.json()["signals"]
    assert len(signals) == 1
    assert signals[0]["source"] == "poe.ninja economy API"
    assert signals[0]["signal"] == "neutral"
