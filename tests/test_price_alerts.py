from datetime import UTC, datetime, timedelta

from poe2_market_terminal.alerts import matches_price_alert
from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.storage import MarketStore


def make_observation(
    *,
    name: str = "Temporalis",
    price: float = 8,
    league: str = "Standard",
    kind: PriceKind = PriceKind.LISTING,
    age_hours: int = 0,
    item_base: str | None = None,
    item_family: str | None = None,
    tier: int | None = None,
    mods: list[str] | None = None,
) -> MarketObservation:
    return MarketObservation(
        source="test-feed",
        league=league,
        item_name=name,
        item_base=item_base,
        item_family=item_family,
        tier=tier,
        mods=mods or [],
        price_amount=price,
        price_currency="Divine",
        price_kind=kind,
        observed_at=datetime.now(UTC) - timedelta(hours=age_hours),
    )


def test_price_alert_fires_once_and_rearms_after_price_rises(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    alert = store.create_price_alert(
        item_query="temporalis",
        league="Standard",
        target_divine=10,
        max_age_hours=24,
    )

    store.add_observation(make_observation(price=9))
    store.add_observation(make_observation(price=8))
    events = store.list_price_alert_events()

    assert len(events) == 1
    assert events[0]["alert_id"] == alert["id"]
    assert events[0]["price_divine"] == 9
    assert store.list_price_alerts()[0]["armed"] is False

    store.add_observation(make_observation(price=11))
    assert store.list_price_alerts()[0]["armed"] is True
    store.add_observation(make_observation(price=9))
    assert len(store.list_price_alert_events()) == 2


def test_alert_ignores_wrong_league_estimates_unpriced_and_stale_observations(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    store.create_price_alert(
        item_query="temporalis",
        league="Standard",
        target_divine=10,
        max_age_hours=2,
    )

    store.add_observation(make_observation(league="Hardcore"))
    store.add_observation(make_observation(kind=PriceKind.ESTIMATE))
    store.add_observation(make_observation(age_hours=4))
    store.add_observation(
        MarketObservation(
            source="manual",
            league="Standard",
            item_name="Temporalis",
            price_amount=500,
            price_currency="Chaos",
            price_kind=PriceKind.LISTING,
        )
    )

    assert store.list_price_alert_events() == []


def test_paused_alert_does_not_fire_and_can_be_resumed(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    alert = store.create_price_alert(
        item_query="temporalis",
        league="Standard",
        target_divine=10,
    )
    store.update_price_alert(alert["id"], enabled=False)
    store.add_observation(make_observation(price=8))
    assert store.list_price_alert_events() == []

    store.update_price_alert(alert["id"], enabled=True)
    store.add_observation(make_observation(price=8))
    assert len(store.list_price_alert_events()) == 1


def test_alert_events_can_be_marked_read_and_alert_deleted(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    alert = store.create_price_alert(
        item_query="temporalis",
        league="Standard",
        target_divine=10,
    )
    store.add_observation(make_observation(price=8))
    event = store.list_price_alert_events()[0]
    assert event["read"] is False
    assert store.mark_price_alert_event_read(event["id"]) is True
    assert store.list_price_alert_events()[0]["read"] is True
    assert store.delete_price_alert(alert["id"]) is True
    assert store.list_price_alerts() == []
    assert store.list_price_alert_events() == []


def test_alert_created_after_existing_observation_does_not_replay_old_data(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    store.add_observation(make_observation(price=5))
    store.create_price_alert(item_query="temporalis", league="Standard", target_divine=10)
    assert store.list_price_alert_events() == []


def test_alert_requires_exact_base_family_tier_and_required_modifiers(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    store.create_price_alert(
        item_query="doom grip",
        league="Standard",
        target_divine=10,
        item_base="Expert Ring",
        item_family="equipment",
        tier=15,
        mods=["+120 to maximum Life", "+35% to Fire Resistance"],
        mods_match="contains",
    )
    store.add_observation(make_observation(name="Doom Grip", price=5))
    store.add_observation(
        make_observation(
            name="Doom Grip",
            price=8,
            item_base="Expert Ring",
            item_family="equipment",
            tier=15,
            mods=[
                "+120 to maximum Life",
                "+35% to Fire Resistance",
                "+28% to Lightning Resistance",
            ],
        )
    )
    assert len(store.list_price_alert_events()) == 1


def test_alert_exact_mod_mode_rejects_extra_modifiers_and_wrong_tier(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    store.create_price_alert(
        item_query="doom grip",
        league="Standard",
        target_divine=10,
        item_base="Expert Ring",
        item_family="equipment",
        tier=15,
        mods=["+120 to maximum Life"],
        mods_match="exact",
    )
    store.add_observation(
        make_observation(
            name="Doom Grip",
            price=5,
            item_base="Expert Ring",
            item_family="equipment",
            tier=14,
            mods=["+120 to maximum Life"],
        )
    )
    store.add_observation(
        make_observation(
            name="Doom Grip",
            price=5,
            item_base="Expert Ring",
            item_family="equipment",
            tier=15,
            mods=["+120 to maximum Life", "+35% to Fire Resistance"],
        )
    )
    assert store.list_price_alert_events() == []


def test_price_alert_matcher_accepts_fresh_matching_listing_and_completed_trade():
    alert = {
        "item_query": "temporalis",
        "league": "Standard",
        "target_divine": 10,
        "max_age_hours": 24,
        "price_kind": "any",
    }

    assert matches_price_alert(alert, make_observation(price=9)) is True
    assert (
        matches_price_alert(
            alert,
            make_observation(price=8, kind=PriceKind.COMPLETED_TRADE),
        )
        is True
    )


def test_price_alert_matcher_rejects_estimates_wrong_league_and_wrong_item():
    alert = {
        "item_query": "temporalis",
        "league": "Standard",
        "target_divine": 10,
        "price_kind": "any",
    }

    assert matches_price_alert(alert, make_observation(kind=PriceKind.ESTIMATE)) is False
    assert matches_price_alert(alert, make_observation(league="Hardcore")) is False
    assert matches_price_alert(alert, make_observation(name="Headhunter")) is False


def test_price_alert_matcher_rejects_empty_query_and_wrong_price_kind():
    observation = make_observation(price=8)
    base_alert = {
        "item_query": "temporalis",
        "league": "Standard",
        "target_divine": 10,
    }

    assert matches_price_alert({**base_alert, "item_query": " "}, observation) is False
    assert (
        matches_price_alert({**base_alert, "price_kind": "completed_trade"}, observation) is False
    )


def test_price_alert_matcher_rejects_unpriced_and_over_target_observations():
    alert = {
        "item_query": "temporalis",
        "league": "Standard",
        "target_divine": 10,
    }
    unpriced = MarketObservation(
        source="manual",
        league="Standard",
        item_name="Temporalis",
        price_amount=500,
        price_currency="Chaos",
    )

    assert matches_price_alert(alert, unpriced) is False
    assert matches_price_alert(alert, make_observation(price=10.01)) is False


def test_price_alert_matcher_rejects_stale_and_far_future_observations():
    alert = {
        "item_query": "temporalis",
        "league": "Standard",
        "target_divine": 10,
        "max_age_hours": 2,
    }
    stale = make_observation(age_hours=3)
    future = make_observation()
    future = future.model_copy(update={"observed_at": datetime.now(UTC) + timedelta(minutes=10)})

    assert matches_price_alert(alert, stale) is False
    assert matches_price_alert(alert, future) is False


def test_price_alert_matcher_accepts_naive_utc_timestamp():
    alert = {
        "item_query": "temporalis",
        "league": "Standard",
        "target_divine": 10,
        "max_age_hours": 24,
    }
    observation = make_observation().model_copy(
        update={"observed_at": datetime.now(UTC).replace(tzinfo=None)}
    )

    assert matches_price_alert(alert, observation) is True


def test_watch_target_matches_identity_without_applying_target_price():
    from poe2_market_terminal.alerts import matches_watch_target

    alert = {
        "item_query": "doom grip",
        "league": "Standard",
        "price_kind": "any",
        "item_base": "Expert Ring",
        "item_family": "equipment",
        "tier": 15,
        "mods": ["+120 to maximum Life"],
        "mods_match": "contains",
    }
    observation = make_observation(
        name="Doom Grip",
        price=25,
        item_base="Expert Ring",
        item_family="equipment",
        tier=15,
        mods=["+120 to maximum Life", "+35% to Fire Resistance"],
    )
    assert matches_watch_target(alert, observation) is True
    assert matches_price_alert({**alert, "target_divine": 10}, observation) is False
    assert matches_watch_target({**alert, "mods_match": "exact"}, observation) is False
    assert matches_watch_target({**alert, "league": "Hardcore"}, observation) is False


def test_currency_watch_only_matches_currency_observations_and_persists_type(tmp_path):
    store = MarketStore(tmp_path / "currency-watch.db")
    watch = store.create_price_alert(
        item_query="Divine Orb",
        league="Standard",
        target_divine=1.5,
        watch_type="currency",
    )
    assert watch["watch_type"] == "currency"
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
    events = store.list_price_alert_events()
    assert len(events) == 1 and events[0]["source"] == "currency-feed"
    reopened = MarketStore(tmp_path / "currency-watch.db")
    assert reopened.list_price_alerts()[0]["watch_type"] == "currency"


def test_currency_watch_rejects_item_specific_filters(tmp_path):
    import pytest

    store = MarketStore(tmp_path / "currency-watch-invalid.db")
    with pytest.raises(ValueError, match="Currency watches cannot include item-specific filters"):
        store.create_price_alert(
            item_query="Divine Orb",
            league="Standard",
            target_divine=1.5,
            watch_type="currency",
            item_base="Expert Ring",
        )


def test_watchlist_historical_discount_requires_three_same_kind_comparables(tmp_path):
    store = MarketStore(tmp_path / "watch-discount.db")
    alert = store.create_price_alert(
        item_query="Temporalis",
        league="Standard",
        target_divine=20,
        min_discount_pct=20,
    )
    for price in (10, 11, 12):
        store.add_observation(make_observation(price=price))
    store.add_observation(make_observation(price=8.5))
    events = store.list_price_alert_events()
    assert len(events) == 1
    assert events[0]["alert_id"] == alert["id"]
    assert events[0]["historical_median_divine"] == 11
    assert round(events[0]["discount_pct"], 1) == 22.7


def test_watchlist_historical_discount_ignores_other_price_kind_and_estimates(tmp_path):
    store = MarketStore(tmp_path / "watch-discount-kind.db")
    store.create_price_alert(
        item_query="Temporalis",
        league="Standard",
        target_divine=20,
        min_discount_pct=20,
    )
    for price in (10, 11, 12):
        store.add_observation(make_observation(price=price, kind=PriceKind.COMPLETED_TRADE))
    store.add_observation(make_observation(price=5))
    assert store.list_price_alert_events() == []


def test_watchlist_discount_threshold_waits_for_three_historical_samples(tmp_path):
    store = MarketStore(tmp_path / "watch-discount-thin.db")
    store.create_price_alert(
        item_query="Temporalis",
        league="Standard",
        target_divine=20,
        min_discount_pct=20,
    )
    store.add_observation(make_observation(price=10))
    store.add_observation(make_observation(price=8))
    assert store.list_price_alert_events() == []


def test_watchlist_discount_alert_rearms_when_discount_condition_clears(tmp_path):
    store = MarketStore(tmp_path / "watch-discount-rearm.db")
    store.create_price_alert(
        item_query="Temporalis",
        league="Standard",
        target_divine=20,
        min_discount_pct=20,
    )
    for price in (10, 11, 12, 8.5):
        store.add_observation(make_observation(price=price))
    assert len(store.list_price_alert_events()) == 1
    assert store.list_price_alerts()[0]["armed"] is False
    store.add_observation(make_observation(price=10))
    assert store.list_price_alerts()[0]["armed"] is True
    store.add_observation(make_observation(price=8))
    assert len(store.list_price_alert_events()) == 2


def test_legacy_price_alert_tables_migrate_watch_and_event_evidence_columns(tmp_path):
    import sqlite3

    database = tmp_path / "legacy-alert-schema.db"
    with sqlite3.connect(database) as connection:
        connection.executescript(
            """
            CREATE TABLE price_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_query TEXT NOT NULL,
                league TEXT NOT NULL,
                target_divine REAL NOT NULL,
                max_age_hours INTEGER NOT NULL DEFAULT 24,
                price_kind TEXT NOT NULL DEFAULT 'any',
                enabled INTEGER NOT NULL DEFAULT 1,
                armed INTEGER NOT NULL DEFAULT 1,
                expires_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            INSERT INTO price_alerts (id, item_query, league, target_divine)
            VALUES (1, 'Temporalis', 'Standard', 10);
            CREATE TABLE price_alert_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_id INTEGER NOT NULL REFERENCES price_alerts(id) ON DELETE CASCADE,
                observation_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                league TEXT NOT NULL,
                price_divine REAL NOT NULL,
                price_kind TEXT NOT NULL,
                source TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                read_at TEXT,
                UNIQUE(alert_id, observation_id)
            );
            INSERT INTO price_alert_events (
                alert_id, observation_id, item_name, league, price_divine,
                price_kind, source, observed_at
            ) VALUES (1, 7, 'Temporalis', 'Standard', 8, 'listing', 'legacy', '2026-12-31T12:00:00+00:00');
            PRAGMA user_version = 1;
            """
        )

    store = MarketStore(database)
    alert = store.list_price_alerts()[0]
    event = store.list_price_alert_events()[0]
    assert alert["watch_type"] == "item"
    assert alert["min_discount_pct"] is None
    assert event["historical_median_divine"] is None
    assert event["discount_pct"] is None
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 3
    new_alert = store.create_price_alert(
        item_query="Headhunter",
        league="Standard",
        target_divine=20,
        min_discount_pct=15,
    )
    assert new_alert["min_discount_pct"] == 15
