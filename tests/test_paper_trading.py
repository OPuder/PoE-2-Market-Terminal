from datetime import UTC, datetime, timedelta

from poe2_market_terminal.market import MarketCategory, MarketObservation, PriceKind
from poe2_market_terminal.storage import MarketStore


def seeded_store(tmp_path):
    store = MarketStore(tmp_path / "paper.db")
    store.save_player_profile(100, 500, 5000)
    store.initialize_paper_wallet()
    return store


def test_paper_wallet_is_seeded_once_and_separate_from_real_profile(tmp_path):
    store = seeded_store(tmp_path)

    wallet = store.get_paper_wallet()
    assert wallet["divine_balance"] == 100
    assert wallet["exalted_balance"] == 500
    assert wallet["chaos_balance"] == 5000

    store.save_player_profile(7, 8, 9)
    store.initialize_paper_wallet()
    assert store.get_paper_wallet()["divine_balance"] == 100
    assert store.get_player_profile()["divine_orbs"] == 7


def test_buy_and_sell_update_wallet_and_realized_profit(tmp_path):
    store = seeded_store(tmp_path)
    rates = {"divine": 1.0, "exalted": 0.01, "chaos": 0.001}

    bought = store.execute_paper_trade(
        action="buy",
        item_name="Test Unique",
        quantity=2,
        unit_price=4,
        price_currency="Divine",
        rates=rates,
    )
    assert bought["total_divine"] == 8
    assert bought["wallet"]["divine_balance"] == 92

    sold = store.execute_paper_trade(
        action="sell",
        item_name="Test Unique",
        quantity=1,
        unit_price=5,
        price_currency="Divine",
        rates=rates,
    )
    assert sold["realized_pnl_divine"] == 1
    assert sold["wallet"]["divine_balance"] == 97
    position = store.paper_positions()[0]
    assert position["quantity"] == 1
    assert position["cost_divine"] == 4


def test_paper_trade_can_spend_exalted_and_chaos_at_observed_rates(tmp_path):
    store = seeded_store(tmp_path)
    rates = {"divine": 1.0, "exalted": 0.01, "chaos": 0.001}

    result = store.execute_paper_trade(
        action="buy",
        item_name="Chaos-priced item",
        quantity=1,
        unit_price=1000,
        price_currency="Chaos",
        rates=rates,
    )

    assert result["total_divine"] == 1
    assert result["wallet"]["chaos_balance"] == 4000


def test_paper_trading_rejects_insufficient_funds_and_risk_limit(tmp_path):
    store = seeded_store(tmp_path)
    rates = {"divine": 1.0, "exalted": 0.01, "chaos": 0.001}

    try:
        store.execute_paper_trade(
            action="buy",
            item_name="Too expensive",
            quantity=1,
            unit_price=76,
            price_currency="Divine",
            rates=rates,
        )
    except ValueError as exc:
        assert "Position limit" in str(exc)
    else:
        raise AssertionError("Expected per-position risk limit to reject the trade.")

    try:
        store.execute_paper_trade(
            action="buy",
            item_name="No funds",
            quantity=1,
            unit_price=101,
            price_currency="Divine",
            rates=rates,
        )
    except ValueError as exc:
        assert "Not enough" in str(exc) or "Position limit" in str(exc)
    else:
        raise AssertionError("Expected unaffordable trade to be rejected.")


def test_paper_trade_rejects_unknown_exchange_rate_and_overselling(tmp_path):
    store = seeded_store(tmp_path)

    try:
        store.execute_paper_trade(
            action="buy",
            item_name="Unknown rate item",
            quantity=1,
            unit_price=1,
            price_currency="Chaos",
            rates={"divine": 1.0},
        )
    except ValueError as exc:
        assert "exchange rate" in str(exc)
    else:
        raise AssertionError("Expected missing currency rate to be rejected.")

    try:
        store.execute_paper_trade(
            action="sell",
            item_name="Not owned",
            quantity=1,
            unit_price=1,
            price_currency="Divine",
            rates={"divine": 1.0},
        )
    except ValueError as exc:
        assert "only 0" in str(exc)
    else:
        raise AssertionError("Expected overselling to be rejected.")


def test_buy_rejects_unpriced_stash_when_divine_reserve_cannot_be_verified(tmp_path):
    store = seeded_store(tmp_path)

    try:
        store.execute_paper_trade(
            action="buy",
            item_name="Reserve check",
            quantity=1,
            unit_price=1,
            price_currency="Divine",
            rates={"divine": 1.0},
        )
    except ValueError as exc:
        assert "Cannot verify the 25 DIV reserve" in str(exc)
    else:
        raise AssertionError("Expected unpriced stash currencies to block reserve calculation.")


def test_currency_rates_ignore_estimates_and_use_latest_verified_market_quote(tmp_path):
    store = seeded_store(tmp_path)

    store.add_observation(
        MarketObservation(
            source="verified feed",
            league="Standard",
            item_name="Exalted Orb",
            category=MarketCategory.CURRENCY,
            price_amount=0.02,
            price_currency="Divine",
            price_kind=PriceKind.LISTING,
        )
    )
    store.add_observation(
        MarketObservation(
            source="estimate model",
            league="Standard",
            item_name="Exalted Orb",
            category=MarketCategory.CURRENCY,
            price_amount=0.9,
            price_currency="Divine",
            price_kind=PriceKind.ESTIMATE,
        )
    )
    store.add_observation(
        MarketObservation(
            source="completed trades",
            league="Standard",
            item_name="Chaos Orb",
            category=MarketCategory.CURRENCY,
            price_amount=0.0015,
            price_currency="Divine",
            price_kind=PriceKind.COMPLETED_TRADE,
        )
    )

    # A listing quote and a completed-trade quote are not one coherent FX basis.
    rates = store.get_currency_rates()
    assert rates == {"divine": 1.0, "chaos": 0.0015}
    evidence = store.get_currency_rate_evidence()
    assert evidence["chaos"]["source"] == "completed trades"
    assert evidence["chaos"]["price_kind"] == "completed_trade"
    assert "exalted" not in evidence


def test_currency_rates_ignore_stale_and_future_market_quotes(tmp_path):
    store = seeded_store(tmp_path)
    now = datetime.now(UTC)
    for name, price, observed_at in (
        ("Exalted Orb", 0.02, now - timedelta(hours=25)),
        ("Chaos Orb", 0.001, now + timedelta(hours=2)),
    ):
        store.add_observation(
            MarketObservation(
                source="old or invalid market feed",
                league="Standard",
                item_name=name,
                category=MarketCategory.CURRENCY,
                price_amount=price,
                price_currency="Divine",
                price_kind=PriceKind.LISTING,
                observed_at=observed_at,
            )
        )

    assert store.get_currency_rates() == {"divine": 1.0}


def test_currency_rates_accept_fresh_quote_and_reject_invalid_age_window(tmp_path):
    store = seeded_store(tmp_path)
    store.add_observation(
        MarketObservation(
            source="fresh market feed",
            league="Standard",
            item_name="Chaos Orb",
            category=MarketCategory.CURRENCY,
            price_amount=0.0012,
            price_currency="Divine",
            price_kind=PriceKind.COMPLETED_TRADE,
            observed_at=datetime.now(UTC) - timedelta(hours=2),
        )
    )

    assert store.get_currency_rates(max_age_hours=3) == {
        "divine": 1.0,
        "chaos": 0.0012,
    }
    for invalid in (0, -1, float("inf"), float("nan")):
        try:
            store.get_currency_rates(max_age_hours=invalid)
        except ValueError as exc:
            assert "max_age_hours" in str(exc)
        else:
            raise AssertionError("Expected invalid FX age window to be rejected.")


def test_paper_trade_rejects_non_finite_values_and_exchange_rates(tmp_path):
    store = seeded_store(tmp_path)
    valid_rates = {"divine": 1.0, "exalted": 0.01, "chaos": 0.001}

    for quantity, unit_price, rates in (
        (float("inf"), 1.0, valid_rates),
        (1.0, float("nan"), valid_rates),
        (1.0, 1.0, {"divine": 1.0, "exalted": float("inf"), "chaos": 0.001}),
    ):
        try:
            store.execute_paper_trade(
                action="buy",
                item_name="Invalid numeric trade",
                quantity=quantity,
                unit_price=unit_price,
                price_currency="Divine",
                rates=rates,
            )
        except ValueError:
            pass
        else:
            raise AssertionError("Expected non-finite trade inputs/rates to be rejected.")

    assert store.paper_transactions() == []
    assert store.get_paper_wallet()["divine_balance"] == 100


def test_multiple_buys_and_partial_sale_keep_weighted_average_cost(tmp_path):
    store = seeded_store(tmp_path)
    rates = {"divine": 1.0, "exalted": 0.01, "chaos": 0.001}

    store.execute_paper_trade(
        action="buy",
        item_name="Weighted item",
        quantity=2,
        unit_price=4,
        price_currency="Divine",
        rates=rates,
    )
    store.execute_paper_trade(
        action="buy",
        item_name="Weighted item",
        quantity=1,
        unit_price=7,
        price_currency="Divine",
        rates=rates,
    )

    position = store.paper_positions()[0]
    assert position["quantity"] == 3
    assert position["cost_divine"] == 15
    assert position["average_cost_divine"] == 5

    sold = store.execute_paper_trade(
        action="sell",
        item_name="Weighted item",
        quantity=1,
        unit_price=6,
        price_currency="Divine",
        rates=rates,
    )
    assert sold["realized_pnl_divine"] == 1
    remaining = store.paper_positions()[0]
    assert remaining["quantity"] == 2
    assert remaining["cost_divine"] == 10
    assert remaining["average_cost_divine"] == 5


def test_sale_in_different_currency_uses_sale_exchange_rate(tmp_path):
    store = seeded_store(tmp_path)
    rates = {"divine": 1.0, "exalted": 0.01, "chaos": 0.001}

    store.execute_paper_trade(
        action="buy",
        item_name="Cross-currency item",
        quantity=2,
        unit_price=5,
        price_currency="Divine",
        rates=rates,
    )
    sold = store.execute_paper_trade(
        action="sell",
        item_name="Cross-currency item",
        quantity=1,
        unit_price=600,
        price_currency="Exalted",
        rates=rates,
    )

    assert sold["total_divine"] == 6
    assert sold["realized_pnl_divine"] == 1
    assert sold["wallet"]["exalted_balance"] == 1100
    assert store.paper_positions()[0]["quantity"] == 1


def test_sale_in_chaos_credits_chaos_wallet_and_uses_sale_fx_for_pnl(tmp_path):
    store = seeded_store(tmp_path)
    rates = {"divine": 1.0, "exalted": 0.01, "chaos": 0.0015}

    store.execute_paper_trade(
        action="buy",
        item_name="Chaos payout item",
        quantity=2,
        unit_price=5,
        price_currency="Divine",
        rates=rates,
    )
    sold = store.execute_paper_trade(
        action="sell",
        item_name="Chaos payout item",
        quantity=1,
        unit_price=7000,
        price_currency="Chaos",
        rates=rates,
    )

    assert sold["total_divine"] == 10.5
    assert sold["realized_pnl_divine"] == 5.5
    assert sold["wallet"]["divine_balance"] == 90
    assert sold["wallet"]["chaos_balance"] == 12000
    position = store.paper_positions()[0]
    assert position["quantity"] == 1
    assert position["cost_divine"] == 5
    assert position["average_cost_divine"] == 5


def test_paper_trading_transactions_positions_and_wallet_survive_restart(tmp_path):
    database = tmp_path / "paper.db"
    store = seeded_store(tmp_path)
    rates = {"divine": 1.0, "exalted": 0.01, "chaos": 0.001}
    store.execute_paper_trade(
        action="buy",
        item_name="Persistent item",
        quantity=2,
        unit_price=5,
        price_currency="Divine",
        rates=rates,
    )
    store.execute_paper_trade(
        action="sell",
        item_name="Persistent item",
        quantity=1,
        unit_price=700,
        price_currency="Exalted",
        rates=rates,
    )

    reopened = MarketStore(database)
    wallet = reopened.get_paper_wallet()
    position = reopened.paper_positions()[0]
    assert wallet["divine_balance"] == 90
    assert wallet["exalted_balance"] == 1200
    assert len(reopened.paper_transactions()) == 2
    assert position["quantity"] == 1
    assert position["cost_divine"] == 5
    assert position["average_cost_divine"] == 5
    assert reopened.paper_realized_pnl() == 2


def test_currency_rates_can_be_scoped_to_a_specific_league(tmp_path):
    store = MarketStore(tmp_path / "currency-rates-league.db")
    for league, rate in (("Standard", 0.01), ("Hardcore", 0.02)):
        store.add_observation(
            MarketObservation(
                source=f"{league} feed",
                league=league,
                item_name="Chaos Orb",
                category=MarketCategory.CURRENCY,
                price_amount=rate,
                price_currency="Divine",
                divine_value=rate,
                price_kind=PriceKind.COMPLETED_TRADE,
            )
        )
    assert store.get_currency_rates(league="Standard") == {"divine": 1.0, "chaos": 0.01}
    assert store.get_currency_rates(league="Hardcore") == {"divine": 1.0, "chaos": 0.02}
