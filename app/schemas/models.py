from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ProductOut(BaseModel):
    sku: str = Field(..., examples=["SKU-1201"])
    product_title: str | None = None
    category: str | None = None
    active: bool = True
    created_at: datetime


class OrderOut(BaseModel):
    order_id: str
    channel: str
    order_date: datetime
    sku: str
    units: int
    revenue_usd: float
    cogs_usd: float
    gross_profit_usd: float
    margin_pct: float


class InventoryOut(BaseModel):
    snapshot_date: datetime
    warehouse: str
    sku: str
    on_hand: int
    reserved: int
    inbound: int
    reorder_point: int | None = None


class SupplierCostOut(BaseModel):
    supplier: str
    sku: str
    unit_cost_usd: float
    lead_time_days: int | None = None
    moq_units: int | None = None
    last_updated: datetime | None = None


class CompetitorPriceOut(BaseModel):
    capture_date: datetime
    competitor: str
    sku: str | None = None
    product_title: str | None = None
    competitor_price_usd: float
    url: str | None = None


class AlertOut(BaseModel):
    created_at: datetime
    alert_type: str
    severity: str
    sku: str | None = None
    message: str
    context: dict[str, Any] | None = None


class RepricingRecommendationOut(BaseModel):
    created_at: datetime
    sku: str
    current_price_usd: float
    competitor_price_usd: float
    recommended_price_usd: float
    expected_margin_pct: float
    reason: str
    context: dict[str, Any] | None = None

