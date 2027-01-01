from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.market import MarketCategory, MarketObservation
from poe2_market_terminal.storage import MarketStore


def test_scanner_api_returns_historical_price_deviation(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "scanner-api.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Standard",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )
    client = TestClient(main.app)
    start = datetime(2026, 12, 31, tzinfo=UTC)
    for hour, price in enumerate([10, 11, 9, 6]):
        store.add_observation(
            MarketObservation(
                source="test-feed",
                league="Standard",
                item_name="Example Unique",
                category=MarketCategory.UNIQUE,
                price_amount=price,
                price_currency="Divine",
                observed_at=start + timedelta(hours=hour),
            )
        )

    response = client.get("/api/scanner/opportunities?min_deviation_pct=15")

    assert response.status_code == 200
    result = response.json()
    assert result["count"] == 1
    assert result["opportunities"][0]["signal"] == "below_baseline"
    assert result["opportunities"][0]["deviation_pct"] == -40
    assert "not measurable" in result["arbitrage_status"].lower()


def test_scanner_api_rejects_invalid_threshold(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "scanner-invalid.db")
    monkeypatch.setattr(main, "store", store)
    store.save_app_settings(
        league_selection="Standard",
        game_mode="softcore",
        hotkey="CTRL+SHIFT+D",
        notifications_enabled=True,
        sound_enabled=True,
    )

    response = TestClient(main.app).get("/api/scanner/opportunities?min_deviation_pct=120")

    assert response.status_code == 422
