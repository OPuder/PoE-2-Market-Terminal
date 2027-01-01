from datetime import UTC, datetime, timedelta

from poe2_market_terminal.market import MarketObservation, PriceKind
from poe2_market_terminal.storage import MarketStore


def make_observation(
    *,
    name: str = "Temporalis",
    price: float = 8,
    league: str = "Standard",
    kind: PriceKind = PriceKind.LISTING,
    age_hours: int = 0,
) -> MarketObservation:
    return MarketObservation(
        source="test-feed",
        league=league,
        item_name=name,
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
        MarketObservation(
            source="manual",
            league="Standard",
            item_name="Doom Grip",
            item_base="Expert Ring",
            item_family="equipment",
            tier=15,
            mods=[
                "+120 to maximum Life",
                "+35% to Fire Resistance",
                "+28% to Lightning Resistance",
            ],
            price_amount=8,
            price_currency="Divine",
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
        MarketObservation(
            source="manual",
            league="Standard",
            item_name="Doom Grip",
            item_base="Expert Ring",
            item_family="equipment",
            tier=14,
            mods=["+120 to maximum Life"],
            price_amount=5,
            price_currency="Divine",
        )
    )
    store.add_observation(
        MarketObservation(
            source="manual",
            league="Standard",
            item_name="Doom Grip",
            item_base="Expert Ring",
            item_family="equipment",
            tier=15,
            mods=["+120 to maximum Life", "+35% to Fire Resistance"],
            price_amount=5,
            price_currency="Divine",
        )
    )
    assert store.list_price_alert_events() == []
