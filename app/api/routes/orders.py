from __future__ import annotations

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.schemas.models import OrderOut
from app.storage.db import get_db
from app.storage.repositories import list_orders
from app.utils.parsing import parse_datetime

router = APIRouter()


@router.get("", response_model=list[OrderOut])
def get_orders(
    start: str | None = Query(None, description="Start datetime (inclusive)"),
    end: str | None = Query(None, description="End datetime (exclusive)"),
    channel: str | None = Query(None),
    sku: str | None = Query(None, description="Canonical SKU (e.g., SKU-1201)"),
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    start_dt: datetime | None = parse_datetime(start) if start else None
    end_dt: datetime | None = parse_datetime(end) if end else None
    rows = list_orders(db, start=start_dt, end=end_dt, channel=channel, sku=sku, limit=limit, offset=offset)
    return [
        OrderOut(
            order_id=r.order_id,
            channel=r.channel,
            order_date=r.order_date,
            sku=r.sku_canonical,
            units=r.units,
            revenue_usd=float(r.revenue_usd),
            cogs_usd=float(r.cogs_usd),
            gross_profit_usd=float(r.gross_profit_usd),
            margin_pct=float(r.margin_pct),
        )
        for r in rows
    ]

