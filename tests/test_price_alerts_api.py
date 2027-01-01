from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.storage import MarketStore


def test_alert_watchlist_exposes_latest_matching_observation_and_freshness(
    tmp_path, monkeypatch
):
    store = MarketStore(tmp_path / "watchlist-api.db")
    monkeypatch.setattr(main, "store", store)
    alert = store.create_price_alert(
        item_query="Doom Grip",
        league="Standard",
        target_divine=10,
        max_age_hours=24,
        item_base="Expert Ring",
        item_family="equipment",
        tier=15,
        mods=["+120 to maximum Life"],
        mods_match="contains",
    )
    now = datetime.now(UTC)
    records = [
        ("wrong league", "Hardcore", PriceKind.LISTING, 1, now),
        ("estimate", "Standard", PriceKind.ESTIMATE, 2, now),
        ("wrong base", "Standard", PriceKind.LISTING, 3, now),
        ("stale match", "Standard", PriceKind.COMPLETED_TRADE, 8, now - timedelta(days=3)),
        ("fresh listing", "Standard", PriceKind.LISTING, 12, now - timedelta(hours=2)),
    ]
    for source, league, kind, price, observed_at in records:
        store.add_observation(
            MarketObservation(
                source=source,
                league=league,
                item_name="Doom Grip",
                category=MarketCategory.RARE,
                price_amount=price,
                price_currency="Divine",
                item_base="Other Ring" if source == "wrong base" else "Expert Ring",
                item_family="equipment",
                tier=15,
                mods=["+120 to maximum Life"],
                price_kind=kind,
                observed_at=observed_at,
            )
        )

    response = TestClient(main.app).get("/api/alerts")
    assert response.status_code == 200
    result = next(item for item in response.json() if item["id"] == alert["id"])
    assert result["last_observed"]["source"] == "fresh listing"
    assert result["last_observed"]["price_divine"] == 12
    assert result["last_observed"]["freshness"] == "fresh"
    assert result["last_observed"]["price_kind"] == "listing"

    store.add_observation(
        MarketObservation(
            source="fresh but above target",
            league="Standard",
            item_name="Doom Grip",
            category=MarketCategory.RARE,
            price_amount=25,
            price_currency="Divine",
            item_base="Expert Ring",
            item_family="equipment",
            tier=15,
            mods=["+120 to maximum Life"],
            price_kind=PriceKind.LISTING,
            observed_at=datetime.now(UTC) - timedelta(minutes=5),
        )
    )
    refreshed = TestClient(main.app).get("/api/alerts").json()
    result = next(item for item in refreshed if item["id"] == alert["id"])
    assert result["last_observed"]["source"] == "fresh but above target"
    assert result["last_observed"]["price_divine"] == 25
