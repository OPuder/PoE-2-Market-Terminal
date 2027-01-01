import pytest
from pydantic import ValidationError

from poe2_market_terminal.farm_research import (
    FarmRunEconomicsRequest,
    calculate_farm_run_economics,
)


def make_request(**overrides):
    values = {
        "activity_name": "Breachstone",
        "league": "Standard",
        "runs_completed": 10,
        "duration_minutes": 120,
        "entry_cost_per_run_divine": 0.2,
        "additional_cost_total_divine": 0.5,
        "rewards": [
            {
                "name": "Splinter",
                "quantity": 100,
                "unit_value_divine": 0.01,
                "value_basis": "completed_trade",
            },
            {
                "name": "Catalyst",
                "quantity": 20,
                "unit_value_divine": 0.02,
                "value_basis": "manual_estimate",
            },
        ],
    }
    values.update(overrides)
    return FarmRunEconomicsRequest(**values)


def test_farm_sample_calculates_cost_revenue_net_roi_and_hourly_result():
    result = calculate_farm_run_economics(make_request())
    assert result["total_cost_divine"] == pytest.approx(2.5)
    assert result["known_reward_value_divine"] == pytest.approx(1.4)
    assert result["net_result_divine"] == pytest.approx(-1.1)
    assert result["net_per_run_divine"] == pytest.approx(-0.11)
    assert result["net_per_hour_divine"] == pytest.approx(-0.55)
    assert result["roi_pct"] == pytest.approx(-44)
    assert result["reward_rows"][0]["value_basis"] == "completed_trade"
    assert result["automatic_farming_or_trading"] is False


def test_farm_sample_withholds_net_when_any_nonzero_reward_is_unpriced():
    result = calculate_farm_run_economics(
        make_request(
            rewards=[
                {
                    "name": "Known",
                    "quantity": 10,
                    "unit_value_divine": 0.1,
                    "value_basis": "listing",
                },
                {
                    "name": "Unknown drop",
                    "quantity": 1,
                    "unit_value_divine": None,
                    "value_basis": "unknown",
                },
            ]
        )
    )
    assert result["known_reward_value_divine"] == pytest.approx(1)
    assert result["total_reward_value_divine"] is None
    assert result["net_result_divine"] is None
    assert result["roi_pct"] is None
    assert result["unpriced_rewards"] == ["Unknown drop"]


def test_zero_quantity_unpriced_reward_does_not_block_sample_result():
    result = calculate_farm_run_economics(
        make_request(
            rewards=[
                {
                    "name": "Not dropped",
                    "quantity": 0,
                    "unit_value_divine": None,
                    "value_basis": "unknown",
                },
                {
                    "name": "Currency",
                    "quantity": 10,
                    "unit_value_divine": 0.1,
                    "value_basis": "completed_trade",
                },
            ]
        )
    )
    assert result["net_result_divine"] is not None
    assert result["unpriced_rewards"] == []


def test_farm_sample_requires_unique_reward_names_and_positive_run_count():
    with pytest.raises(ValidationError, match="unique"):
        make_request(
            rewards=[
                {"name": "same", "quantity": 1, "unit_value_divine": 1},
                {"name": "SAME", "quantity": 2, "unit_value_divine": 2},
            ]
        )
    with pytest.raises(ValidationError):
        make_request(runs_completed=0)


def test_farm_sample_api_returns_explicitly_measured_result():
    from fastapi.testclient import TestClient

    from poe2_market_terminal.main import app

    response = TestClient(app).post(\n        "/api/farm-research/calculate", json=make_request().model_dump()\n    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["sample_basis"] == "observed_sample"
    assert "No drop rates" in payload["limitations"][1]
