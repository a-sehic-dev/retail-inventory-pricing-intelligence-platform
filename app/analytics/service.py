from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.tables import (
    Alert,
    AnalyticsSnapshot,
    CompetitorPrice,
    InventorySnapshot,
    OrderLine,
    Product,
    RepricingRecommendation,
    SupplierCost,
)
from app.storage.repositories import latest_inventory_by_sku
from app.utils.hashing import stable_row_hash


@dataclass(frozen=True)
class DateWindow:
    start: datetime
    end: datetime


def default_window(days: int = 30) -> DateWindow:
    end = datetime.utcnow()
    start = end - timedelta(days=days)
    return DateWindow(start=start, end=end)


def _latest_costs(db: Session) -> dict[str, float]:
    latest: dict[str, float] = {}
    for sc in db.execute(select(SupplierCost).order_by(SupplierCost.last_updated.desc().nullslast(), SupplierCost.id.desc())).scalars().all():
        if sc.sku_canonical not in latest:
            latest[sc.sku_canonical] = float(sc.unit_cost_usd)
    return latest


def analytics_overview(db: Session, window: DateWindow | None = None) -> dict[str, Any]:
    window = window or default_window()

    base = select(OrderLine).where(OrderLine.order_date >= window.start, OrderLine.order_date < window.end).subquery()
    total_revenue = float(db.execute(select(func.coalesce(func.sum(base.c.revenue_usd), 0))).scalar_one())
    total_units = int(db.execute(select(func.coalesce(func.sum(base.c.units), 0))).scalar_one())
    total_cogs = float(db.execute(select(func.coalesce(func.sum(base.c.cogs_usd), 0))).scalar_one())
    total_profit = float(db.execute(select(func.coalesce(func.sum(base.c.gross_profit_usd), 0))).scalar_one())
    margin_pct = (total_profit / total_revenue) if total_revenue > 0 else 0.0

    order_count = int(db.execute(select(func.count(func.distinct(base.c.order_id)))).scalar_one())
    aov = (total_revenue / order_count) if order_count > 0 else 0.0

    channel_rows = db.execute(
        select(
            base.c.channel,
            func.sum(base.c.revenue_usd).label("revenue_usd"),
            func.sum(base.c.gross_profit_usd).label("profit_usd"),
            func.sum(base.c.units).label("units"),
            func.count(func.distinct(base.c.order_id)).label("orders"),
        ).group_by(base.c.channel)
    ).all()
    channels = [
        {
            "channel": r.channel,
            "revenue_usd": float(r.revenue_usd or 0),
            "gross_profit_usd": float(r.profit_usd or 0),
            "units_sold": int(r.units or 0),
            "orders": int(r.orders or 0),
            "margin_pct": (float(r.profit_usd or 0) / float(r.revenue_usd or 0)) if float(r.revenue_usd or 0) > 0 else 0.0,
        }
        for r in channel_rows
    ]

    top_products_rows = db.execute(
        select(
            base.c.sku_canonical,
            func.sum(base.c.revenue_usd).label("revenue_usd"),
            func.sum(base.c.gross_profit_usd).label("profit_usd"),
            func.sum(base.c.units).label("units"),
        )
        .group_by(base.c.sku_canonical)
        .order_by(func.sum(base.c.revenue_usd).desc())
        .limit(10)
    ).all()
    sku_to_title = {p.sku_canonical: p.product_title for p in db.execute(select(Product)).scalars().all()}
    top_products = [
        {
            "sku": r.sku_canonical,
            "product_title": sku_to_title.get(r.sku_canonical),
            "revenue_usd": float(r.revenue_usd or 0),
            "gross_profit_usd": float(r.profit_usd or 0),
            "units_sold": int(r.units or 0),
            "margin_pct": (float(r.profit_usd or 0) / float(r.revenue_usd or 0)) if float(r.revenue_usd or 0) > 0 else 0.0,
        }
        for r in top_products_rows
    ]

    return {
        "window": {"start": window.start.isoformat(), "end": window.end.isoformat()},
        "kpis": {
            "total_revenue_usd": total_revenue,
            "total_units_sold": total_units,
            "cogs_usd": total_cogs,
            "gross_profit_usd": total_profit,
            "margin_pct": margin_pct,
            "order_count": order_count,
            "average_order_value_usd": aov,
        },
        "channels": sorted(channels, key=lambda x: x["revenue_usd"], reverse=True),
        "top_products": top_products,
    }


def product_analytics(db: Session, window: DateWindow | None = None, limit: int = 200) -> list[dict[str, Any]]:
    window = window or default_window()
    base = select(OrderLine).where(OrderLine.order_date >= window.start, OrderLine.order_date < window.end).subquery()
    rows = db.execute(
        select(
            base.c.sku_canonical,
            func.sum(base.c.units).label("units"),
            func.sum(base.c.revenue_usd).label("revenue"),
            func.sum(base.c.gross_profit_usd).label("profit"),
            func.avg(base.c.margin_pct).label("avg_margin"),
            func.count().label("lines"),
        )
        .group_by(base.c.sku_canonical)
        .order_by(func.sum(base.c.revenue_usd).desc())
        .limit(max(1, min(2000, limit)))
    ).all()
    products = {p.sku_canonical: p for p in db.execute(select(Product)).scalars().all()}
    out: list[dict[str, Any]] = []
    for r in rows:
        p = products.get(r.sku_canonical)
        out.append(
            {
                "sku": r.sku_canonical,
                "product_title": p.product_title if p else None,
                "category": p.category if p else None,
                "units_sold": int(r.units or 0),
                "revenue_usd": float(r.revenue or 0),
                "gross_profit_usd": float(r.profit or 0),
                "avg_margin_pct": float(r.avg_margin or 0),
                "order_lines": int(r.lines or 0),
            }
        )
    return out


def channel_analytics(db: Session, window: DateWindow | None = None) -> list[dict[str, Any]]:
    window = window or default_window()
    base = select(OrderLine).where(OrderLine.order_date >= window.start, OrderLine.order_date < window.end).subquery()
    rows = db.execute(
        select(
            base.c.channel,
            func.sum(base.c.revenue_usd).label("revenue"),
            func.sum(base.c.gross_profit_usd).label("profit"),
            func.sum(base.c.units).label("units"),
            func.count(func.distinct(base.c.order_id)).label("orders"),
        ).group_by(base.c.channel)
    ).all()
    out = []
    for r in rows:
        revenue = float(r.revenue or 0)
        profit = float(r.profit or 0)
        out.append(
            {
                "channel": r.channel,
                "revenue_usd": revenue,
                "gross_profit_usd": profit,
                "units_sold": int(r.units or 0),
                "orders": int(r.orders or 0),
                "margin_pct": (profit / revenue) if revenue > 0 else 0.0,
            }
        )
    return sorted(out, key=lambda x: x["revenue_usd"], reverse=True)


def inventory_health(db: Session, window: DateWindow | None = None) -> list[dict[str, Any]]:
    window = window or default_window()
    inv = latest_inventory_by_sku(db)
    sku_to_inv = {r.sku_canonical: r for r in inv}
    products = {p.sku_canonical: p for p in db.execute(select(Product)).scalars().all()}

    sales_rows = db.execute(
        select(
            OrderLine.sku_canonical,
            func.sum(OrderLine.units).label("units"),
            func.sum(OrderLine.revenue_usd).label("revenue"),
        )
        .where(OrderLine.order_date >= window.start, OrderLine.order_date < window.end)
        .group_by(OrderLine.sku_canonical)
    ).all()
    sku_to_units = {r.sku_canonical: int(r.units or 0) for r in sales_rows}
    sku_to_revenue = {r.sku_canonical: float(r.revenue or 0) for r in sales_rows}

    days = max(1, (window.end - window.start).days)
    out: list[dict[str, Any]] = []
    for sku, inv_row in sku_to_inv.items():
        p = products.get(sku)
        on_hand = int(inv_row.on_hand or 0)
        reserved = int(inv_row.reserved or 0)
        inbound = int(inv_row.inbound or 0)
        available = max(0, on_hand - reserved) + max(0, inbound)

        units_sold = sku_to_units.get(sku, 0)
        avg_daily_units = units_sold / float(days)
        days_remaining = (available / avg_daily_units) if avg_daily_units > 0 else None
        turnover = (units_sold / float(max(1, on_hand + max(0, inbound)))) if units_sold > 0 else 0.0

        if days_remaining is None:
            risk = "unknown"
        elif days_remaining <= settings.critical_stockout_days:
            risk = "critical"
        elif days_remaining <= settings.reorder_days_target:
            risk = "warning"
        else:
            risk = "healthy"

        out.append(
            {
                "sku": sku,
                "product_title": p.product_title if p else None,
                "category": p.category if p else None,
                "snapshot_date": inv_row.snapshot_date.isoformat(),
                "warehouse": inv_row.warehouse,
                "on_hand": on_hand,
                "reserved": reserved,
                "inbound": inbound,
                "available_units": available,
                "units_sold_window": units_sold,
                "avg_daily_units_sold": avg_daily_units,
                "days_of_inventory_remaining": days_remaining,
                "inventory_turnover_window": turnover,
                "stockout_risk": risk,
                "window": {"start": window.start.isoformat(), "end": window.end.isoformat()},
                "revenue_window_usd": sku_to_revenue.get(sku, 0.0),
            }
        )
    return sorted(out, key=lambda x: (x["days_of_inventory_remaining"] is None, x["days_of_inventory_remaining"] or 10**9))


def _upsert_alert(db: Session, *, alert_type: str, severity: str, sku: str | None, message: str, context: dict[str, Any]) -> bool:
    key = stable_row_hash({"t": alert_type, "s": severity, "sku": sku, "m": message})
    a = Alert(alert_type=alert_type, severity=severity, sku_canonical=sku, message=message, context=context, dedupe_key=key)
    try:
        db.add(a)
        db.flush()
        return True
    except Exception:
        db.rollback()
        return False


def generate_alerts(db: Session, window: DateWindow | None = None) -> dict[str, int]:
    window = window or default_window()
    inv = inventory_health(db, window)
    product_rows = product_analytics(db, window, limit=2000)
    sku_to_margin = {r["sku"]: float(r["avg_margin_pct"] or 0) for r in product_rows}

    created = 0
    for r in inv:
        sku = r["sku"]
        available = int(r["available_units"])
        days_left = r["days_of_inventory_remaining"]
        units_sold = int(r["units_sold_window"])

        if available <= settings.low_stock_threshold_units:
            if _upsert_alert(
                db,
                alert_type="low_stock",
                severity="warning",
                sku=sku,
                message=f"Low stock: {available} units available.",
                context={"available_units": available, "snapshot_date": r["snapshot_date"], "warehouse": r["warehouse"]},
            ):
                created += 1

        if days_left is not None and days_left <= settings.critical_stockout_days and units_sold > 0:
            if _upsert_alert(
                db,
                alert_type="stockout_risk",
                severity="critical",
                sku=sku,
                message=f"Critical stockout risk: ~{days_left:.1f} days of cover remaining.",
                context={
                    "days_of_inventory_remaining": days_left,
                    "avg_daily_units_sold": r["avg_daily_units_sold"],
                    "available_units": available,
                },
            ):
                created += 1

        if days_left is not None and days_left <= settings.reorder_days_target and units_sold > 0:
            if _upsert_alert(
                db,
                alert_type="reorder_recommended",
                severity="warning",
                sku=sku,
                message=f"Reorder recommended: inventory cover {days_left:.1f} days (target {settings.reorder_days_target}).",
                context={"days_of_inventory_remaining": days_left, "reorder_days_target": settings.reorder_days_target},
            ):
                created += 1

        margin = sku_to_margin.get(sku)
        if margin is not None and margin < settings.margin_target_pct and units_sold > 0:
            if _upsert_alert(
                db,
                alert_type="low_margin",
                severity="warning",
                sku=sku,
                message=f"Low margin: avg {margin:.1%} vs target {settings.margin_target_pct:.0%}.",
                context={"avg_margin_pct": margin, "target_margin_pct": settings.margin_target_pct},
            ):
                created += 1

    db.commit()
    return {"alerts_created": created}


def _latest_competitor_prices(db: Session) -> dict[str, float]:
    latest: dict[str, float] = {}
    rows = db.execute(select(CompetitorPrice).where(CompetitorPrice.sku_canonical.is_not(None)).order_by(CompetitorPrice.capture_date.desc())).scalars().all()
    for r in rows:
        sku = r.sku_canonical
        if sku and sku not in latest:
            latest[sku] = float(r.competitor_price_usd)
    return latest


def _current_prices(db: Session, lookback_days: int = 14) -> dict[str, float]:
    end = datetime.utcnow()
    start = end - timedelta(days=lookback_days)
    rows = db.execute(
        select(OrderLine.sku_canonical, func.avg(OrderLine.unit_price_usd).label("avg_price"))
        .where(OrderLine.order_date >= start, OrderLine.order_date < end)
        .group_by(OrderLine.sku_canonical)
    ).all()
    return {r.sku_canonical: float(r.avg_price or 0) for r in rows if float(r.avg_price or 0) > 0}


def generate_repricing_recommendations(db: Session) -> dict[str, int]:
    costs = _latest_costs(db)
    competitor = _latest_competitor_prices(db)
    current = _current_prices(db)

    created = 0
    for sku, comp_price in competitor.items():
        if sku not in current:
            continue
        cur_price = float(current[sku])
        if comp_price <= 0 or cur_price <= 0:
            continue
        if comp_price >= cur_price:
            continue

        unit_cost = float(costs.get(sku, 0.0))
        # Minimum price to hit margin target (if cost known).
        min_price = (unit_cost / max(1e-9, (1.0 - settings.margin_target_pct))) if unit_cost > 0 else 0.0

        # Aim to be slightly under competitor, but respect margin.
        candidate = max(comp_price * 0.99, min_price)

        # Guardrail: don't cut too aggressively in one move.
        floor_by_guardrail = cur_price * (1.0 - settings.max_price_decrease_pct)
        candidate = max(candidate, floor_by_guardrail)

        if candidate >= cur_price:
            continue

        expected_margin = ((candidate - unit_cost) / candidate) if candidate > 0 else 0.0
        if unit_cost > 0 and expected_margin < settings.margin_target_pct:
            continue

        dedupe_key = stable_row_hash({"sku": sku, "cur": round(cur_price, 4), "comp": round(comp_price, 4), "rec": round(candidate, 4)})
        rr = RepricingRecommendation(
            sku_canonical=sku,
            channel=None,
            current_price_usd=cur_price,
            competitor_price_usd=comp_price,
            recommended_price_usd=candidate,
            expected_margin_pct=expected_margin,
            reason="Competitor undercut detected; recommendation respects margin target and max-decrease guardrail.",
            context={
                "unit_cost_usd": unit_cost,
                "margin_target_pct": settings.margin_target_pct,
                "max_price_decrease_pct": settings.max_price_decrease_pct,
            },
            dedupe_key=dedupe_key,
        )
        try:
            db.add(rr)
            db.flush()
            created += 1
        except Exception:
            db.rollback()

    db.commit()
    return {"repricing_recommendations_created": created}


def snapshot_analytics(db: Session, window: DateWindow | None = None) -> dict[str, Any]:
    window = window or default_window()
    snap = {
        "overview": analytics_overview(db, window),
        "inventory_health": inventory_health(db, window)[:250],
    }
    db.add(AnalyticsSnapshot(period_start=window.start, period_end=window.end, snapshot=snap))
    db.commit()
    return snap

