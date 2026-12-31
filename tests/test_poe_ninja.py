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


def test_currency_exchange_overview_creates_currency_listing_observations():
    from poe2_market_terminal.poe_ninja import currency_observations_from_overview

    rows = currency_observations_from_overview(
        {
            "lines": [
                {"currencyTypeId": 2, "currencyTypeName": "Exalted Orb", "primaryValue": 0.18},
                {"currencyTypeName": "Unpriced Orb", "primaryValue": 0},
                {"currencyTypeName": "Malformed", "primaryValue": "not-a-number"},
            ]
        },
        league="Standard",
        primary_currency="Divine Orb",
    )

    assert len(rows) == 1
    assert rows[0].item_name == "Exalted Orb"
    assert rows[0].category.value == "currency"
    assert rows[0].price_amount == 0.18
    assert rows[0].price_currency == "Divine Orb"
    assert rows[0].divine_value == 0.18
    assert rows[0].price_kind.value == "listing"


def test_tablet_rows_are_classified_as_tablets_not_uniques():
    market, combos = observations_from_overview(
        {
            "lines": [
                {
                    "name": "Dread Tablet",
                    "baseType": "Precursor Tablet",
                    "primaryValue": 2.5,
                    "explicitModifiers": ["Area contains an additional Expedition"],
                }
            ]
        },
        league="Standard",
        item_type="PrecursorTablets",
        primary_currency="divine",
    )
    assert market[0].category.value == "tablet"
    assert combos[0].item_family == "tablet"


def test_retry_after_parser_accepts_seconds_and_uses_safe_fallback():
    from poe2_market_terminal.poe_ninja import _retry_after_seconds

    assert _retry_after_seconds("1800") == 1800
    assert _retry_after_seconds("30") == 60
    assert _retry_after_seconds(None) == 3600
    assert _retry_after_seconds("invalid") == 3600



def test_exchange_overview_resolves_core_item_names_and_keeps_liquidity_metadata():
    from poe2_market_terminal.poe_ninja import exchange_observations_from_overview

    rows = exchange_observations_from_overview(
        {
            "core": {
                "primary": "divine",
                "items": [
                    {"id": "fracturing-orb", "name": "Fracturing Orb"},
                    {"id": "chaos", "name": "Chaos Orb"},
                ],
            },
            "lines": [
                {
                    "id": "fracturing-orb",
                    "primaryValue": 0.4,
                    "volumePrimaryValue": 12.5,
                    "maxVolumeCurrency": "chaos",
                    "maxVolumeRate": 40,
                    "sparkline": [0.35, 0.38, 0.4],
                }
            ],
        },
        league="Standard",
        exchange_type="Fragments",
        primary_currency="Divine Orb",
    )

    assert len(rows) == 1
    assert rows[0].item_name == "Fracturing Orb"
    assert rows[0].category.value == "exchange"
    assert rows[0].exchange_type == "Fragments"
    assert rows[0].price_currency == "Divine Orb"
    assert rows[0].divine_value == 0.4
    assert rows[0].volume_primary_value == 12.5
    assert rows[0].max_volume_currency == "Chaos Orb"
    assert rows[0].max_volume_rate == 40
    assert rows[0].sparkline == [0.35, 0.38, 0.4]


def test_documented_poe2_exchange_categories_include_catalysts_and_fragments():
    from poe2_market_terminal.poe_ninja import EXCHANGE_TYPES

    assert "Breach" in EXCHANGE_TYPES
    assert "Fragments" in EXCHANGE_TYPES
    assert "Currency" in EXCHANGE_TYPES
    assert len(EXCHANGE_TYPES) == 15
