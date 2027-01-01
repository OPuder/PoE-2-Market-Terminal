import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from poe2_market_terminal.profit_calculator import (
    ProfitCalculationRequest,
    calculate_profit,
)


def make_request(**overrides):
    values = {
        "buy_price": 10,
        "buy_currency": "divine",
        "sale_price": 15,
        "sale_currency": "divine",
        "quantity": 2,
        "additional_cost_divine": 0.5,
        "fee_pct": 10,
        "fixed_fee_sale_currency": 0.1,
        "sale_price_basis": "completed_trade",
    }
    values.update(overrides)
    return ProfitCalculationRequest(**values)


def test_profit_calculator_separates_gross_fees_and_net_with_break_even():
    result = calculate_profit(make_request(), {"divine": 1.0})

    assert result["status"] == "calculated"
    assert result["buy_unit_divine"] == 10
    assert result["sale_unit_divine"] == 15
    assert result["gross_profit_per_item_divine"] == 4.5
    assert result["gross_profit_total_divine"] == 9
    assert result["fee_per_item_divine"] == 1.6
    assert result["fee_total_divine"] == 3.2
    assert result["net_profit_per_item_divine"] == 2.9
    assert result["net_profit_total_divine"] == 5.8
    assert result["break_even_sale_price_divine"] == pytest.approx(11.777778)
    assert result["fee_assumption"]["source"] == "user_supplied"
    assert result["automatic_trading"] is False


def test_profit_calculator_never_labels_gross_as_net_when_fees_are_missing():
    request = make_request(fee_pct=None, fixed_fee_sale_currency=None)
    result = calculate_profit(request, {"divine": 1.0})

    assert result["status"] == "fee_assumptions_missing"
    assert result["gross_profit_total_divine"] == 9
    assert result["net_profit_per_item_divine"] is None
    assert result["net_profit_total_divine"] is None
    assert result["fee_per_item_divine"] is None
    assert "Enter both fee fields" in result["message"]


def test_profit_calculator_requires_both_fee_inputs_for_net_result():
    request = make_request(fee_pct=5, fixed_fee_sale_currency=None)
    result = calculate_profit(request, {"divine": 1.0})
    assert result["fee_status"] == "incomplete"
    assert result["net_profit_total_divine"] is None


def test_profit_calculator_converts_buy_sale_and_fixed_fee_with_fresh_rates():
    request = make_request(
        buy_price=20,
        buy_currency="chaos",
        sale_price=2,
        sale_currency="exalted",
        fee_pct=0,
        fixed_fee_sale_currency=1,
    )
    result = calculate_profit(request, {"divine": 1.0, "chaos": 0.02, "exalted": 0.5})

    assert result["buy_unit_divine"] == 0.4
    assert result["sale_unit_divine"] == 1
    assert result["gross_profit_per_item_divine"] == pytest.approx(0.1)
    assert result["fee_per_item_divine"] == 0.5
    assert result["net_profit_per_item_divine"] == pytest.approx(-0.4)


def test_profit_calculator_reports_missing_fx_instead_of_guessing():
    request = make_request(buy_currency="chaos", sale_currency="exalted")
    result = calculate_profit(request, {"divine": 1.0, "chaos": 0.02})

    assert result["status"] == "missing_fx"
    assert result["missing_fx_currencies"] == ["exalted"]
    assert result["gross_profit_total_divine"] is None
    assert result["net_profit_total_divine"] is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("fee_pct", -0.01),
        ("fee_pct", 100.01),
        ("fixed_fee_sale_currency", -0.01),
        ("buy_price", float("nan")),
        ("sale_price", float("inf")),
    ],
)
def test_profit_calculator_rejects_invalid_numeric_inputs(field, value):
    with pytest.raises(ValidationError):
        make_request(**{field: value})


def test_profit_calculator_warns_when_sale_price_is_only_a_listing():
    result = calculate_profit(make_request(sale_price_basis="listing"), {"divine": 1.0})
    assert "asking listing" in result["sale_price_warning"]
    assert "not a completed sale" in result["sale_price_warning"]


def test_profit_calculator_api_uses_only_fresh_store_rates(monkeypatch):
    from poe2_market_terminal import main

    monkeypatch.setattr(
        main.store,
        "get_currency_rates",
        lambda max_age_hours=24.0, league=None: {"divine": 1.0, "chaos": 0.02},
    )
    response = TestClient(main.app).post(
        "/api/profit/calculate",
        json={
            "buy_price": 20,
            "buy_currency": "chaos",
            "sale_price": 1,
            "sale_currency": "divine",
            "quantity": 3,
            "fee_pct": 0,
            "fixed_fee_sale_currency": 0,
            "sale_price_basis": "manual_estimate",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["gross_profit_total_divine"] == pytest.approx(1.8)
    assert payload["net_profit_total_divine"] == pytest.approx(1.8)
    assert payload["fee_assumption"]["source"] == "user_supplied"


def test_profit_calculator_api_returns_validation_error_for_invalid_fee():
    response = TestClient(__import__("poe2_market_terminal.main", fromlist=["app"]).app).post(
        "/api/profit/calculate",
        json={
            "buy_price": 1,
            "buy_currency": "divine",
            "sale_price": 2,
            "sale_currency": "divine",
            "fee_pct": 101,
            "fixed_fee_sale_currency": 0,
            "sale_price_basis": "listing",
        },
    )
    assert response.status_code == 422


def test_profit_calculator_api_uses_market_fx_freshness_window(monkeypatch):
    from poe2_market_terminal import main

    calls = []
    monkeypatch.setattr(
        main.store,
        "get_currency_rates",
        lambda max_age_hours=24.0, league=None: calls.append(max_age_hours) or {"divine": 1.0},
    )
    response = TestClient(main.app).post(
        "/api/profit/calculate",
        json={
            "buy_price": 1,
            "buy_currency": "divine",
            "sale_price": 2,
            "sale_currency": "divine",
            "fee_pct": 0,
            "fixed_fee_sale_currency": 0,
            "sale_price_basis": "completed_trade",
        },
    )
    assert response.status_code == 200
    assert calls == [24]
