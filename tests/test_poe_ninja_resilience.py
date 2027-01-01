from poe2_market_terminal.poe_ninja import EXCHANGE_TYPES, ITEM_TYPES, PoeNinjaClient


def test_collect_continues_after_one_category_returns_invalid_json(monkeypatch):
    client = PoeNinjaClient()
    requested = []
    failed_type = EXCHANGE_TYPES[1]

    def get_json(path, params=None):
        requested.append((path, params["type"]))
        if params["type"] == failed_type:
            raise RuntimeError("poe.ninja returned invalid JSON for exchange/current/overview")
        if path == "exchange/current/overview":
            return {
                "core": {
                    "primary": "divine",
                    "items": [{"id": "divine", "name": "Divine Orb"}],
                },
                "lines": [],
            }
        return {"lines": []}

    monkeypatch.setattr(client, "_get_json", get_json)

    market, combos, counts = client.collect("Standard")

    assert market == []
    assert combos == []
    assert failed_type not in counts
    assert set(counts) == (set(EXCHANGE_TYPES) - {failed_type}) | set(ITEM_TYPES)
    assert len(requested) == len(EXCHANGE_TYPES) + len(ITEM_TYPES)
    assert client.last_collection_errors == {
        failed_type: "poe.ninja returned invalid JSON for exchange/current/overview"
    }


def test_collect_still_fails_if_every_category_is_unavailable(monkeypatch):
    import pytest

    client = PoeNinjaClient()

    def unavailable(_path, params=None):
        raise RuntimeError(f"provider unavailable for {params['type']}")

    monkeypatch.setattr(client, "_get_json", unavailable)

    with pytest.raises(RuntimeError, match="Required poe.ninja Currency category failed"):
        client.collect("Standard")
    assert client.last_collection_errors == {
        "Currency": "provider unavailable for Currency"
    }


def test_collect_stops_immediately_on_rate_limit(monkeypatch):
    import pytest

    from poe2_market_terminal.poe_ninja import PoeNinjaRateLimitError

    client = PoeNinjaClient()
    requested = []

    def limited(_path, params=None):
        requested.append(params["type"])
        raise PoeNinjaRateLimitError(params["type"], 3600)

    monkeypatch.setattr(client, "_get_json", limited)

    with pytest.raises(PoeNinjaRateLimitError):
        client.collect("Standard")

    assert requested == [EXCHANGE_TYPES[0]]
