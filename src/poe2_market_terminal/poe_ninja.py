"""Rate-limited client for poe.ninja's documented public PoE 2 economy API."""

from __future__ import annotations

import json
import math
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .market import MarketCategory, MarketObservation, PriceKind
from .mod_valuation import ModComboObservation

BASE_URL = "https://poe.ninja/poe2/api/economy"
USER_AGENT = "PoE2MarketTerminal/0.1.0 (+https://github.com/OPuder/PoE-2-Market-Terminal)"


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


def _provider_response_metadata(headers: object) -> str:
    """Expose useful provider/CDN diagnostics without dumping arbitrary headers."""
    get = getattr(headers, "get", None)
    if not callable(get):
        return ""
    fields = []
    for name in ("Server", "CF-Ray", "X-Request-Id", "X-Correlation-Id", "Via", "Date"):
        value = get(name)
        if value:
            normalized = " ".join(str(value).split())[:100]
            fields.append(f"{name}={normalized}")
    return "; ".join(fields)


_HTTP_CACHE: dict[str, dict[str, object]] = {}
EXCHANGE_TYPES = (
    "Currency",
    "Fragments",
    "Abyss",
    "UncutGems",
    "LineageSupportGems",
    "Essences",
    "SoulCores",
    "Idols",
    "Runes",
    "Ritual",
    "Expedition",
    "Delirium",
    "Breach",
    "Verisium",
    "Forgemarks",
)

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
        if not name or not base or not math.isfinite(price) or price <= 0:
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
                price_kind=PriceKind.ESTIMATE,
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
                price_kind=PriceKind.ESTIMATE,
            )
        )
    return market, combos


def _optional_float(value: object) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) and parsed > 0 else None


def _nonnegative_float(value: object) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) and parsed >= 0 else None


def _display_currency_name(value: str) -> str:
    known = {
        "divine": "Divine Orb",
        "chaos": "Chaos Orb",
        "exalted": "Exalted Orb",
    }
    return known.get(value.casefold(), value)


def _core_item_names(core: object) -> dict[str, str]:
    if not isinstance(core, dict):
        return {}
    items = core.get("items", [])
    result: dict[str, str] = {}
    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict) and item.get("id") and item.get("name"):
                result[str(item["id"])] = str(item["name"])
    elif isinstance(items, dict):
        for item_id, item in items.items():
            if isinstance(item, dict) and item.get("name"):
                result[str(item_id)] = str(item["name"])
            elif isinstance(item, str):
                result[str(item_id)] = item
    return result


def _primary_currency_name(payload: dict[str, object], fallback: str = "") -> str:
    core = payload.get("core", {})
    if not isinstance(core, dict):
        return fallback
    primary_id = str(core.get("primary") or fallback).strip()
    if not primary_id:
        return fallback
    return _core_item_names(core).get(primary_id, _display_currency_name(primary_id))


def exchange_observations_from_overview(
    payload: dict[str, object],
    *,
    league: str,
    exchange_type: str,
    primary_currency: str,
) -> list[MarketObservation]:
    """Convert a documented poe.ninja exchange overview into observations.

    The response's core.items metadata maps line IDs to human-readable names.
    primaryValue is the value in core.primary; volume and max-volume metadata
    are retained for later liquidity-aware opportunity ranking.
    """
    lines = payload.get("lines", [])
    if not isinstance(lines, list):
        return []
    core = payload.get("core", {})
    item_names = _core_item_names(core)
    primary = _primary_currency_name(payload, primary_currency) or primary_currency
    category = (
        MarketCategory.CURRENCY
        if exchange_type.casefold() == "currency"
        else MarketCategory.EXCHANGE
    )
    result: list[MarketObservation] = []
    for line in lines:
        if not isinstance(line, dict):
            continue
        item_id = line.get("id") or line.get("currencyTypeId")
        metadata_name = item_names.get(str(item_id)) if item_id is not None else None
        name = str(line.get("currencyTypeName") or line.get("name") or metadata_name or "").strip()
        price = _optional_float(line.get("primaryValue"))
        if not name or price is None:
            continue
        max_volume_id = line.get("maxVolumeCurrency")
        if isinstance(max_volume_id, dict):
            max_volume_name = str(max_volume_id.get("name") or "").strip() or None
        elif max_volume_id is not None:
            max_volume_name = item_names.get(
                str(max_volume_id), _display_currency_name(str(max_volume_id))
            )
        else:
            max_volume_name = None
        divine = primary.casefold() in {"divine", "divine orb", "divine-orb"}
        result.append(
            MarketObservation(
                source="poe.ninja economy API",
                source_id=str(item_id) if item_id is not None else None,
                league=league,
                item_name=name,
                category=category,
                price_amount=price,
                price_currency=primary,
                divine_value=price if divine else None,
                exchange_type=exchange_type,
                volume_primary_value=_nonnegative_float(line.get("volumePrimaryValue")),
                max_volume_currency=max_volume_name,
                max_volume_rate=_optional_float(line.get("maxVolumeRate")),
                sparkline=line.get("sparkline"),
                price_kind=PriceKind.COMPLETED_TRADE,
            )
        )
    return result


def currency_observations_from_overview(
    payload: dict[str, object],
    *,
    league: str,
    primary_currency: str,
) -> list[MarketObservation]:
    """Backward-compatible parser for the Currency exchange overview."""
    return exchange_observations_from_overview(
        payload,
        league=league,
        exchange_type="Currency",
        primary_currency=primary_currency,
    )


class PoeNinjaClient:
    """Small synchronous client; intended for hourly refreshes, not rapid polling."""

    def _get_json(
        self,
        path: str,
        params: dict[str, str] | None = None,
        *,
        _retried: bool = False,
    ) -> object:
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
        request_target = path.lstrip("/")
        if params:
            request_target = f"{request_target}?{urlencode(params)}"
        try:
            with urlopen(request, timeout=25) as response:
                raw_body = response.read()
                try:
                    payload = json.loads(raw_body.decode("utf-8-sig"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    content_type = response.headers.get("Content-Type", "unknown content type")
                    metadata = _provider_response_metadata(response.headers)
                    metadata_text = f"; {metadata}" if metadata else ""
                    preview = raw_body.decode("utf-8", errors="replace").strip()
                    preview = " ".join(preview.split())[:160] or "<empty response>"
                    status = getattr(response, "status", 200)
                    raise RuntimeError(
                        f"poe.ninja returned invalid JSON for {request_target} "
                        f"(HTTP {status}, content-type {content_type}{metadata_text}); "
                        f"response: {preview}"
                    ) from exc
                _HTTP_CACHE[url] = {
                    "etag": response.headers.get("ETag"),
                    "last_modified": response.headers.get("Last-Modified"),
                    "payload": payload,
                }
                return payload
        except HTTPError as exc:
            if exc.code in {500, 502, 503, 504} and not _retried:
                exc.read()
                _HTTP_CACHE.pop(url, None)
                time.sleep(0.25)
                return self._get_json(path, params, _retried=True)
            if exc.code == 304 and cached is not None:
                return cached["payload"]
            if exc.code == 429:
                raise PoeNinjaRateLimitError(
                    request_target, _retry_after_seconds(exc.headers.get("Retry-After"))
                ) from exc
            raw_body = exc.read()
            content_type = exc.headers.get("Content-Type", "unknown content type")
            metadata = _provider_response_metadata(exc.headers)
            metadata_text = f"; {metadata}" if metadata else ""
            preview = raw_body.decode("utf-8", errors="replace").strip()
            preview = " ".join(preview.split())[:160] or "<empty response>"
            raise RuntimeError(
                f"poe.ninja request failed for {request_target} "
                f"(HTTP {exc.code}, content-type {content_type}{metadata_text}); "
                f"response: {preview}"
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise RuntimeError(f"poe.ninja request failed for {request_target}: {exc}") from exc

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
        market: list[MarketObservation] = []
        combos: list[ModComboObservation] = []
        counts: dict[str, int] = {}
        self.last_collection_errors: dict[str, str] = {}
        primary = ""
        for exchange_type in EXCHANGE_TYPES:
            try:
                payload = self._get_json(
                    "exchange/current/overview",
                    {"league": league, "type": exchange_type},
                )
                if not isinstance(payload, dict) or not isinstance(payload.get("lines"), list):
                    raise RuntimeError(
                        f"Unexpected poe.ninja {exchange_type} overview payload; "
                        "expected an object containing a lines array."
                    )
                overview = payload
                primary_for_type = _primary_currency_name(overview, primary)
                if not primary_for_type:
                    raise RuntimeError(
                        f"Could not determine the price currency for {exchange_type} from poe.ninja."
                    )
                if not primary:
                    primary = primary_for_type
                found = exchange_observations_from_overview(
                    overview,
                    league=league,
                    exchange_type=exchange_type,
                    primary_currency=primary_for_type,
                )
                market.extend(found)
                counts[exchange_type] = len(found)
            except PoeNinjaRateLimitError:
                raise
            except (RuntimeError, TypeError, ValueError, KeyError) as exc:
                self.last_collection_errors[exchange_type] = str(exc)
                if exchange_type == "Currency":
                    raise RuntimeError(
                        f"Required poe.ninja Currency category failed; "
                        f"cannot establish the reference currency: {exc}"
                    ) from exc
        if not primary:
            raise RuntimeError("poe.ninja Currency category did not provide a reference currency.")
        for item_type in ITEM_TYPES:
            try:
                payload = self._get_json(
                    "stash/current/item/overview",
                    {"league": league, "type": item_type},
                )
                if not isinstance(payload, dict) or not isinstance(payload.get("lines"), list):
                    raise RuntimeError(
                        f"Unexpected poe.ninja {item_type} overview payload; "
                        "expected an object containing a lines array."
                    )
                found_market, found_combos = observations_from_overview(
                    payload,
                    league=league,
                    item_type=item_type,
                    primary_currency=primary,
                )
                market.extend(found_market)
                combos.extend(found_combos)
                counts[item_type] = len(found_market)
            except PoeNinjaRateLimitError:
                raise
            except (RuntimeError, TypeError, ValueError, KeyError) as exc:
                self.last_collection_errors[item_type] = str(exc)
        if not counts:
            raise RuntimeError("All poe.ninja categories failed; no market snapshot was collected.")
        return market, combos, counts
