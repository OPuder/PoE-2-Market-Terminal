from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.market import MarketCategory, MarketObservation
from poe2_market_terminal.storage import MarketStore


def test_market_regime_api_summarizes_stored_listing_history(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "market-regime-api.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    now = datetime.now(UTC)
    for name, prices in (
        ("Rising Orb", [10, 10, 10, 10, 10, 12]),
        ("Falling Orb", [10, 10, 10, 10, 10, 8]),
    ):
        for index, price in enumerate(prices):
            store.add_observation(
                MarketObservation(
                    source="test-feed",
                    league="Standard",
                    item_name=name,
                    category=MarketCategory.CURRENCY,
                    price_amount=price,
                    price_currency="Chaos",
                    observed_at=now - timedelta(hours=5 - index),
                )
            )

    response = client.get("/api/market/regime?league=Standard")

    assert response.status_code == 200
    payload = response.json()
    assert payload["tracked_assets"] == 2
    assert payload["up"] == 1
    assert payload["down"] == 1
    assert payload["status"] == "mixed"
    assert payload["categories"][0]["tracked_assets"] == 2


def test_market_regime_api_rejects_invalid_minimum_samples(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "store", MarketStore(tmp_path / "market-regime-invalid.db"))

    response = TestClient(main.app).get("/api/market/regime?league=Standard&min_samples=2")

    assert response.status_code == 422
