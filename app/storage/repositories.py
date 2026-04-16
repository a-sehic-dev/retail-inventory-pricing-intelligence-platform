from __future__ import annotations

from datetime import datetime

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models.tables import (
    Alert,
    CompetitorPrice,
    InventorySnapshot,
    OrderLine,
    Product,
    RepricingRecommendation,
    SupplierCost,
)


def _paginate(stmt: Select, limit: int, offset: int) -> Select:
    limit = max(1, min(500, limit))
    offset = max(0, offset)
    return stmt.limit(limit).offset(offset)


def list_products(db: Session, *, limit: int = 200, offset: int = 0) -> list[Product]:
    stmt = _paginate(select(Product).order_by(Product.sku_canonical.asc()), limit, offset)
    return list(db.execute(stmt).scalars().all())


def list_orders(
    db: Session,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    channel: str | None = None,
    sku: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[OrderLine]:
    stmt = select(OrderLine).order_by(OrderLine.order_date.desc(), OrderLine.id.desc())
    if start:
        stmt = stmt.where(OrderLine.order_date >= start)
    if end:
        stmt = stmt.where(OrderLine.order_date < end)
    if channel:
        stmt = stmt.where(OrderLine.channel == channel)
    if sku:
        stmt = stmt.where(OrderLine.sku_canonical == sku)
    stmt = _paginate(stmt, limit, offset)
    return list(db.execute(stmt).scalars().all())


def latest_inventory_by_sku(db: Session) -> list[InventorySnapshot]:
    subq = (
        select(InventorySnapshot.sku_canonical, func.max(InventorySnapshot.snapshot_date).label("max_dt"))
        .group_by(InventorySnapshot.sku_canonical)
        .subquery()
    )
    stmt = (
        select(InventorySnapshot)
        .join(subq, (InventorySnapshot.sku_canonical == subq.c.sku_canonical) & (InventorySnapshot.snapshot_date == subq.c.max_dt))
        .order_by(InventorySnapshot.sku_canonical.asc())
    )
    return list(db.execute(stmt).scalars().all())


def list_supplier_costs(db: Session, *, limit: int = 200, offset: int = 0) -> list[SupplierCost]:
    stmt = _paginate(select(SupplierCost).order_by(SupplierCost.last_updated.desc().nullslast(), SupplierCost.id.desc()), limit, offset)
    return list(db.execute(stmt).scalars().all())


def list_competitor_prices(db: Session, *, limit: int = 200, offset: int = 0) -> list[CompetitorPrice]:
    stmt = _paginate(select(CompetitorPrice).order_by(CompetitorPrice.capture_date.desc(), CompetitorPrice.id.desc()), limit, offset)
    return list(db.execute(stmt).scalars().all())


def list_alerts(db: Session, *, limit: int = 200, offset: int = 0) -> list[Alert]:
    stmt = _paginate(select(Alert).order_by(Alert.created_at.desc(), Alert.id.desc()), limit, offset)
    return list(db.execute(stmt).scalars().all())


def list_repricing_recommendations(db: Session, *, limit: int = 200, offset: int = 0) -> list[RepricingRecommendation]:
    stmt = _paginate(
        select(RepricingRecommendation).order_by(RepricingRecommendation.expected_margin_pct.asc(), RepricingRecommendation.id.desc()),
        limit,
        offset,
    )
    return list(db.execute(stmt).scalars().all())

