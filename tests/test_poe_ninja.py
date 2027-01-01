import pytest

from poe2_market_terminal.poe_ninja import observations_from_overview


def test_tablet_overview_creates_estimated_value_and_complete_mod_combo():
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
    assert market[0].price_kind.value == "estimate"
    assert combos[0].price_kind.value == "estimate"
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
    assert rows[0].price_kind.value == "completed_trade"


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


def test_poe_ninja_http_cache_reuses_payload_after_not_modified(monkeypatch):
    from urllib.error import HTTPError

    from poe2_market_terminal import poe_ninja

    poe_ninja._HTTP_CACHE.clear()
    calls = []

    class Response:
        def __init__(self):
            self.headers = {
                "ETag": "market-v1",
                "Last-Modified": "Wed, 01 Jan 2027 00:00:00 GMT",
            }

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"lines": [{"name": "Divine Orb"}]}'

    def fake_urlopen(request, timeout):
        calls.append((request, timeout))
        if len(calls) == 1:
            return Response()
        raise HTTPError(request.full_url, 304, "Not Modified", {}, None)

    monkeypatch.setattr(poe_ninja, "urlopen", fake_urlopen)
    client = poe_ninja.PoeNinjaClient()

    first = client._get_json("exchange/current/overview", {"league": "Standard"})
    second = client._get_json("exchange/current/overview", {"league": "Standard"})

    assert first == second
    assert len(calls) == 2
    assert calls[0][1] == 25
    assert calls[1][0].get_header("If-none-match") == "market-v1"
    poe_ninja._HTTP_CACHE.clear()


def test_poe_ninja_http_429_uses_retry_after_header(monkeypatch):
    from urllib.error import HTTPError

    from poe2_market_terminal import poe_ninja

    def rate_limited(request, timeout):
        raise HTTPError(request.full_url, 429, "Too Many Requests", {"Retry-After": "120"}, None)

    monkeypatch.setattr(poe_ninja, "urlopen", rate_limited)

    with pytest.raises(poe_ninja.PoeNinjaRateLimitError) as error:
        poe_ninja.PoeNinjaClient()._get_json("leagues")

    assert error.value.retry_after_seconds == 120


def test_poe_ninja_http_errors_and_network_errors_are_normalized(monkeypatch):
    from urllib.error import HTTPError, URLError

    from poe2_market_terminal import poe_ninja

    def server_error(request, timeout):
        raise HTTPError(request.full_url, 503, "Unavailable", {}, None)

    monkeypatch.setattr(poe_ninja, "urlopen", server_error)
    with pytest.raises(RuntimeError, match="request failed"):
        poe_ninja.PoeNinjaClient()._get_json("leagues")

    def network_error(request, timeout):
        raise URLError("offline")

    monkeypatch.setattr(poe_ninja, "urlopen", network_error)
    with pytest.raises(RuntimeError, match="request failed") as network:
        poe_ninja.PoeNinjaClient()._get_json(
            "exchange/current/overview",
            {"league": "Conquerors of Wraeclast", "type": "Currency"},
        )
    assert "league=Conquerors+of+Wraeclast" in str(network.value)
    assert "type=Currency" in str(network.value)


def test_poe_ninja_invalid_json_is_reported_as_runtime_error(monkeypatch):
    from poe2_market_terminal import poe_ninja

    class Response:
        def __init__(self):
            self.headers = {}

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b"{not-json"

    monkeypatch.setattr(poe_ninja, "urlopen", lambda *_args, **_kwargs: Response())

    with pytest.raises(RuntimeError, match="invalid JSON"):
        poe_ninja.PoeNinjaClient()._get_json("leagues")


def test_poe_ninja_league_endpoint_filters_invalid_rows_and_requires_active_league(
    monkeypatch,
):
    from poe2_market_terminal import poe_ninja

    client = poe_ninja.PoeNinjaClient()
    monkeypatch.setattr(
        client,
        "_get_json",
        lambda _path, _params=None: [
            {"id": "standard", "name": "Standard"},
            {"id": "hardcore"},
            {"name": "Missing ID"},
            None,
        ],
    )

    leagues = client.leagues()
    assert leagues == [
        {"id": "standard", "name": "Standard"},
        {"id": "hardcore", "name": "hardcore"},
    ]
    assert client.current_league() == "standard"

    monkeypatch.setattr(client, "_get_json", lambda _path, _params=None: [])
    with pytest.raises(RuntimeError, match="No active"):
        client.current_league()


def test_poe_ninja_league_endpoint_rejects_unexpected_payload(monkeypatch):
    from poe2_market_terminal import poe_ninja

    client = poe_ninja.PoeNinjaClient()
    monkeypatch.setattr(client, "_get_json", lambda _path, _params=None: {"leagues": []})

    with pytest.raises(TypeError, match="unexpected league"):
        client.leagues()


def test_poe_ninja_collect_requests_all_supported_exchange_and_item_categories():
    from poe2_market_terminal.poe_ninja import EXCHANGE_TYPES, ITEM_TYPES, PoeNinjaClient

    class RecordingClient(PoeNinjaClient):
        def __init__(self):
            self.requests = []

        def _get_json(self, path, params=None):
            self.requests.append((path, params))
            if path == "exchange/current/overview":
                return {
                    "core": {
                        "primary": "divine",
                        "items": [{"id": "divine", "name": "Divine Orb"}],
                    },
                    "lines": [],
                }
            return {"lines": []}

    client = RecordingClient()
    market, combos, counts = client.collect("Standard")

    assert market == []
    assert combos == []
    assert len(client.requests) == len(EXCHANGE_TYPES) + len(ITEM_TYPES)
    assert all(params["league"] == "Standard" for _path, params in client.requests)
    assert set(counts) == set(EXCHANGE_TYPES) | set(ITEM_TYPES)
    assert all(count == 0 for count in counts.values())


def test_poe_ninja_collect_fails_when_exchange_primary_currency_is_unknown():
    from poe2_market_terminal.poe_ninja import PoeNinjaClient

    class MissingPrimaryClient(PoeNinjaClient):
        def _get_json(self, path, params=None):
            return {"lines": []}

    with pytest.raises(RuntimeError, match="price currency"):
        MissingPrimaryClient().collect("Standard")


def test_poe_ninja_http_500_includes_exact_league_and_category(monkeypatch):
    from io import BytesIO
    from urllib.error import HTTPError

    from poe2_market_terminal import poe_ninja

    def server_error(request, timeout):
        raise HTTPError(
            request.full_url,
            500,
            "Internal Server Error",
            {
                "Content-Type": "text/plain; charset=utf-8",
                "Server": "cloudflare",
                "CF-Ray": "abc123-test",
                "X-Request-Id": "request-456",
            },
            BytesIO(b"Internal Server"),
        )

    monkeypatch.setattr(poe_ninja, "urlopen", server_error)
    monkeypatch.setattr(poe_ninja.time, "sleep", lambda _seconds: None)

    with pytest.raises(RuntimeError) as error:
        poe_ninja.PoeNinjaClient()._get_json(
            "exchange/current/overview",
            {"league": "Conquerors of Wraeclast", "type": "Currency"},
        )

    message = str(error.value)
    assert "HTTP 500" in message
    assert "league=Conquerors+of+Wraeclast" in message
    assert "type=Currency" in message
    assert "Internal Server" in message
    assert "Server=cloudflare" in message
    assert "CF-Ray=abc123-test" in message
    assert "X-Request-Id=request-456" in message


def test_poe_ninja_html_error_page_reports_status_content_type_and_preview(monkeypatch):
    from poe2_market_terminal import poe_ninja

    class Response:
        def __init__(self):
            self.headers = {"Content-Type": "text/html; charset=utf-8"}
            self.status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b"<!doctype html><title>Gateway maintenance</title>"

    monkeypatch.setattr(poe_ninja, "urlopen", lambda *_args, **_kwargs: Response())

    with pytest.raises(RuntimeError) as error:
        poe_ninja.PoeNinjaClient()._get_json(
            "exchange/current/overview", {"league": "Conquerors of Wraeclast", "type": "Currency"}
        )

    message = str(error.value)
    assert "exchange/current/overview" in message
    assert "HTTP 200" in message
    assert "text/html" in message
    assert "Gateway maintenance" in message


def test_poe_ninja_retries_transient_500_without_stale_conditional_headers(monkeypatch):
    from io import BytesIO
    from urllib.error import HTTPError

    from poe2_market_terminal import poe_ninja

    poe_ninja._HTTP_CACHE.clear()
    url = f"{poe_ninja.BASE_URL}/exchange/current/overview?league=Standard"
    poe_ninja._HTTP_CACHE[url] = {"etag": "stale-etag", "payload": {"old": True}}
    calls = []

    class Response:
        status = 200

        def __init__(self):
            self.headers = {"Content-Type": "application/json", "ETag": "fresh-etag"}

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"lines": [{"name": "Recovered"}]}'

    def flaky_urlopen(request, timeout):
        calls.append(request)
        if len(calls) == 1:
            assert request.get_header("If-none-match") == "stale-etag"
            raise HTTPError(
                request.full_url,
                500,
                "Internal Server Error",
                {"Content-Type": "text/plain"},
                BytesIO(b"Internal Server"),
            )
        return Response()

    monkeypatch.setattr(poe_ninja, "urlopen", flaky_urlopen)
    monkeypatch.setattr(poe_ninja.time, "sleep", lambda _seconds: None)
    payload = poe_ninja.PoeNinjaClient()._get_json(
        "exchange/current/overview", {"league": "Standard"}
    )

    assert payload == {"lines": [{"name": "Recovered"}]}
    assert len(calls) == 2
    assert calls[1].get_header("If-none-match") is None
    assert poe_ninja._HTTP_CACHE[url]["etag"] == "fresh-etag"
    poe_ninja._HTTP_CACHE.clear()



@pytest.mark.parametrize(
    "invalid",
    [float("nan"), float("inf"), float("-inf")],
)
def test_overview_parsers_reject_non_finite_market_values(invalid):
    from poe2_market_terminal.poe_ninja import exchange_observations_from_overview

    market, combos = observations_from_overview(
        {
            "lines": [
                {"name": "Invalid unique", "baseType": "Unique", "primaryValue": invalid},
                {"name": "Valid unique", "baseType": "Unique", "primaryValue": 2.5},
            ]
        },
        league="Standard",
        item_type="UniqueWeapons",
        primary_currency="Divine Orb",
    )
    exchanges = exchange_observations_from_overview(
        {
            "lines": [
                {
                    "currencyTypeName": "Invalid exchange",
                    "primaryValue": invalid,
                    "volumePrimaryValue": invalid,
                    "maxVolumeRate": invalid,
                },
                {
                    "currencyTypeName": "Valid exchange",
                    "primaryValue": 0.5,
                    "volumePrimaryValue": 0,
                    "maxVolumeRate": 2,
                },
            ]
        },
        league="Standard",
        exchange_type="Currency",
        primary_currency="Divine Orb",
    )

    assert [item.item_name for item in market] == ["Valid unique"]
    assert [item.item_name for item in combos] == ["Valid unique"]
    assert [item.item_name for item in exchanges] == ["Valid exchange"]
    assert exchanges[0].volume_primary_value == 0
    assert exchanges[0].max_volume_rate == 2


def test_exchange_parser_drops_non_finite_optional_liquidity_values():
    from poe2_market_terminal.poe_ninja import exchange_observations_from_overview

    rows = exchange_observations_from_overview(
        {
            "lines": [
                {
                    "currencyTypeName": "Fracturing Orb",
                    "primaryValue": 0.4,
                    "volumePrimaryValue": float("inf"),
                    "maxVolumeRate": float("nan"),
                }
            ]
        },
        league="Standard",
        exchange_type="Fragments",
        primary_currency="Divine Orb",
    )

    assert len(rows) == 1
    assert rows[0].price_amount == 0.4
    assert rows[0].volume_primary_value is None
    assert rows[0].max_volume_rate is None



def test_collect_reports_malformed_secondary_category_payloads_as_partial_errors():
    from poe2_market_terminal.poe_ninja import EXCHANGE_TYPES, ITEM_TYPES, PoeNinjaClient

    class MalformedClient(PoeNinjaClient):
        def _get_json(self, path, params=None):
            category = params["type"]
            if category == "Currency":
                return {
                    "core": {
                        "primary": "divine",
                        "items": [{"id": "divine", "name": "Divine Orb"}],
                    },
                    "lines": [],
                }
            if category in {"Breach", "UniqueWeapons"}:
                return {"lines": "not-an-array"}
            return {"lines": []}

    client = MalformedClient()
    market, combos, counts = client.collect("Standard")

    assert market == []
    assert combos == []
    assert set(counts) == (set(EXCHANGE_TYPES) | set(ITEM_TYPES)) - {"Breach", "UniqueWeapons"}
    assert set(client.last_collection_errors) == {"Breach", "UniqueWeapons"}
    assert "lines array" in client.last_collection_errors["Breach"]
    assert "lines array" in client.last_collection_errors["UniqueWeapons"]


def test_collect_fails_when_required_currency_payload_has_wrong_shape():
    from poe2_market_terminal.poe_ninja import PoeNinjaClient

    class MalformedCurrencyClient(PoeNinjaClient):
        def _get_json(self, path, params=None):
            return {"lines": "not-an-array"}

    with pytest.raises(RuntimeError, match="Required poe.ninja Currency category failed"):
        MalformedCurrencyClient().collect("Standard")
