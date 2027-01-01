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



def test_market_regime_api_filters_non_comparable_and_stale_observations(tmp_path, monkeypatch):
    from poe2_market_terminal.market import PriceKind

    store = MarketStore(tmp_path / "market-regime-filtering.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    now = datetime.now(UTC)

    for index, price in enumerate([10, 10, 10, 10, 12]):
        store.add_observation(
            MarketObservation(
                source="primary-feed",
                league="Standard",
                item_name="Comparable Orb",
                category=MarketCategory.CURRENCY,
                price_amount=price,
                price_currency="Chaos",
                observed_at=now - timedelta(hours=4 - index),
            )
        )

    excluded = [
        MarketObservation(
            source="primary-feed",
            league="Hardcore",
            item_name="Comparable Orb",
            category=MarketCategory.CURRENCY,
            price_amount=99,
            price_currency="Chaos",
            observed_at=now,
        ),
        MarketObservation(
            source="secondary-feed",
            league="Standard",
            item_name="Comparable Orb",
            category=MarketCategory.CURRENCY,
            price_amount=99,
            price_currency="Chaos",
            observed_at=now,
        ),
        MarketObservation(
            source="primary-feed",
            league="Standard",
            item_name="Comparable Orb",
            category=MarketCategory.CURRENCY,
            price_amount=99,
            price_currency="Divine",
            observed_at=now,
        ),
        MarketObservation(
            source="primary-feed",
            league="Standard",
            item_name="Comparable Orb",
            category=MarketCategory.CURRENCY,
            price_amount=99,
            price_currency="Chaos",
            price_kind=PriceKind.ESTIMATE,
            observed_at=now,
        ),
        MarketObservation(
            source="primary-feed",
            league="Standard",
            item_name="Comparable Orb",
            category=MarketCategory.CURRENCY,
            price_amount=99,
            price_currency="Chaos",
            observed_at=now - timedelta(days=3),
        ),
        MarketObservation(
            source="primary-feed",
            league="Standard",
            item_name="Comparable Orb",
            category=MarketCategory.CURRENCY,
            price_amount=99,
            price_currency="Chaos",
            observed_at=now + timedelta(minutes=10),
        ),
    ]
    for item in excluded:
        store.add_observation(item)

    for index in range(3):
        store.add_observation(
            MarketObservation(
                source="primary-feed",
                league="Standard",
                item_name="Insufficient Orb",
                category=MarketCategory.CURRENCY,
                price_amount=10 + index,
                price_currency="Chaos",
                observed_at=now - timedelta(hours=2 - index),
            )
        )

    response = client.get("/api/market/regime?league=Standard")

    assert response.status_code == 200
    payload = response.json()
    assert payload["tracked_assets"] == 1
    assert payload["status"] == "broad_uptrend"
    asset = payload["assets"][0]
    assert asset["item_name"] == "Comparable Orb"
    assert asset["source"] == "primary-feed"
    assert asset["quote_currency"] == "Chaos"
    assert asset["sample_count"] == 5
    assert asset["change_pct"] == 20


def test_market_regime_api_rejects_invalid_freshness_window(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "store", MarketStore(tmp_path / "market-regime-age.db"))

    response = TestClient(main.app).get("/api/market/regime?league=Standard&max_age_hours=0")

    assert response.status_code == 422
