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


def test_player_profile_starts_unconfigured_and_persists_inventory(tmp_path):
    store = MarketStore(tmp_path / "market.db")

    initial = store.get_player_profile()
    assert initial["configured"] is False
    assert initial["divine_orbs"] == 0
    assert initial["exalted_orbs"] == 0
    assert initial["chaos_orbs"] == 0

    saved = store.save_player_profile(12, 345, 6789)
    assert saved["configured"] is True
    assert saved["divine_orbs"] == 12
    assert saved["exalted_orbs"] == 345
    assert saved["chaos_orbs"] == 6789

    reopened = MarketStore(tmp_path / "market.db")
    assert reopened.get_player_profile() == saved


def test_player_profile_can_be_updated(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    store.save_player_profile(1, 2, 3)

    updated = store.save_player_profile(4, 5, 6)

    assert updated["divine_orbs"] == 4
    assert updated["exalted_orbs"] == 5
    assert updated["chaos_orbs"] == 6
