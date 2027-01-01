from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from poe2_market_terminal import main
from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.storage import MarketStore


def test_alert_watchlist_exposes_latest_matching_observation_and_freshness(tmp_path, monkeypatch):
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


def test_currency_watch_api_isolates_currency_observations(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "currency-watch-api.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    response = client.post(
        "/api/alerts",
        json={
            "watch_type": "currency",
            "item_query": "Divine Orb",
            "league": "Standard",
            "target_divine": 1.5,
            "price_kind": "listing",
        },
    )
    assert response.status_code == 201
    assert response.json()["watch_type"] == "currency"
    store.add_observation(
        MarketObservation(
            source="unique-feed",
            league="Standard",
            item_name="Divine Orb",
            category=MarketCategory.UNIQUE,
            price_amount=1,
            price_currency="Divine",
            price_kind=PriceKind.LISTING,
        )
    )
    store.add_observation(
        MarketObservation(
            source="currency-feed",
            league="Standard",
            item_name="Divine Orb",
            category=MarketCategory.CURRENCY,
            price_amount=1,
            price_currency="Divine",
            price_kind=PriceKind.LISTING,
        )
    )
    events = client.get("/api/alerts/events").json()
    assert len(events) == 1 and events[0]["source"] == "currency-feed"


def test_currency_watch_exposes_native_quote_and_optional_divine_conversion(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "currency-watch-quote.db")
    monkeypatch.setattr(main, "store", store)
    alert = store.create_price_alert(
        item_query="Exalted Orb", league="Standard", target_divine=0.1, watch_type="currency"
    )
    store.add_observation(
        MarketObservation(
            source="currency-feed",
            league="Standard",
            item_name="Exalted Orb",
            category=MarketCategory.CURRENCY,
            price_amount=150,
            price_currency="Chaos",
            divine_value=0.08,
            price_kind=PriceKind.LISTING,
        )
    )
    result = next(
        item for item in TestClient(main.app).get("/api/alerts").json() if item["id"] == alert["id"]
    )
    assert result["last_observed"]["price_amount"] == 150
    assert result["last_observed"]["price_currency"] == "Chaos"
    assert result["last_observed"]["price_divine"] == 0.08
    assert result["last_observed"]["category"] == "currency"


def test_alert_event_read_api_updates_unread_filter_and_reports_missing_events(
    tmp_path, monkeypatch
):
    store = MarketStore(tmp_path / "alert-event-read-api.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    alert = store.create_price_alert(
        item_query="Temporalis",
        league="Standard",
        target_divine=10,
        max_age_hours=24,
    )

    def add_quote(price: float) -> None:
        store.add_observation(
            MarketObservation(
                source="test-feed",
                league="Standard",
                item_name="Temporalis",
                category=MarketCategory.UNIQUE,
                price_amount=price,
                price_currency="Divine",
                price_kind=PriceKind.LISTING,
                observed_at=datetime.now(UTC),
            )
        )

    add_quote(8)
    add_quote(11)  # Re-arm after the quote moves above the target.
    add_quote(7)
    events = client.get("/api/alerts/events").json()
    assert len(events) == 2
    assert all(event["read"] is False for event in events)

    first_event_id = events[0]["id"]
    marked = client.post(f"/api/alerts/events/{first_event_id}/read")
    assert marked.status_code == 200
    assert marked.json() == {"read": True}

    unread = client.get("/api/alerts/events?unread_only=true")
    assert unread.status_code == 200
    assert len(unread.json()) == 1
    assert unread.json()[0]["id"] != first_event_id

    refreshed = client.get("/api/alerts/events").json()
    first = next(event for event in refreshed if event["id"] == first_event_id)
    assert first["read"] is True
    assert first["alert_id"] == alert["id"]

    missing = client.post("/api/alerts/events/999999/read")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Alert event not found."


def test_unread_alert_event_count_is_not_limited_by_history_page_size(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "alert-unread-count.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)
    alert = store.create_price_alert(
        item_query="Temporalis",
        league="Standard",
        target_divine=10,
        max_age_hours=24,
    )

    def add_quote(price: float) -> None:
        store.add_observation(
            MarketObservation(
                source="test-feed",
                league="Standard",
                item_name="Temporalis",
                category=MarketCategory.UNIQUE,
                price_amount=price,
                price_currency="Divine",
                price_kind=PriceKind.LISTING,
                observed_at=datetime.now(UTC),
            )
        )

    for index in range(101):
        add_quote(8)
        add_quote(11)
    assert len(client.get("/api/alerts/events?limit=100").json()) == 100
    count = client.get("/api/alerts/events/unread-count")
    assert count.status_code == 200
    assert count.json() == {"unread_count": 101}
    assert store.list_price_alerts()[0]["id"] == alert["id"]


def test_alert_api_lifecycle_pause_resume_expiry_and_delete_cascade(tmp_path, monkeypatch):
    store = MarketStore(tmp_path / "alert-lifecycle-api.db")
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app)

    created = client.post(
        "/api/alerts",
        json={
            "item_query": "Temporalis",
            "league": "Standard",
            "target_divine": 10,
            "max_age_hours": 24,
            "expires_in_days": 1,
        },
    )
    assert created.status_code == 201
    alert_id = created.json()["id"]

    def add_quote(price: float) -> None:
        store.add_observation(
            MarketObservation(
                source="test-feed",
                league="Standard",
                item_name="Temporalis",
                category=MarketCategory.UNIQUE,
                price_amount=price,
                price_currency="Divine",
                price_kind=PriceKind.LISTING,
                observed_at=datetime.now(UTC),
            )
        )

    add_quote(8)
    assert len(client.get("/api/alerts/events").json()) == 1

    paused = client.patch(f"/api/alerts/{alert_id}", json={"enabled": False})
    assert paused.status_code == 200
    assert paused.json()["enabled"] is False
    add_quote(7)
    assert len(client.get("/api/alerts/events").json()) == 1

    resumed = client.patch(f"/api/alerts/{alert_id}", json={"enabled": True})
    assert resumed.status_code == 200
    assert resumed.json()["armed"] is True
    add_quote(7)
    assert len(client.get("/api/alerts/events").json()) == 2

    deleted = client.delete(f"/api/alerts/{alert_id}")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}
    assert client.get("/api/alerts").json() == []
    assert client.get("/api/alerts/events").json() == []

    expiring = client.post(
        "/api/alerts",
        json={
            "item_query": "Temporalis",
            "league": "Standard",
            "target_divine": 10,
            "expires_in_days": 1,
        },
    )
    assert expiring.status_code == 201
    expired_id = expiring.json()["id"]
    with store._connect() as connection:
        connection.execute(
            "UPDATE price_alerts SET expires_at = ? WHERE id = ?",
            ((datetime.now(UTC) - timedelta(seconds=1)).isoformat(), expired_id),
        )

    add_quote(6)
    expired = next(
        item for item in client.get("/api/alerts").json() if item["id"] == expired_id
    )
    assert expired["enabled"] is False
    assert client.get("/api/alerts/events").json() == []
