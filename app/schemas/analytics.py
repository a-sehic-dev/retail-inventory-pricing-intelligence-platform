from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class AnalyticsOverviewOut(BaseModel):
    window: dict[str, str]
    kpis: dict[str, Any]
    channels: list[dict[str, Any]]
    top_products: list[dict[str, Any]]


class InventoryHealthOut(BaseModel):
    sku: str
    product_title: str | None = None
    category: str | None = None
    snapshot_date: str
    warehouse: str
    on_hand: int
    reserved: int
    inbound: int
    available_units: int
    units_sold_window: int
    avg_daily_units_sold: float
    days_of_inventory_remaining: float | None = None
    inventory_turnover_window: float
    stockout_risk: str
    revenue_window_usd: float
    window: dict[str, str]

