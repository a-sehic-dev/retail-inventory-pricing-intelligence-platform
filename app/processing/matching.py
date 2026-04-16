from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz, process


@dataclass(frozen=True)
class MatchResult:
    matched: bool
    sku_canonical: str | None
    score: float
    method: str


def match_title_to_sku(
    *,
    title_key: str | None,
    known_title_keys_to_sku: dict[str, str],
    min_score: float = 88.0,
) -> MatchResult:
    if not title_key:
        return MatchResult(matched=False, sku_canonical=None, score=0.0, method="no-title")
    if not known_title_keys_to_sku:
        return MatchResult(matched=False, sku_canonical=None, score=0.0, method="no-catalog")

    if title_key in known_title_keys_to_sku:
        return MatchResult(matched=True, sku_canonical=known_title_keys_to_sku[title_key], score=100.0, method="exact-title-key")

    choice = process.extractOne(
        title_key,
        known_title_keys_to_sku.keys(),
        scorer=fuzz.token_sort_ratio,
    )
    if not choice:
        return MatchResult(matched=False, sku_canonical=None, score=0.0, method="no-match")
    best_key, score, _ = choice
    if float(score) < float(min_score):
        return MatchResult(matched=False, sku_canonical=None, score=float(score), method="fuzzy-below-threshold")
    return MatchResult(matched=True, sku_canonical=known_title_keys_to_sku[best_key], score=float(score), method="fuzzy-title")

