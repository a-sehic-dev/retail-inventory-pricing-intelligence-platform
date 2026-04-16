from __future__ import annotations

import math
import re
from datetime import datetime

from dateutil import parser as date_parser

from app.utils.fx import fx_to_usd


_CURRENCY_SYMBOLS = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
}


def parse_datetime(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    s = str(value).strip()
    if not s:
        return None

    # Two common ambiguities in operations exports:
    # - day-first (EU) vs month-first (US)
    # Prefer month-first unless the first token is >12.
    dayfirst = False
    m = re.match(r"^\s*(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", s)
    if m:
        first = int(m.group(1))
        second = int(m.group(2))
        if first > 12 and second <= 12:
            dayfirst = True
    try:
        return date_parser.parse(s, fuzzy=True, dayfirst=dayfirst)
    except Exception:
        return None


_MONEY_CLEAN_RE = re.compile(r"[^0-9,\.\-]+")


def parse_money_to_usd(value: object, currency: str | None) -> float | None:
    """
    Parse money strings commonly found in feeds and convert to USD.

    Handles:
      - "$1,234.56"
      - "EUR 19,99"
      - "19.99 usd"
      - empty, "N/A", "$-"
    """
    if value is None:
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return None
        return float(value) * fx_to_usd(currency or "USD")

    s = str(value).strip()
    if not s:
        return None
    if s.upper() in {"N/A", "NA", "NULL", "NONE"}:
        return None
    if s in {"$-", "-", "--"}:
        return None

    inferred_currency = currency or ""
    for sym, cur in _CURRENCY_SYMBOLS.items():
        if sym in s and not inferred_currency:
            inferred_currency = cur
            break

    s2 = s.upper().replace("USD", "").replace("EUR", "").replace("GBP", "")
    s2 = _MONEY_CLEAN_RE.sub("", s2)

    # Detect decimal comma: "19,99"
    if s2.count(",") == 1 and s2.count(".") == 0:
        s2 = s2.replace(",", ".")
    else:
        # remove thousands separators
        s2 = s2.replace(",", "")

    try:
        amt = float(s2)
    except Exception:
        return None
    return amt * fx_to_usd(inferred_currency or currency or "USD")


def parse_int(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return int(value)
    s = str(value).strip()
    if not s:
        return None
    try:
        return int(float(s))
    except Exception:
        return None

