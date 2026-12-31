"""Rate-limited client for poe.ninja's documented public PoE 2 economy API."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .market import MarketCategory, MarketObservation, PriceKind
from .mod_valuation import ModComboObservation

BASE_URL = "https://poe.ninja/poe2/api/economy"
USER_AGENT = "PoE2MarketTerminal/0.1.0 (local desktop market research)"


class PoeNinjaRateLimitError(RuntimeError):
    """HTTP 429 with the provider's requested cooldown, when supplied."""

    def __init__(self, path: str, retry_after_seconds: int):
        self.retry_after_seconds = max(60, retry_after_seconds)
        super().__init__(
            f"poe.ninja rate limit reached for {path}; retry in at least "
            f"{self.retry_after_seconds} seconds."
        )


def _retry_after_seconds(value: str | None) -> int:
    if not value:
        return 3600
    try:
        return max(60, int(float(value)))
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=UTC)
            return max(60, int((retry_at - datetime.now(UTC)).total_seconds()))
        except (TypeError, ValueError, OverflowError):
            return 3600


_HTTP_CACHE: dict[str, dict[str, object]] = {}
ITEM_TYPES = (
    "UniqueTablets",
    "PrecursorTablets",
    "UniqueWeapons",
    "UniqueArmours",
    "UniqueAccessories",
    "UniqueFlasks",
    "UniqueCharms",
    "UniqueJewels",
    "UniqueSanctumRelics",
)


def _modifier_text(values: object) -> list[str]:
    if not isinstance(values, list):
        return []
    result: list[str] = []
    for value in values:
        text = value.get("text") if isinstance(value, dict) else value
        if isinstance(text, str) and text.strip():
            result.append(text.strip())
    return result


def observations_from_overview(
    payload: dict[str, object],
    *,
    league: str,
    item_type: str,
    primary_currency: str,
) -> tuple[list[MarketObservation], list[ModComboObservation]]:
    """Convert supported poe.ninja overview rows without inventing sales data."""
    market: list[MarketObservation] = []
    combos: list[ModComboObservation] = []
    lines = payload.get("lines", [])
    if not isinstance(lines, list):
        return market, combos

    currency = primary_currency.strip() or "Unknown"
    divine = currency.casefold() in {"divine", "divine orb", "divine-orb"}
    for line in lines:
        if not isinstance(line, dict):
            continue
        name = str(line.get("name") or line.get("baseType") or "").strip()
        base = str(line.get("baseType") or name).strip()
        try:
            price = float(line.get("primaryValue") or 0)
        except (TypeError, ValueError):
            continue
        if not name or not base or price <= 0:
            continue

        source_id = str(line.get("itemId") or line.get("detailsId") or line.get("id") or "")
        explicit_mods = _modifier_text(line.get("explicitModifiers"))
        market.append(
            MarketObservation(
                source="poe.ninja economy API",
                source_id=source_id or None,
                league=league,
                item_name=name,
                category=(
                    MarketCategory.TABLET
                    if "tablet" in item_type.casefold()
                    else MarketCategory.UNIQUE
                ),
                price_amount=price,
                price_currency=currency,
                divine_value=price if divine else None,
                price_kind=PriceKind.LISTING,
            )
        )
        combos.append(
            ModComboObservation(
                source="poe.ninja economy API",
                league=league,
                item_base=base,
                item_name=name,
                item_family="tablet" if "tablet" in item_type.casefold() else "equipment",
                mods=explicit_mods,
                price_amount=price,
                price_currency=currency,
                divine_value=price if divine else None,
                price_kind=PriceKind.LISTING,
            )
        )
    return market, combos


def currency_observations_from_overview(
    payload: dict[str, object],
    *,
    league: str,
    primary_currency: str,
) -> list[MarketObservation]:
    """Convert exchange overview rows into source-attributed currency listings."""
    lines = payload.get("lines", [])
    if not isinstance(lines, list):
        return []
    result: list[MarketObservation] = []
    for line in lines:
        if not isinstance(line, dict):
            continue
        name = str(line.get("currencyTypeName") or line.get("name") or "").strip()
        try:
            price = float(line.get("primaryValue") or 0)
        except (TypeError, ValueError):
            continue
        if not name or price <= 0:
            continue
        source_id = str(line.get("currencyTypeId") or line.get("id") or "")
        result.append(
            MarketObservation(
                source="poe.ninja economy API",
                source_id=source_id or None,
                league=league,
                item_name=name,
                category=MarketCategory.CURRENCY,
                price_amount=price,
                price_currency=primary_currency,
                divine_value=(
                    price
                    if primary_currency.casefold() in {"divine", "divine orb", "divine-orb"}
                    else None
                ),
                price_kind=PriceKind.LISTING,
            )
        )
    return result


class PoeNinjaClient:
    """Small synchronous client; intended for hourly refreshes, not rapid polling."""

    def _get_json(self, path: str, params: dict[str, str] | None = None) -> object:
        url = f"{BASE_URL}/{path.lstrip('/')}"
        if params:
            url = f"{url}?{urlencode(params)}"
        headers = {
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        cached = _HTTP_CACHE.get(url)
        if cached:
            if cached.get("etag"):
                headers["If-None-Match"] = str(cached["etag"])
            if cached.get("last_modified"):
                headers["If-Modified-Since"] = str(cached["last_modified"])
        request = Request(url, headers=headers)
        try:
            with urlopen(request, timeout=25) as response:
                payload = json.loads(response.read().decode("utf-8"))
                _HTTP_CACHE[url] = {
                    "etag": response.headers.get("ETag"),
                    "last_modified": response.headers.get("Last-Modified"),
                    "payload": payload,
                }
                return payload
        except HTTPError as exc:
            if exc.code == 304 and cached is not None:
                return cached["payload"]
            if exc.code == 429:
                raise PoeNinjaRateLimitError(
                    path, _retry_after_seconds(exc.headers.get("Retry-After"))
                ) from exc
            raise RuntimeError(f"poe.ninja request failed for {path}: {exc}") from exc
        except (URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"poe.ninja request failed for {path}: {exc}") from exc

    def leagues(self) -> list[dict[str, str]]:
        payload = self._get_json("leagues")
        if not isinstance(payload, list):
            raise TypeError("poe.ninja returned an unexpected league response.")
        return [
            {"id": str(row["id"]), "name": str(row.get("name") or row["id"])}
            for row in payload
            if isinstance(row, dict) and row.get("id")
        ]

    def current_league(self) -> str:
        leagues = self.leagues()
        if not leagues:
            raise RuntimeError("No active PoE 2 league was returned by poe.ninja.")
        return leagues[0]["id"]

    def collect(
        self, league: str
    ) -> tuple[list[MarketObservation], list[ModComboObservation], dict[str, int]]:
        exchange = self._get_json(
            "exchange/current/overview", {"league": league, "type": "Currency"}
        )
        core = exchange.get("core", {}) if isinstance(exchange, dict) else {}
        primary = str(core.get("primary") or "") if isinstance(core, dict) else ""
        if not primary:
            raise RuntimeError("Could not determine the price currency from poe.ninja.")

        market: list[MarketObservation] = currency_observations_from_overview(
            exchange if isinstance(exchange, dict) else {},
            league=league,
            primary_currency=primary,
        )
        combos: list[ModComboObservation] = []
        counts: dict[str, int] = {"Currency": len(market)}
        for item_type in ITEM_TYPES:
            payload = self._get_json(
                "stash/current/item/overview",
                {"league": league, "type": item_type},
            )
            found_market, found_combos = observations_from_overview(
                payload if isinstance(payload, dict) else {},
                league=league,
                item_type=item_type,
                primary_currency=primary,
            )
            market.extend(found_market)
            combos.extend(found_combos)
            counts[item_type] = len(found_market)
        return market, combos, counts
