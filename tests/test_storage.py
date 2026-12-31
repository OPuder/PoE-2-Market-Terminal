from poe2_market_terminal.market import MarketObservation
from poe2_market_terminal.storage import MarketStore


def test_store_round_trip(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    observation = MarketObservation(
        source="test",
        league="Standard",
        item_name="Divine Orb",
        price_amount=1.2,
        price_currency="Divine",
    )
    inserted_id = store.add_observation(observation)

    assert inserted_id > 0
    assert store.count() == 1
    loaded = store.recent_observations()[0]
    assert loaded.item_name == "Divine Orb"
    assert loaded.price_amount == 1.2
    assert loaded.source == "test"
