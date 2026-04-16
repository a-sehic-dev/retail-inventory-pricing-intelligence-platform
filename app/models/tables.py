from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.dialects.sqlite import JSON as SQLITE_JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.storage.db import Base


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku_canonical: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    product_title: Mapped[str | None] = mapped_column(String(256), nullable=True)
    product_title_norm: Mapped[str | None] = mapped_column(String(256), nullable=True, index=True)
    category: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

    orders: Mapped[list["OrderLine"]] = relationship(back_populates="product")
    inventory_rows: Mapped[list["InventorySnapshot"]] = relationship(back_populates="product")
    supplier_costs: Mapped[list["SupplierCost"]] = relationship(back_populates="product")


class OrderLine(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[str] = mapped_column(String(64), index=True)
    channel: Mapped[str] = mapped_column(String(32), index=True)
    order_date: Mapped[datetime] = mapped_column(DateTime, index=True)

    sku_canonical: Mapped[str] = mapped_column(String(64), ForeignKey("products.sku_canonical"), index=True)
    product: Mapped[Product] = relationship(back_populates="orders")

    units: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(8))
    unit_price_usd: Mapped[float] = mapped_column(Numeric(12, 4))
    discount_usd: Mapped[float] = mapped_column(Numeric(12, 4), default=0.0)
    shipping_usd: Mapped[float] = mapped_column(Numeric(12, 4), default=0.0)
    tax_usd: Mapped[float] = mapped_column(Numeric(12, 4), default=0.0)
    platform_fee_usd: Mapped[float] = mapped_column(Numeric(12, 4), default=0.0)

    revenue_usd: Mapped[float] = mapped_column(Numeric(12, 4), index=True)
    cogs_usd: Mapped[float] = mapped_column(Numeric(12, 4), index=True)
    gross_profit_usd: Mapped[float] = mapped_column(Numeric(12, 4), index=True)
    margin_pct: Mapped[float] = mapped_column(Float, index=True)

    customer_region: Mapped[str | None] = mapped_column(String(16), nullable=True)
    source_row_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)


Index("ix_orders_channel_date", OrderLine.channel, OrderLine.order_date)


class InventorySnapshot(Base):
    __tablename__ = "inventory"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot_date: Mapped[datetime] = mapped_column(DateTime, index=True)
    warehouse: Mapped[str] = mapped_column(String(32), index=True)

    sku_canonical: Mapped[str] = mapped_column(String(64), ForeignKey("products.sku_canonical"), index=True)
    product: Mapped[Product] = relationship(back_populates="inventory_rows")

    on_hand: Mapped[int] = mapped_column(Integer)
    reserved: Mapped[int] = mapped_column(Integer, default=0)
    inbound: Mapped[int] = mapped_column(Integer, default=0)
    reorder_point: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_row_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)


Index("ix_inventory_sku_snapshot", InventorySnapshot.sku_canonical, InventorySnapshot.snapshot_date)


class SupplierCost(Base):
    __tablename__ = "supplier_costs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    supplier: Mapped[str] = mapped_column(String(128), index=True)

    sku_canonical: Mapped[str] = mapped_column(String(64), ForeignKey("products.sku_canonical"), index=True)
    product: Mapped[Product] = relationship(back_populates="supplier_costs")

    currency: Mapped[str] = mapped_column(String(8))
    unit_cost_usd: Mapped[float] = mapped_column(Numeric(12, 4), index=True)
    lead_time_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    moq_units: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_updated: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    source_row_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)


class CompetitorPrice(Base):
    __tablename__ = "competitor_prices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    capture_date: Mapped[datetime] = mapped_column(DateTime, index=True)
    competitor: Mapped[str] = mapped_column(String(64), index=True)
    sku_canonical: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    product_title: Mapped[str | None] = mapped_column(String(256), nullable=True, index=True)
    currency: Mapped[str] = mapped_column(String(8))
    competitor_price_usd: Mapped[float] = mapped_column(Numeric(12, 4), index=True)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_row_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    alert_type: Mapped[str] = mapped_column(String(64), index=True)
    severity: Mapped[str] = mapped_column(String(16), index=True)  # info|warning|critical
    sku_canonical: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    message: Mapped[str] = mapped_column(Text)
    context: Mapped[dict[str, Any] | None] = mapped_column(SQLITE_JSON, nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(96), unique=True, nullable=True)


class RepricingRecommendation(Base):
    __tablename__ = "repricing_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    sku_canonical: Mapped[str] = mapped_column(String(64), ForeignKey("products.sku_canonical"), index=True)
    channel: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)

    current_price_usd: Mapped[float] = mapped_column(Numeric(12, 4))
    competitor_price_usd: Mapped[float] = mapped_column(Numeric(12, 4))
    recommended_price_usd: Mapped[float] = mapped_column(Numeric(12, 4), index=True)
    expected_margin_pct: Mapped[float] = mapped_column(Float, index=True)
    reason: Mapped[str] = mapped_column(Text)
    context: Mapped[dict[str, Any] | None] = mapped_column(SQLITE_JSON, nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(96), unique=True, nullable=True)


class AnalyticsSnapshot(Base):
    __tablename__ = "analytics_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    period_start: Mapped[datetime] = mapped_column(DateTime, index=True)
    period_end: Mapped[datetime] = mapped_column(DateTime, index=True)
    snapshot: Mapped[dict[str, Any]] = mapped_column(SQLITE_JSON)

