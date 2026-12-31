from poe2_market_terminal.poe_ninja import observations_from_overview


def test_tablet_overview_creates_listing_and_complete_mod_combo():
    payload = {
        "lines": [
            {
                "itemId": "tablet-1",
                "name": "Dread Tablet",
                "baseType": "Precursor Tablet",
                "primaryValue": 2.5,
                "explicitModifiers": ["Area contains an additional Expedition"],
                "listingCount": 17,
            }
        ]
    }
    market, combos = observations_from_overview(
        payload,
        league="Conquerors of Wraeclast",
        item_type="PrecursorTablets",
        primary_currency="divine",
    )
    assert len(market) == 1
    assert market[0].price_kind.value == "listing"
    assert market[0].divine_value == 2.5
    assert combos[0].item_base == "Precursor Tablet"
    assert combos[0].mods == ["Area contains an additional Expedition"]


def test_non_divine_primary_currency_is_not_mislabeled_as_divine():
    market, combos = observations_from_overview(
        {"lines": [{"name": "Tablet", "baseType": "Tablet", "primaryValue": 120}]},
        league="Standard",
        item_type="UniqueTablets",
        primary_currency="exalted",
    )
    assert market[0].price_currency == "exalted"
    assert market[0].divine_value is None
    assert combos[0].divine_value is None


def test_empty_or_invalid_overview_is_safe():
    market, combos = observations_from_overview(
        {"lines": [{"name": "Unpriced", "baseType": "Tablet", "primaryValue": 0}, None]},
        league="Standard",
        item_type="UniqueTablets",
        primary_currency="divine",
    )
    assert market == []
    assert combos == []
