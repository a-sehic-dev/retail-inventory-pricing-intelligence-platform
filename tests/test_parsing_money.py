from __future__ import annotations

from app.utils.parsing import parse_money_to_usd


def test_parse_money_decimal_comma_to_usd():
    usd = parse_money_to_usd("EUR 19,99", "EUR")
    assert usd is not None
    # fx is configurable; default in settings is 1.08
    assert abs(usd - (19.99 * 1.08)) < 0.0001


def test_parse_money_malformed_returns_none():
    assert parse_money_to_usd("$-", "USD") is None
    assert parse_money_to_usd("N/A", "USD") is None
    assert parse_money_to_usd("", "USD") is None

