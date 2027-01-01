from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.market import MarketCategory, MarketObservation
from poe2_market_terminal.storage import MarketStore


def test_exchange_matrix_api_returns_pairwise_rates(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "exchange-matrix.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    now = datetime.now(UTC)
    for name, value in [("Exalted Orb", 0.18), ("Chaos Orb", 0.01)]:
        store.add_observation(
            MarketObservation(
                source="poe.ninja economy API",
                league="Standard",
                item_name=name,
                category=MarketCategory.CURRENCY,
                price_amount=value,
                price_currency="Divine Orb",
                observed_at=now - timedelta(minutes=5),
            )
        )

    response = client.get("/api/market/exchange-matrix?league=%20Standard%20")

    assert response.status_code == 200
    payload = response.json()
    assert payload["pair_count"] == 6
    rate = next(
        pair
        for pair in payload["pairs"]
        if pair["from_currency"] == "Exalted Orb" and pair["to_currency"] == "Chaos Orb"
    )
    assert rate["rate"] == 18
    assert rate["executable"] is False
    assert rate["source"] == "poe.ninja economy API"


def test_exchange_matrix_api_rejects_invalid_freshness(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "store", MarketStore(tmp_path / "exchange-matrix-invalid.db"))
    response = TestClient(main.app).get(
        "/api/market/exchange-matrix?league=Standard&max_age_hours=0"
    )
    assert response.status_code == 422
