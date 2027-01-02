"""FastAPI entry point for the local market terminal."""

from __future__ import annotations

import logging
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import __version__
from .alerts import matches_watch_target
from .config import Settings
from .crafting_ev import CraftingEVRequest, calculate_crafting_ev
from .currency_pulse import scan_currency_pulse
from .exchange_matrix import build_exchange_matrix
from .farm_research import (
    FarmRunEconomicsRequest,
    calculate_farm_run_economics,
    summarize_farm_research_history,
)
from .ingame_companion import normalize_hotkey
from .item_import import ItemTextRequest, parse_item_text
from .market_regime import summarize_market_regime
from .mod_valuation import (
    ModComboObservation,
    RegexRequest,
    build_stash_regex,
    summarize_mod_observations,
)
from .poe_ninja import PoeNinjaClient, PoeNinjaRateLimitError
from .price_check import (
    CandidateReviewRequest,
    PriceCheckRequest,
    PriceListingRequest,
    PriceSniperRequest,
    evaluate_listing,
    listing_observation,
    prepare_price_check,
    review_candidate,
)
from .price_scenarios import summarize_price_scenarios
from .research_suggestions import suggest_research_candidates
from .profit_calculator import ProfitCalculationRequest, calculate_profit
from .scanner import SUPPORTED_KINDS, scan_price_deviations
from .storage import MarketStore
from .worker import MarketBackgroundWorker

logger = logging.getLogger(__name__)

settings = Settings.from_env()
store = MarketStore(settings.database_path)
market_worker = MarketBackgroundWorker(store, settings)
web_dir = Path(__file__).parent / "web"

app = FastAPI(title="PoE 2 Market Terminal", version=__version__)

_CURRENT_LEAGUE_CACHE: tuple[str, float] | None = None
_CURRENT_LEAGUE_CACHE_SECONDS = 3600


def _resolve_current_league() -> tuple[str, bool]:
    global _CURRENT_LEAGUE_CACHE
    if settings.league:
        return settings.league, True
    now = monotonic()
    if (
        _CURRENT_LEAGUE_CACHE is not None
        and now - _CURRENT_LEAGUE_CACHE[1] < _CURRENT_LEAGUE_CACHE_SECONDS
    ):
        return _CURRENT_LEAGUE_CACHE[0], True
    try:
        league = PoeNinjaClient().current_league()
    except (RuntimeError, TypeError, ValueError):
        return "Current league unavailable", False
    _CURRENT_LEAGUE_CACHE = (league, now)
    return league, True


app.mount("/assets", StaticFiles(directory=web_dir), name="assets")


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(web_dir / "index.html")


@app.get("/api/health")
def health() -> dict[str, str | int]:
    return {
        "status": "ok",
        "version": __version__,
        "observations": store.count(),
        "mod_observations": store.mod_observation_count(),
    }


@app.get("/api/data/retention")
def data_retention_report(older_than_days: int = 90) -> dict[str, object]:
    """Show database age and potential observation cleanup counts; never delete data."""
    try:
        return store.data_retention_report(older_than_days)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/data/backup")
def download_database_backup() -> FileResponse:
    backup_dir = settings.data_dir / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"poe2-market-terminal-{stamp}.sqlite3"
    try:
        store.backup_to(backup_path)
    except (OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=500, detail=f"Could not create database backup: {exc}"
        ) from exc
    return FileResponse(
        backup_path, media_type="application/vnd.sqlite3", filename=backup_path.name
    )


@app.post("/api/data/restore")
async def restore_database_backup(request: Request) -> dict[str, object]:
    max_size = 512 * 1024 * 1024
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            declared_size = int(content_length)
        except ValueError as exc:
            raise HTTPException(
                status_code=400, detail="Invalid backup Content-Length header."
            ) from exc
        if declared_size < 0:
            raise HTTPException(status_code=400, detail="Invalid backup Content-Length header.")
        if declared_size > max_size:
            raise HTTPException(status_code=413, detail="Backup file exceeds the 512 MiB limit.")
    payload = await request.body()
    if not payload:
        raise HTTPException(status_code=400, detail="Choose a database backup file.")
    if len(payload) > max_size:
        raise HTTPException(status_code=413, detail="Backup file exceeds the 512 MiB limit.")

    backup_dir = settings.data_dir / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="wb", suffix=".sqlite3", prefix=".restore-upload-", dir=backup_dir, delete=False
    ) as handle:
        temp_path = Path(handle.name)
        handle.write(payload)
    try:
        worker_was_running = market_worker.is_running
        if worker_was_running and not market_worker.stop(timeout=None):
            raise HTTPException(
                status_code=503,
                detail="Market worker did not stop; database restore was not started.",
            )
        try:
            safety_backup = store.restore_from(temp_path)
        except (OSError, RuntimeError, ValueError) as exc:
            raise HTTPException(
                status_code=422, detail=f"Could not restore database: {exc}"
            ) from exc
        finally:
            if worker_was_running:
                market_worker.start()
        return {
            "status": "restored",
            "message": "Database restored. The previous database was saved as a safety backup.",
            "safety_backup": safety_backup.name if safety_backup else None,
        }
    finally:
        temp_path.unlink(missing_ok=True)


class PaperTradeRequest(BaseModel):
    action: str
    item_name: str = Field(min_length=1, max_length=200)
    quantity: float = Field(gt=0, le=1_000_000_000)
    unit_price: float = Field(gt=0, le=1_000_000_000)
    price_currency: str = Field(min_length=1, max_length=40)


class AppSettingsRequest(BaseModel):
    league_selection: str = Field(min_length=1, max_length=120)
    game_mode: str = Field(pattern="^(softcore|hardcore)$")
    hotkey: str = Field(min_length=3, max_length=40)
    notifications_enabled: bool = True
    sound_enabled: bool = True
    experience_mode: str = Field(default="guided", pattern="^(guided|pro)$")
    league_start_guide_enabled: bool = True

    @field_validator("hotkey")
    @classmethod
    def validate_hotkey(cls, value: str) -> str:
        return normalize_hotkey(value)


class ResearchQueueCreateRequest(BaseModel):
    item_family: str = Field(pattern="^(tablet|waystone)$")
    item_base: str = Field(min_length=1, max_length=160)
    tier: int = Field(ge=1, le=20)
    mods: list[str] = Field(default_factory=list, max_length=12)
    league: str = Field(min_length=1, max_length=120)
    priority: int = Field(default=50, ge=1, le=100)
    reason: str = Field(default="manual", min_length=1, max_length=80)
    notes: str = Field(default="", max_length=500)


class ResearchQueueUpdateRequest(BaseModel):
    status: str = Field(pattern="^(queued|ready_for_review|observed|stale|failed)$")
    notes: str | None = Field(default=None, max_length=500)


class CraftingRecipeSaveRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    request: CraftingEVRequest


class PaperRiskSettingsRequest(BaseModel):
    preset: str = Field(pattern="^(balanced|aggressive|custom)$")
    reserve_mode: str = Field(pattern="^(amount|percent)$")
    reserve_value: float = Field(ge=0, le=1_000_000_000)
    max_position_divine: float = Field(gt=0, le=1_000_000_000)
    max_invested_divine: float = Field(gt=0, le=1_000_000_000)
    max_loss_per_position_divine: float = Field(ge=0, le=1_000_000_000)
    max_open_positions: int = Field(ge=1, le=1000)


class PriceAlertCreateRequest(BaseModel):
    item_query: str = Field(min_length=2, max_length=160)
    league: str = Field(min_length=1, max_length=120)
    target_divine: float = Field(gt=0, le=1_000_000_000)
    max_age_hours: int = Field(default=24, ge=1, le=720)
    price_kind: str = Field(default="any", pattern="^(any|listing|completed_trade)$")
    item_base: str = Field(default="", max_length=200)
    item_family: str = Field(default="", pattern="^(|equipment|tablet|waystone)$")
    tier: int | None = Field(default=None, ge=1, le=20)
    mods: list[str] = Field(default_factory=list, max_length=12)
    mods_match: str = Field(default="contains", pattern="^(contains|exact)$")
    watch_type: str = Field(default="item", pattern="^(item|currency)$")
    min_discount_pct: float | None = Field(default=None, gt=0, le=95)
    expires_in_days: int | None = Field(default=None, ge=1, le=365)


class PriceAlertUpdateRequest(BaseModel):
    enabled: bool


class PlayerProfileRequest(BaseModel):
    divine_orbs: float = Field(ge=0, le=1_000_000_000)
    exalted_orbs: float = Field(ge=0, le=1_000_000_000)
    chaos_orbs: float = Field(ge=0, le=1_000_000_000)


def _settings_response() -> dict[str, object]:
    preferences = store.get_app_settings()
    selection = str(preferences["league_selection"])
    if selection == "current":
        active_league, league_available = _resolve_current_league()
    else:
        active_league = selection
        league_available = True
    return {
        **preferences,
        "active_league": active_league,
        "league_available": league_available,
    }


@app.get("/api/settings")
def get_app_settings() -> dict[str, object]:
    return _settings_response()


@app.put("/api/settings")
def save_app_settings(preferences: AppSettingsRequest) -> dict[str, object]:
    league_selection = preferences.league_selection.strip()
    if not league_selection:
        raise HTTPException(status_code=422, detail="Choose a league.")
    store.save_app_settings(
        league_selection=league_selection,
        game_mode=preferences.game_mode,
        hotkey=preferences.hotkey,
        notifications_enabled=preferences.notifications_enabled,
        sound_enabled=preferences.sound_enabled,
        experience_mode=preferences.experience_mode,
        league_start_guide_enabled=preferences.league_start_guide_enabled,
    )
    return _settings_response()


@app.get("/api/profile")
def get_player_profile() -> dict[str, object]:
    return store.get_player_profile()


@app.put("/api/profile")
def save_player_profile(profile: PlayerProfileRequest) -> dict[str, object]:
    return store.save_player_profile(profile.divine_orbs, profile.exalted_orbs, profile.chaos_orbs)


@app.get("/api/paper/risk-settings")
def get_paper_risk_settings() -> dict[str, object]:
    return store.get_paper_risk_settings()


@app.put("/api/paper/risk-settings")
def save_paper_risk_settings(request: PaperRiskSettingsRequest) -> dict[str, object]:
    if request.reserve_mode == "percent" and request.reserve_value > 100:
        raise HTTPException(status_code=422, detail="Reserve percentage cannot exceed 100%.")
    try:
        return store.save_paper_risk_settings(**request.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/paper")
def get_paper_portfolio() -> dict[str, object]:
    wallet = store.get_paper_wallet()
    active_league = str(_settings_response()["active_league"]).strip()
    required_fx_currencies = []
    if wallet is not None:
        required_fx_currencies = [
            currency
            for currency, balance in (
                ("exalted", wallet["exalted_balance"]),
                ("chaos", wallet["chaos_balance"]),
            )
            if float(balance) > 0
        ]
    fx_rate_evidence = store.get_currency_rate_evidence(
        league=active_league, required_currencies=required_fx_currencies
    )
    rates = {key: float(value["rate"]) for key, value in fx_rate_evidence.items()}
    positions = store.paper_positions()
    transactions = store.paper_transactions()
    cash_divine = None
    deployed_divine = sum(float(position["cost_divine"]) for position in positions)
    if wallet is not None:
        has_unpriced_currency = (
            float(wallet["exalted_balance"]) > 0 and "exalted" not in rates
        ) or (float(wallet["chaos_balance"]) > 0 and "chaos" not in rates)
        if not has_unpriced_currency:
            cash_divine = (
                float(wallet["divine_balance"])
                + float(wallet["exalted_balance"]) * rates.get("exalted", 0.0)
                + float(wallet["chaos_balance"]) * rates.get("chaos", 0.0)
            )
    market_quotes: dict[str, dict[str, object]] = {}
    now = datetime.now(UTC)
    for observation in store.recent_observations(limit=10000):
        key = observation.item_name.casefold()
        observed_at = (
            observation.observed_at.replace(tzinfo=UTC)
            if observation.observed_at.tzinfo is None
            else observation.observed_at.astimezone(UTC)
        )
        age_seconds = (now - observed_at).total_seconds()
        # Only fresh observations from the active league may mark a position.
        # Estimates and implausibly future-dated records are never executable evidence.
        if (
            active_league
            and active_league != "Current league unavailable"
            and observation.league.casefold() == active_league.casefold()
            and key not in market_quotes
            and observation.price_kind.value in {"listing", "completed_trade"}
            and -300 <= age_seconds <= 36 * 3600
        ):
            value = observation.normalized_divine()
            if value is not None:
                market_quotes[key] = {
                    "price": value,
                    "source": observation.source,
                    "observed_at": observation.observed_at.isoformat(),
                    "price_kind": observation.price_kind.value,
                    "league": observation.league,
                    "quote_currency": observation.price_currency,
                    "age_hours": round(max(0.0, age_seconds) / 3600, 2),
                }
    for position in positions:
        quote = market_quotes.get(str(position["item_name"]).casefold())
        market_price = float(quote["price"]) if quote is not None else None
        position["market_price_divine"] = market_price
        position["market_value_divine"] = (
            market_price * float(position["quantity"]) if market_price is not None else None
        )
        position["unrealized_pnl_divine"] = (
            float(position["market_value_divine"]) - float(position["cost_divine"])
            if position["market_value_divine"] is not None
            else None
        )
        position["market_price_source"] = quote["source"] if quote else None
        position["market_price_observed_at"] = quote["observed_at"] if quote else None
        position["market_price_kind"] = quote["price_kind"] if quote else None
        position["market_price_league"] = quote["league"] if quote else None
        position["market_price_quote_currency"] = quote["quote_currency"] if quote else None
        position["market_price_age_hours"] = quote["age_hours"] if quote else None
    unrealized_values = [position["unrealized_pnl_divine"] for position in positions]
    unrealized_pnl = (
        sum(float(value) for value in unrealized_values)
        if all(value is not None for value in unrealized_values)
        else None
    )
    risk_settings = store.get_paper_risk_settings()
    risk_warnings: list[str] = []
    if deployed_divine > float(risk_settings["max_invested_divine"]) + 1e-9:
        risk_warnings.append(
            "Current deployed capital exceeds the configured invested-capital limit."
        )
    if any(
        float(position["cost_divine"]) > float(risk_settings["max_position_divine"]) + 1e-9
        for position in positions
    ):
        risk_warnings.append(
            "At least one open position exceeds the configured per-position limit."
        )
    if len(positions) > int(risk_settings["max_open_positions"]):
        risk_warnings.append("The number of open positions exceeds the configured limit.")
    if cash_divine is not None:
        portfolio_value_at_cost = cash_divine + deployed_divine
        required_reserve = (
            float(risk_settings["reserve_value"])
            if risk_settings["reserve_mode"] == "amount"
            else portfolio_value_at_cost * float(risk_settings["reserve_value"]) / 100.0
        )
        if cash_divine < required_reserve - 1e-9:
            risk_warnings.append("Available cash is below the configured protected reserve.")
    return {
        "initialized": wallet is not None,
        "wallet": wallet,
        "rates": rates,
        "fx_rate_evidence": fx_rate_evidence,
        "positions": positions,
        "transactions": transactions,
        "risk_settings": risk_settings,
        "risk_warnings": risk_warnings,
        "summary": {
            "cash_divine": cash_divine,
            "deployed_divine": deployed_divine,
            "equity_at_cost_divine": (
                cash_divine + deployed_divine if cash_divine is not None else None
            ),
            "realized_pnl_divine": store.paper_realized_pnl(),
            "unrealized_pnl_divine": unrealized_pnl,
        },
    }


@app.post("/api/paper/initialize")
def initialize_paper_portfolio() -> dict[str, object]:
    try:
        store.initialize_paper_wallet()
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return get_paper_portfolio()


@app.post("/api/paper/trades", status_code=201)
def create_paper_trade(trade: PaperTradeRequest) -> dict[str, object]:
    active_league = str(_settings_response()["active_league"]).strip()
    currency_aliases = {
        "divine": "divine",
        "divine orb": "divine",
        "exalted": "exalted",
        "exalted orb": "exalted",
        "chaos": "chaos",
        "chaos orb": "chaos",
    }
    target_currency = currency_aliases.get(trade.price_currency.strip().casefold())
    required_fx_currencies = [target_currency] if target_currency else []
    wallet = store.get_paper_wallet()
    if trade.action.casefold() == "buy" and wallet is not None:
        required_fx_currencies.extend(
            currency
            for currency, balance in (
                ("exalted", wallet["exalted_balance"]),
                ("chaos", wallet["chaos_balance"]),
            )
            if float(balance) > 0
        )
    fx_rate_evidence = store.get_currency_rate_evidence(
        league=active_league, required_currencies=required_fx_currencies
    )
    rates = {key: float(value["rate"]) for key, value in fx_rate_evidence.items()}
    try:
        result = store.execute_paper_trade(
            action=trade.action.casefold(),
            item_name=trade.item_name,
            quantity=trade.quantity,
            unit_price=trade.unit_price,
            price_currency=trade.price_currency,
            rates=rates,
            rate_evidence=fx_rate_evidence,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"trade": result, "portfolio": get_paper_portfolio()}


@app.post("/api/price-check/prepare")
def prepare_ingame_price_check(request: PriceCheckRequest) -> dict[str, object]:
    try:
        return prepare_price_check(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/price-check/observations", status_code=201)
def save_price_check_observation(request: PriceListingRequest) -> dict[str, object]:
    observation = listing_observation(request)
    observation_id = store.add_observation(observation)
    if request.mods:
        base = request.item_base.casefold()
        family = "waystone" if "waystone" in base else "tablet" if "tablet" in base else "equipment"
        store.add_mod_observation(
            ModComboObservation(
                source=observation.source,
                league=request.league,
                item_base=request.item_base.strip(),
                item_name=request.item_name.strip(),
                item_family=request.item_family or family,
                tier=request.tier,
                mods=request.mods,
                price_amount=request.price_amount,
                price_currency=request.price_currency.strip(),
                price_kind=observation.price_kind,
            )
        )
    return {
        "id": observation_id,
        "observation": observation.model_dump(mode="json"),
        "message": "User-verified asking-price listing saved to market history.",
    }


@app.post("/api/price-check/evaluate")
def evaluate_price_check_listing(request: PriceSniperRequest) -> dict[str, object]:
    """Evaluate a manually reviewed listing against exact, fresh local history."""
    try:
        return evaluate_listing(request, store.recent_observations(limit=10_000))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/price-check/review")
def review_price_check_candidate(request: CandidateReviewRequest) -> dict[str, object]:
    """Join listing evidence, exact mod valuation and an optional profit scenario."""
    try:
        return review_candidate(
            request,
            store.recent_observations(limit=10_000),
            store.recent_mod_observations(limit=10_000),
            store.get_currency_rates(
                max_age_hours=24,
                league=str(_settings_response()["active_league"]).strip(),
            ),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/market/observations")
def market_observations(limit: int = 100) -> list[dict[str, object]]:
    return [item.model_dump(mode="json") for item in store.recent_observations(limit)]


@app.get("/api/scanner/opportunities")
def scanner_opportunities(
    min_deviation_pct: float = 15.0,
    limit: int = 100,
    max_age_hours: int = 72,
    league: str | None = None,
) -> dict[str, object]:
    try:
        # Validate query limits even when the selected league is unavailable.
        scan_price_deviations(
            [],
            min_deviation_pct=min_deviation_pct,
            max_age_hours=max_age_hours,
            limit=limit,
        )
        active_league = (league or str(_settings_response()["active_league"])).strip()
        if not active_league or active_league == "Current league unavailable":
            return {
                "league": active_league,
                "opportunities": [],
                "count": 0,
                "method": "Scanner requires an available active league.",
                "minimum_history": 3,
                "arbitrage_status": "Not measurable from current one-sided aggregate listing snapshots; no executable buy/sell spread is assumed.",
            }
        observations = [
            observation
            for observation in store.recent_observations(limit=10000)
            if observation.league.casefold() == active_league.casefold()
        ]
        opportunities = scan_price_deviations(
            observations,
            min_deviation_pct=min_deviation_pct,
            max_age_hours=max_age_hours,
            limit=limit,
        )
        now = datetime.now(UTC)
        mod_observations = [
            item
            for item in store.recent_mod_observations(limit=10000)
            if item.league.casefold() == active_league.casefold()
            and item.price_kind.value in SUPPORTED_KINDS
            and (
                now
                - (
                    item.observed_at.replace(tzinfo=UTC)
                    if item.observed_at.tzinfo is None
                    else item.observed_at.astimezone(UTC)
                )
            ).total_seconds()
            <= 36 * 3600
            and (
                now
                - (
                    item.observed_at.replace(tzinfo=UTC)
                    if item.observed_at.tzinfo is None
                    else item.observed_at.astimezone(UTC)
                )
            ).total_seconds()
            >= -300
        ]
        mod_valuations = summarize_mod_observations(mod_observations)
        for opportunity in opportunities:
            mods = tuple(sorted(str(mod).casefold() for mod in opportunity["mods"]))
            matches = [
                valuation
                for valuation in mod_valuations
                if str(valuation["item_base"]).casefold()
                == str(opportunity["item_base"] or "").casefold()
                and str(valuation["league"]).casefold() == active_league.casefold()
                and str(valuation["item_family"]).casefold()
                == str(opportunity["item_family"] or "").casefold()
                and valuation["tier"] == opportunity["tier"]
                and tuple(sorted(str(mod).casefold() for mod in valuation["mods"])) == mods
                and valuation["price_kind"] == opportunity["price_kind"]
                and str(valuation["latest_source"]).casefold()
                == str(opportunity["source"]).casefold()
                and str(valuation["price_currency"]).casefold()
                == str(opportunity["price_currency"]).casefold()
            ]
            opportunity["mod_market_context"] = (
                {
                    "price_kind": matches[0]["price_kind"],
                    "price_currency": matches[0]["price_currency"],
                    "sample_count": matches[0]["sample_count"],
                    "priced_sample_count": matches[0]["priced_sample_count"],
                    "median_divine": matches[0]["median_divine"],
                    "min_divine": matches[0]["min_divine"],
                    "max_divine": matches[0]["max_divine"],
                    "premium_vs_base_divine": matches[0]["premium_vs_base_divine"],
                    "source": matches[0]["latest_source"],
                    "observed_at": matches[0]["latest_observed_at"],
                    "interpretation": "Exact base/mod/league/price-kind quote history; context only, not a guaranteed sale price or crafting probability.",
                }
                if matches
                else None
            )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "league": active_league,
        "opportunities": opportunities,
        "count": len(opportunities),
        "method": "Latest quote versus the prior median for the same exact item identity, league and price kind; ranked by evidence quality, freshness, dispersion and reported volume where available.",
        "minimum_history": 3,
        "arbitrage_status": "Not measurable from current one-sided aggregate listing snapshots; no executable buy/sell spread is assumed.",
    }


@app.get("/api/market/currency-pulse")
def market_currency_pulse(
    league: str | None = None,
    min_change_pct: float = 8.0,
    max_age_hours: int = 36,
    limit: int = 30,
) -> dict[str, object]:
    active_league = (league or str(_settings_response()["active_league"])).strip()
    if not active_league or active_league == "Current league unavailable":
        return {
            "league": active_league,
            "signals": [],
            "count": 0,
            "method": "Currency trend analysis requires an available active league.",
            "limitations": ["The active league could not be resolved; no signals were calculated."],
        }
    try:
        signals = scan_currency_pulse(
            store.recent_observations(limit=10000),
            league=active_league,
            min_change_pct=min_change_pct,
            max_age_hours=max_age_hours,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "league": active_league,
        "signals": signals,
        "count": len(signals),
        "method": (
            "Currency listing snapshots compared with their rolling seven-day median "
            "and recent three-snapshot momentum."
        ),
        "limitations": [
            "Prices remain in the source feed's quote currency.",
            "Signals are research candidates, not executable buy/sell orders.",
            "The public feed does not expose a complete order book or guaranteed sale proceeds.",
        ],
    }


@app.get("/api/market/regime")
def market_regime(
    league: str | None = None,
    max_age_hours: int = 36,
    min_samples: int = 4,
) -> dict[str, object]:
    active_league = (league or str(_settings_response()["active_league"])).strip()
    if not active_league or active_league == "Current league unavailable":
        return {
            "league": active_league,
            "status": "insufficient",
            "tracked_assets": 0,
            "up": 0,
            "down": 0,
            "flat": 0,
            "breadth_pct": None,
            "categories": [],
            "assets": [],
            "limitations": ["The active league could not be resolved; no regime was calculated."],
        }
    try:
        return summarize_market_regime(
            store.recent_observations(limit=10000),
            league=active_league,
            max_age_hours=max_age_hours,
            min_samples=min_samples,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/market/price-scenarios")
def market_price_scenarios(
    league: str | None = None,
    max_age_hours: int = 168,
    min_samples: int = 6,
    limit: int = 50,
) -> dict[str, object]:
    """Return empirical historical price-change ranges, never a forward forecast."""
    active_league = (league or str(_settings_response()["active_league"])).strip()
    if not active_league or active_league == "Current league unavailable":
        return {
            "league": active_league,
            "scenario_count": 0,
            "eligible_series": 0,
            "scenarios": [],
            "limitations": [
                "The active league could not be resolved; no scenarios were calculated."
            ],
        }
    try:
        return summarize_price_scenarios(
            store.recent_observations(limit=10000),
            league=active_league,
            max_age_hours=max_age_hours,
            min_samples=min_samples,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/market/exchange-matrix")
def market_exchange_matrix(
    league: str | None = None,
    max_age_hours: int = 36,
    limit: int = 250,
) -> dict[str, object]:
    active_league = (league or str(_settings_response()["active_league"])).strip()
    if not active_league or active_league == "Current league unavailable":
        return {
            "league": active_league,
            "currencies": [],
            "pairs": [],
            "pair_count": 0,
            "limitations": ["The active league could not be resolved; no rates were calculated."],
        }
    try:
        return build_exchange_matrix(
            store.recent_observations(limit=10000),
            league=active_league,
            max_age_hours=max_age_hours,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/research-queue/suggestions")
def get_research_queue_suggestions(
    max_age_hours: int = 36,
    min_samples: int = 3,
    limit: int = 50,
) -> list[dict[str, object]]:
    active_league = str(_settings_response()["active_league"]).strip()
    if not active_league or active_league == "Current league unavailable":
        return []
    try:
        return suggest_research_candidates(
            store.recent_mod_observations(limit=10000),
            store.list_research_tasks(),
            league=active_league,
            max_age_hours=max_age_hours,
            min_samples=min_samples,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/research-queue")
def get_research_queue(status: str | None = None) -> list[dict[str, object]]:
    return store.list_research_tasks(status)


@app.post("/api/research-queue")
def add_research_queue_task(request: ResearchQueueCreateRequest) -> dict[str, object]:
    return store.add_research_task(**request.model_dump())


@app.patch("/api/research-queue/{task_id}")
def update_research_queue_task(
    task_id: int, request: ResearchQueueUpdateRequest
) -> dict[str, object]:
    try:
        result = store.update_research_task(task_id, **request.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="Research task not found.")
    return result


@app.delete("/api/research-queue/{task_id}")
def delete_research_queue_task(task_id: int) -> dict[str, bool]:
    if not store.delete_research_task(task_id):
        raise HTTPException(status_code=404, detail="Research task not found.")
    return {"deleted": True}


@app.get("/api/crafting/recipes")
def list_crafting_recipes() -> list[dict[str, object]]:
    return store.list_crafting_recipes()


@app.post("/api/crafting/recipes")
def save_crafting_recipe(request: CraftingRecipeSaveRequest) -> dict[str, object]:
    try:
        return store.save_crafting_recipe(request.name, request.request.model_dump(mode="json"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.delete("/api/crafting/recipes/{recipe_id}")
def delete_crafting_recipe(recipe_id: int) -> dict[str, bool]:
    if not store.delete_crafting_recipe(recipe_id):
        raise HTTPException(status_code=404, detail="Saved crafting strategy not found.")
    return {"deleted": True}


def _crafting_market_context(request: CraftingEVRequest) -> dict[str, object]:
    """Return exact, fresh market observations as references, never as EV assumptions."""
    target_mods = tuple(sorted(mod.casefold() for mod in request.target_mods))
    if not target_mods:
        return {
            "status": "not_requested",
            "price_observations": [],
            "probabilities_from_market": False,
            "expected_sale_prices_from_market": False,
            "interpretation": "Add exact target modifiers to show matching market observations.",
        }

    active_league = str(_settings_response()["active_league"]).strip()
    if not active_league or active_league == "Current league unavailable":
        return {
            "status": "league_unavailable",
            "league": active_league,
            "price_observations": [],
            "probabilities_from_market": False,
            "expected_sale_prices_from_market": False,
            "interpretation": "Market context is unavailable until an active league is selected.",
        }

    now = datetime.now(UTC)
    comparable = []
    for observation in store.recent_mod_observations(limit=10000):
        observed_at = (
            observation.observed_at.replace(tzinfo=UTC)
            if observation.observed_at.tzinfo is None
            else observation.observed_at.astimezone(UTC)
        )
        age_seconds = (now - observed_at).total_seconds()
        if (
            observation.league.casefold() == active_league.casefold()
            and observation.item_base.casefold() == request.item_base.casefold()
            and observation.item_family.casefold() == request.item_family.casefold()
            and observation.tier == request.tier
            and observation.price_kind.value in SUPPORTED_KINDS
            and -300 <= age_seconds <= 36 * 3600
        ):
            comparable.append(observation)

    summaries = summarize_mod_observations(comparable)
    matches = [
        summary
        for summary in summaries
        if tuple(sorted(str(mod).casefold() for mod in summary["mods"])) == target_mods
    ]
    price_observations = []
    for summary in matches:
        latest = datetime.fromisoformat(str(summary["latest_observed_at"]))
        if latest.tzinfo is None:
            latest = latest.replace(tzinfo=UTC)
        price_observations.append(
            {
                "price_kind": summary["price_kind"],
                "price_currency": summary["price_currency"],
                "sample_count": summary["sample_count"],
                "priced_sample_count": summary["priced_sample_count"],
                "median_price": summary["median_price"],
                "min_price": summary["min_price"],
                "max_price": summary["max_price"],
                "median_divine": summary["median_divine"],
                "premium_vs_base_divine": summary["premium_vs_base_divine"],
                "source": summary["latest_source"],
                "observed_at": summary["latest_observed_at"],
                "age_hours": round(max(0.0, (now - latest).total_seconds() / 3600), 2),
                "interpretation": (
                    "Observed asking listings; not guaranteed sale proceeds."
                    if summary["price_kind"] == "listing"
                    else "Observed completed trades; historical evidence, not a guaranteed future sale."
                ),
            }
        )

    return {
        "status": "matched" if price_observations else "no_matching_observations",
        "league": active_league,
        "item_base": request.item_base,
        "item_family": request.item_family,
        "tier": request.tier,
        "target_mods": list(request.target_mods),
        "price_observations": price_observations,
        "probabilities_from_market": False,
        "expected_sale_prices_from_market": False,
        "interpretation": (
            "Exact base, family, tier, modifier, league, price-kind and quote-currency observations. "
            "Reference only: market data does not alter crafting probabilities or EV inputs."
        ),
    }


@app.post("/api/crafting/ev")
def crafting_ev(request: CraftingEVRequest) -> dict[str, object]:
    result = calculate_crafting_ev(request)
    result["market_context"] = _crafting_market_context(request)
    return result


@app.get("/api/farm-research/summary")
def get_farm_research_summary(limit: int = 500) -> list[dict[str, object]]:
    """Aggregate saved batch samples by activity and league."""
    try:
        samples = store.list_farm_research_runs(limit=limit)
        return summarize_farm_research_history(samples)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/farm-research/runs")
def list_farm_research_runs(limit: int = 100) -> list[dict[str, object]]:
    try:
        return store.list_farm_research_runs(limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/farm-research/runs", status_code=201)
def create_farm_research_run(request: FarmRunEconomicsRequest) -> dict[str, object]:
    result = calculate_farm_run_economics(request)
    return store.create_farm_research_run(request.model_dump(), result)


@app.put("/api/farm-research/runs/{run_id}")
def update_farm_research_run(run_id: int, request: FarmRunEconomicsRequest) -> dict[str, object]:
    result = calculate_farm_run_economics(request)
    saved = store.update_farm_research_run(run_id, request.model_dump(), result)
    if saved is None:
        raise HTTPException(status_code=404, detail="Farm research sample not found.")
    return saved


@app.delete("/api/farm-research/runs/{run_id}")
def delete_farm_research_run(run_id: int) -> dict[str, bool]:
    if not store.delete_farm_research_run(run_id):
        raise HTTPException(status_code=404, detail="Farm research sample not found.")
    return {"deleted": True}


@app.post("/api/farm-research/calculate")
def calculate_farm_research(request: FarmRunEconomicsRequest) -> dict[str, object]:
    """Summarize manually recorded farm-run outcomes without inventing drop odds."""
    return calculate_farm_run_economics(request)


@app.post("/api/profit/calculate")
def calculate_single_item_profit(request: ProfitCalculationRequest) -> dict[str, object]:
    """Calculate gross/net scenario using fresh currency rates from the active league."""
    active_league = str(_settings_response()["active_league"]).strip()
    rates = store.get_currency_rates(max_age_hours=24, league=active_league)
    return calculate_profit(request, rates)


@app.get("/api/alerts")
def list_price_alerts() -> list[dict[str, object]]:
    alerts = store.list_price_alerts()
    observations = store.recent_observations(limit=10000)
    now = datetime.now(UTC)
    for alert in alerts:
        latest = next(
            (
                observation
                for observation in observations
                if matches_watch_target(alert, observation)
            ),
            None,
        )
        if latest is None:
            alert["last_observed"] = None
            continue
        observed_at = (
            latest.observed_at.replace(tzinfo=UTC)
            if latest.observed_at.tzinfo is None
            else latest.observed_at.astimezone(UTC)
        )
        age_hours = (now - observed_at).total_seconds() / 3600
        freshness = (
            "future"
            if age_hours < -0.05
            else ("fresh" if age_hours <= int(alert["max_age_hours"]) else "stale")
        )
        alert["last_observed"] = {
            "item_name": latest.item_name,
            "price_divine": latest.normalized_divine(),
            "price_amount": latest.price_amount,
            "price_currency": latest.price_currency,
            "category": latest.category.value,
            "price_kind": latest.price_kind.value,
            "source": latest.source,
            "observed_at": observed_at.isoformat(),
            "age_hours": round(max(0.0, age_hours), 2),
            "freshness": freshness,
        }
    return alerts


@app.post("/api/alerts", status_code=201)
def create_price_alert(request: PriceAlertCreateRequest) -> dict[str, object]:
    try:
        return store.create_price_alert(**request.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.patch("/api/alerts/{alert_id}")
def update_price_alert(alert_id: int, request: PriceAlertUpdateRequest) -> dict[str, object]:
    result = store.update_price_alert(alert_id, enabled=request.enabled)
    if result is None:
        raise HTTPException(status_code=404, detail="Price alert not found.")
    return result


@app.delete("/api/alerts/{alert_id}")
def delete_price_alert(alert_id: int) -> dict[str, bool]:
    if not store.delete_price_alert(alert_id):
        raise HTTPException(status_code=404, detail="Price alert not found.")
    return {"deleted": True}


@app.get("/api/alerts/events")
def list_price_alert_events(limit: int = 100, unread_only: bool = False) -> list[dict[str, object]]:
    try:
        return store.list_price_alert_events(limit=limit, unread_only=unread_only)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/alerts/events/unread-count")
def unread_price_alert_event_count() -> dict[str, int]:
    return {"unread_count": store.count_unread_price_alert_events()}


@app.post("/api/alerts/events/{event_id}/read")
def mark_price_alert_event_read(event_id: int) -> dict[str, bool]:
    if not store.mark_price_alert_event_read(event_id):
        raise HTTPException(status_code=404, detail="Alert event not found.")
    return {"read": True}


@app.get("/api/mods/valuations")
def mod_valuations(
    limit: int = 500,
    league: str | None = None,
) -> list[dict[str, object]]:
    observations = store.recent_mod_observations(limit)
    active_league = (league or str(_settings_response()["active_league"])).strip()
    if not active_league or active_league == "Current league unavailable":
        return []
    selected = [
        observation
        for observation in observations
        if observation.league.casefold() == active_league.casefold()
    ]
    return summarize_mod_observations(selected)


@app.on_event("startup")
def start_market_worker() -> None:
    market_worker.start()


@app.on_event("shutdown")
def stop_market_worker() -> None:
    market_worker.stop()


@app.get("/api/worker/status")
def market_worker_status() -> dict[str, object]:
    return market_worker.status()


@app.get("/api/sources/poe-ninja/leagues")
def poe_ninja_leagues() -> list[dict[str, str]]:
    try:
        return PoeNinjaClient().leagues()
    except PoeNinjaRateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/sources/poe-ninja/sync")
def sync_poe_ninja() -> dict[str, object]:
    try:
        result = market_worker.run_once()
    except PoeNinjaRateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected error while syncing poe.ninja market data")
        raise HTTPException(
            status_code=502,
            detail=f"poe.ninja sync failed unexpectedly: {exc}",
        ) from exc
    return {
        **result,
        "rare_items": "Not supplied by the documented public poe.ninja economy API. Paste item text and record a verified asking price in Mod Intelligence.",
    }


@app.post("/api/mods/parse-item")
def parse_mod_item(request: ItemTextRequest) -> dict[str, object]:
    try:
        return parse_item_text(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/mods/observations", status_code=201)
def add_mod_observation(observation: ModComboObservation) -> dict[str, object]:
    observation_id = store.add_mod_observation(observation)
    return {
        "id": observation_id,
        "normalized_divine": observation.normalized_divine(),
        "message": "Observation stored. This is a market observation, not a guaranteed mod value.",
    }


@app.post("/api/mods/regex")
def create_mod_regex(request: RegexRequest) -> dict[str, object]:
    return build_stash_regex(request)


def run() -> None:
    uvicorn.run("poe2_market_terminal.main:app", host="127.0.0.1", port=8765, reload=False)


if __name__ == "__main__":
    run()
