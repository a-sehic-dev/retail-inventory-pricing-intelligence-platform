from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.analytics.service import inventory_health as inv_health_calc
from app.schemas.analytics import InventoryHealthOut
from app.schemas.models import InventoryOut
from app.storage.db import get_db
from app.storage.repositories import latest_inventory_by_sku

router = APIRouter()


@router.get("", response_model=list[InventoryOut])
def get_inventory(db: Session = Depends(get_db)):
    rows = latest_inventory_by_sku(db)
    return [
        InventoryOut(
            snapshot_date=r.snapshot_date,
            warehouse=r.warehouse,
            sku=r.sku_canonical,
            on_hand=r.on_hand,
            reserved=r.reserved,
            inbound=r.inbound,
            reorder_point=r.reorder_point,
        )
        for r in rows
    ]


@router.get("/health", response_model=list[InventoryHealthOut])
def get_inventory_health(
    window_days: int = Query(30, ge=7, le=180, description="Sales velocity lookback window"),
    db: Session = Depends(get_db),
):
    from app.analytics.service import DateWindow, default_window

    window = default_window(window_days)
    rows = inv_health_calc(db, window)
    return rows

