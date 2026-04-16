from __future__ import annotations

from app.processing.normalization import normalize_sku


def test_normalize_sku_variants():
    assert normalize_sku(" sku_1201 ") == "SKU-1201"
    assert normalize_sku("SKU1201") == "SKU-1201"
    assert normalize_sku("sku-1201") == "SKU-1201"
    assert normalize_sku("SKU--1201") == "SKU-1201"

