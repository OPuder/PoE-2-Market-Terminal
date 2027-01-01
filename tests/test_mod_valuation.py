from datetime import UTC, datetime

import pytest

from poe2_market_terminal.mod_valuation import (
    ModComboObservation,
    RegexRequest,
    build_stash_regex,
    summarize_mod_observations,
)


def observation(item_base, mods, price, observed_at):
    return ModComboObservation(
        source="test market",
        league="Standard",
        item_base=item_base,
        mods=mods,
        price_amount=price,
        price_currency="Divine",
        observed_at=observed_at,
    )


def test_regex_uses_quoted_and_groups_for_base_and_each_mod():
    result = build_stash_regex(
        RegexRequest(
            item_base="Expert Bow",
            mods=["+2 to Projectile Skills", "increased Attack Speed"],
        )
    )
    assert result["pattern"] == (
        '"Expert Bow" "\\+2 to Projectile Skills" "increased Attack Speed"'
    )
    assert result["fits"] is True
    assert result["length"] == len(result["pattern"])


def test_regex_reports_when_game_limit_is_exceeded():
    result = build_stash_regex(
        RegexRequest(
            item_base="A very long item base",
            mods=["a very long modifier"],
            max_length=10,
        )
    )
    assert result["fits"] is False
    assert result["length"] > result["max_length"]


def test_mod_combo_summary_uses_exact_combo_and_base_only_comparison():
    timestamp = datetime(2026, 12, 31, tzinfo=UTC)
    records = [
        observation("Expert Bow", [], 2, timestamp),
        observation("Expert Bow", [], 4, timestamp),
        observation("Expert Bow", ["+2 to Projectile Skills", "Attack Speed"], 12, timestamp),
        observation("Expert Bow", ["Attack Speed", "+2 to Projectile Skills"], 16, timestamp),
    ]
    summaries = summarize_mod_observations(records)
    combo = next(row for row in summaries if row["mods"])
    assert combo["sample_count"] == 2
    assert combo["median_divine"] == 14
    assert combo["premium_vs_base_divine"] == 11


def test_mods_are_deduplicated_case_insensitively():
    with pytest.raises(ValueError, match="Duplicate modifiers"):
        observation("Expert Bow", ["Attack Speed", "attack speed"], 1, datetime.now(UTC))


def test_listing_and_completed_trade_values_are_not_mixed():
    timestamp = datetime(2026, 12, 31, tzinfo=UTC)
    listing = observation("Expert Bow", ["Attack Speed"], 20, timestamp)
    completed = ModComboObservation(
        source="completed sale",
        league="Standard",
        item_base="Expert Bow",
        mods=["Attack Speed"],
        price_amount=12,
        price_currency="Divine",
        price_kind="completed_trade",
        observed_at=timestamp,
    )

    summaries = summarize_mod_observations([listing, completed])

    assert len(summaries) == 2
    assert {row["price_kind"] for row in summaries} == {"listing", "completed_trade"}


def test_native_price_is_kept_when_divine_conversion_is_unknown():
    record = ModComboObservation(
        source="manual",
        league="Standard",
        item_base="Expert Bow",
        mods=["Attack Speed"],
        price_amount=125,
        price_currency="Exalted",
    )

    summary = summarize_mod_observations([record])[0]

    assert summary["median_price"] == 125
    assert summary["price_currency"] == "Exalted"
    assert summary["median_divine"] is None


def test_mod_combo_groups_are_separated_by_item_family_and_tier():
    timestamp = datetime(2026, 12, 31, tzinfo=UTC)
    tablet = ModComboObservation(
        source="market",
        league="Standard",
        item_base="Precursor Tablet",
        item_family="tablet",
        tier=5,
        mods=["Expedition"],
        price_amount=2,
        price_currency="Divine",
        observed_at=timestamp,
    )
    waystone = ModComboObservation(
        source="market",
        league="Standard",
        item_base="Waystone",
        item_family="waystone",
        tier=5,
        mods=["Expedition"],
        price_amount=8,
        price_currency="Divine",
        observed_at=timestamp,
    )
    summaries = summarize_mod_observations([tablet, waystone])
    assert len(summaries) == 2
    assert {row["item_family"] for row in summaries} == {"tablet", "waystone"}
    assert {row["tier"] for row in summaries} == {5}


def test_mod_combo_ranking_prefers_observed_base_premium_and_returns_item_name():
    timestamp = datetime(2026, 12, 31, tzinfo=UTC)
    records = [
        ModComboObservation(
            source="test",
            league="Standard",
            item_base="High Raw Base",
            item_name="High Raw Item",
            mods=[],
            price_amount=100,
            price_currency="Divine",
            observed_at=timestamp,
        ),
        ModComboObservation(
            source="test",
            league="Standard",
            item_base="High Raw Base",
            item_name="High Raw Item",
            mods=["Mod A"],
            price_amount=120,
            price_currency="Divine",
            observed_at=timestamp,
        ),
        ModComboObservation(
            source="test",
            league="Standard",
            item_base="High Premium Base",
            item_name="High Premium Item",
            mods=[],
            price_amount=10,
            price_currency="Divine",
            observed_at=timestamp,
        ),
        ModComboObservation(
            source="test",
            league="Standard",
            item_base="High Premium Base",
            item_name="High Premium Item",
            mods=["Mod B"],
            price_amount=40,
            price_currency="Divine",
            observed_at=timestamp,
        ),
    ]

    combos = [row for row in summarize_mod_observations(records) if row["mods"]]

    assert combos[0]["item_base"] == "High Premium Base"
    assert combos[0]["item_name"] == "High Premium Item"
    assert combos[0]["premium_vs_base_divine"] == 30



def test_mod_combo_and_base_premium_are_isolated_by_source():
    timestamp = datetime(2026, 12, 31, tzinfo=UTC)
    records = [
        ModComboObservation(
            source="poe.ninja",
            league="Standard",
            item_base="Expert Bow",
            mods=[],
            price_amount=4,
            price_currency="Divine",
            observed_at=timestamp,
        ),
        ModComboObservation(
            source="poe.ninja",
            league="Standard",
            item_base="Expert Bow",
            mods=["Attack Speed"],
            price_amount=12,
            price_currency="Divine",
            observed_at=timestamp,
        ),
        ModComboObservation(
            source="manual verified",
            league="Standard",
            item_base="Expert Bow",
            mods=[],
            price_amount=20,
            price_currency="Divine",
            observed_at=timestamp,
        ),
        ModComboObservation(
            source="manual verified",
            league="Standard",
            item_base="Expert Bow",
            mods=["Attack Speed"],
            price_amount=22,
            price_currency="Divine",
            observed_at=timestamp,
        ),
    ]

    combos = [
        row for row in summarize_mod_observations(records) if row["mods"] == ["Attack Speed"]
    ]

    assert len(combos) == 2
    by_source = {row["latest_source"]: row for row in combos}
    assert by_source["poe.ninja"]["premium_vs_base_divine"] == 8
    assert by_source["manual verified"]["premium_vs_base_divine"] == 2
    assert all(row["sample_count"] == 1 for row in combos)
