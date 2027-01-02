from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.storage import MarketStore


def test_price_scenarios_api_returns_source_and_price_kind_isolated_history(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "price-scenarios-api.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    now = datetime.now(UTC)

    for index, price in enumerate([10, 11, 10, 12, 12, 15]):
        store.add_observation(
            MarketObservation(
                source="primary-feed",
                league="Standard",
                item_name="Chaos Orb",
                category=MarketCategory.CURRENCY,
                price_amount=price,
                price_currency="Divine",
                price_kind=PriceKind.LISTING,
                observed_at=now - timedelta(hours=5 - index),
            )
        )
    for index, price in enumerate([20, 21, 22, 23, 24, 25]):
        store.add_observation(
            MarketObservation(
                source="primary-feed",
                league="Standard",
                item_name="Chaos Orb",
                category=MarketCategory.CURRENCY,
                price_amount=price,
                price_currency="Divine",
                price_kind=PriceKind.COMPLETED_TRADE,
                observed_at=now - timedelta(hours=5 - index),
            )
        )
    for index in range(6):
        store.add_observation(
            MarketObservation(
                source="other-feed",
                league="Standard",
                item_name="Chaos Orb",
                category=MarketCategory.CURRENCY,
                price_amount=100 + index,
                price_currency="Divine",
                observed_at=now - timedelta(hours=5 - index),
            )
        )

    response = client.get("/api/market/price-scenarios?league=Standard")

    assert response.status_code == 200
    payload = response.json()
    assert payload["league"] == "Standard"
    assert payload["scenario_count"] == 3
    assert {row["source"] for row in payload["scenarios"]} == {"primary-feed", "other-feed"}
    assert {row["price_kind"] for row in payload["scenarios"]} == {
        "listing",
        "completed_trade",
    }
    assert all(row["observations"] == 6 for row in payload["scenarios"])
    assert "not forecasts" in payload["limitations"][0].lower()


def test_price_scenarios_api_rejects_invalid_query_parameters(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "store", MarketStore(tmp_path / "price-scenarios-invalid.db"))
    client = TestClient(main.app)

    invalid_age = client.get("/api/market/price-scenarios?league=Standard&max_age_hours=0")
    invalid_samples = client.get("/api/market/price-scenarios?league=Standard&min_samples=2")
    invalid_limit = client.get("/api/market/price-scenarios?league=Standard&limit=0")

    assert invalid_age.status_code == 422
    assert invalid_samples.status_code == 422
    assert invalid_limit.status_code == 422


def test_price_scenarios_api_returns_empty_result_when_no_history_qualifies(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "store", MarketStore(tmp_path / "price-scenarios-empty.db"))

    response = TestClient(main.app).get("/api/market/price-scenarios?league=Standard")

    assert response.status_code == 200
    assert response.json()["scenario_count"] == 0
    assert response.json()["scenarios"] == []
