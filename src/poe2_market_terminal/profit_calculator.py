"""Transparent single-item profit calculator with explicit fee and FX assumptions."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ProfitCalculationRequest(BaseModel):
    """Manual buy/sale scenario; fees are unknown until both fields are supplied."""

    model_config = ConfigDict(frozen=True)

    buy_price: float = Field(gt=0, le=1_000_000_000, allow_inf_nan=False)
    buy_currency: str = Field(pattern="^(divine|exalted|chaos)$")
    sale_price: float = Field(gt=0, le=1_000_000_000, allow_inf_nan=False)
    sale_currency: str = Field(pattern="^(divine|exalted|chaos)$")
    quantity: int = Field(default=1, ge=1, le=1_000_000)
    additional_cost_divine: float = Field(default=0, ge=0, le=1_000_000_000, allow_inf_nan=False)
    fee_pct: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)
    fixed_fee_sale_currency: float | None = Field(
        default=None, ge=0, le=1_000_000_000, allow_inf_nan=False
    )
    sale_price_basis: str = Field(pattern="^(listing|completed_trade|manual_estimate)$")


def calculate_profit(
    request: ProfitCalculationRequest, rates: dict[str, float]
) -> dict[str, object]:
    """Calculate gross profit and, only with complete user-entered fees, net profit.

    Rates express one unit of each currency in Divine. The caller supplies only
    fresh rates from the local observation store.
    """
    required = {request.buy_currency, request.sale_currency}
    missing = sorted(currency for currency in required if currency not in rates)
    common: dict[str, object] = {
        "buy_currency": request.buy_currency,
        "sale_currency": request.sale_currency,
        "quantity": request.quantity,
        "sale_price_basis": request.sale_price_basis,
        "fx_max_age_hours": 24,
        "automatic_trading": False,
        "fee_status": (
            "complete"
            if request.fee_pct is not None and request.fixed_fee_sale_currency is not None
            else "incomplete"
        ),
    }
    if missing:
        return {
            **common,
            "status": "missing_fx",
            "missing_fx_currencies": missing,
            "gross_profit_per_item_divine": None,
            "gross_profit_total_divine": None,
            "net_profit_per_item_divine": None,
            "net_profit_total_divine": None,
            "message": (
                "Fresh currency conversion is unavailable for "
                + ", ".join(missing)
                + ". Refresh market data or use Divine prices."
            ),
        }

    buy_rate = float(rates[request.buy_currency])
    sale_rate = float(rates[request.sale_currency])
    buy_per_item = request.buy_price * buy_rate
    sale_per_item = request.sale_price * sale_rate
    gross_per_item = sale_per_item - buy_per_item - request.additional_cost_divine
    gross_total = gross_per_item * request.quantity
    invested_per_item = buy_per_item + request.additional_cost_divine
    gross_roi = gross_per_item / invested_per_item * 100 if invested_per_item > 0 else None

    fees_complete = request.fee_pct is not None and request.fixed_fee_sale_currency is not None
    fee_per_item = None
    net_per_item = None
    net_total = None
    net_roi = None
    break_even_sale_divine = None
    if fees_complete:
        fee_per_item = (
            sale_per_item * request.fee_pct / 100
            + request.fixed_fee_sale_currency * sale_rate
        )
        net_per_item = gross_per_item - fee_per_item
        net_total = net_per_item * request.quantity
        net_roi = net_per_item / invested_per_item * 100 if invested_per_item > 0 else None
        if request.fee_pct < 100:
            break_even_sale_divine = (
                invested_per_item + request.fixed_fee_sale_currency * sale_rate
            ) / (1 - request.fee_pct / 100)

    basis_warning = {
        "listing": (
            "Sale input is an asking listing, not a completed sale. Treat the result as "
            "a scenario only; the listed price may not be realizable."
        ),
        "completed_trade": (
            "Completed trades are historical evidence, not a guarantee of your future sale price."
        ),
        "manual_estimate": (
            "Sale value is a manual estimate and has not been verified against a completed trade."
        ),
    }[request.sale_price_basis]
    return {
        **common,
        "status": "calculated" if fees_complete else "fee_assumptions_missing",
        "buy_unit_divine": round(buy_per_item, 6),
        "sale_unit_divine": round(sale_per_item, 6),
        "additional_cost_per_item_divine": round(request.additional_cost_divine, 6),
        "gross_profit_per_item_divine": round(gross_per_item, 6),
        "gross_profit_total_divine": round(gross_total, 6),
        "gross_roi_pct": round(gross_roi, 3) if gross_roi is not None else None,
        "fee_per_item_divine": round(fee_per_item, 6) if fee_per_item is not None else None,
        "fee_total_divine": (
            round(fee_per_item * request.quantity, 6) if fee_per_item is not None else None
        ),
        "net_profit_per_item_divine": round(net_per_item, 6) if net_per_item is not None else None,
        "net_profit_total_divine": round(net_total, 6) if net_total is not None else None,
        "net_roi_pct": round(net_roi, 3) if net_roi is not None else None,
        "break_even_sale_price_divine": (
            round(break_even_sale_divine, 6)
            if break_even_sale_divine is not None
            else None
        ),
        "fee_assumption": (
            {
                "percentage": request.fee_pct,
                "fixed_per_item_sale_currency": request.fixed_fee_sale_currency,
                "source": "user_supplied",
            }
            if fees_complete
            else None
        ),
        "sale_price_warning": basis_warning,
        "message": (
            "Gross result only. Enter both fee fields (use 0 when no fee applies) "
            "to calculate net profit."
            if not fees_complete
            else "Net result includes only the fee assumptions you entered."
        ),
    }
