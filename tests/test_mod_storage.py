from poe2_market_terminal.mod_valuation import ModComboObservation
from poe2_market_terminal.storage import MarketStore


def test_mod_combo_store_round_trip(tmp_path):
    store = MarketStore(tmp_path / "market.db")
    observation = ModComboObservation(
        source="manual",
        league="Standard",
        item_base="Expert Dualstring Bow",
        mods=["Attack Speed", "+2 to Projectile Skills"],
        price_amount=12,
        price_currency="Divine",
    )

    inserted_id = store.add_mod_observation(observation)

    assert inserted_id > 0
    assert store.mod_observation_count() == 1
    loaded = store.recent_mod_observations()[0]
    assert loaded.item_base == "Expert Dualstring Bow"
    assert loaded.mods == ["Attack Speed", "+2 to Projectile Skills"]
    assert loaded.normalized_divine() == 12
