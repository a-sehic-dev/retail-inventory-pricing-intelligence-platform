from __future__ import annotations

from app.config import settings


def fx_to_usd(currency: str) -> float:
    c = (currency or "").strip().upper()
    if c in ("USD", "$", "US$"):
        return 1.0
    if c == "EUR":
        return float(settings.fx_usd_per_eur)
    if c == "GBP":
        return float(settings.fx_usd_per_gbp)
    # Unknown currencies treated as USD to avoid blowing up ingestion.
    return 1.0

