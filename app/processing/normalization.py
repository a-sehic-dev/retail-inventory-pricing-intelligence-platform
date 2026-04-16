from __future__ import annotations

import re


_SKU_CLEAN_RE = re.compile(r"[^A-Z0-9]+")


def normalize_sku(raw: object) -> str | None:
    if raw is None:
        return None
    s = str(raw).strip().upper()
    if not s:
        return None
    s = s.replace("_", "-")
    s = re.sub(r"\s+", "", s)
    s = s.replace("SKU", "SKU-") if s.startswith("SKU") and not s.startswith("SKU-") else s
    s = s.replace("--", "-")

    # If it looks like plain digits, assume it's a SKU code.
    if re.fullmatch(r"\d{4,8}", s):
        s = f"SKU-{s}"

    # Canonicalize: keep letters/digits; join with hyphen after SKU prefix if possible.
    cleaned = _SKU_CLEAN_RE.sub("-", s).strip("-")
    cleaned = re.sub(r"-{2,}", "-", cleaned)
    if cleaned.startswith("SKU-"):
        return cleaned
    if cleaned.startswith("SKU"):
        return cleaned.replace("SKU", "SKU-", 1)
    # If vendor uses other codes, preserve but normalized.
    return cleaned


def normalize_title(raw: object) -> str | None:
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    s = s.replace("\u00a0", " ")
    s = re.sub(r"\s+", " ", s)
    s = s.replace("USBC", "USB-C")
    return s


def normalize_title_key(raw: object) -> str | None:
    """
    Aggressive normalization used for fuzzy matching.
    """
    s = normalize_title(raw)
    if not s:
        return None
    s2 = s.lower()
    s2 = s2.replace("&", "and")
    s2 = re.sub(r"[^a-z0-9]+", " ", s2)
    s2 = re.sub(r"\s+", " ", s2).strip()
    return s2 or None

