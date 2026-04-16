from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.schemas.models import SupplierCostOut
from app.storage.db import get_db
from app.storage.repositories import list_supplier_costs

router = APIRouter()


@router.get("", response_model=list[SupplierCostOut])
def get_supplier_costs(
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    rows = list_supplier_costs(db, limit=limit, offset=offset)
    return [
        SupplierCostOut(
            supplier=r.supplier,
            sku=r.sku_canonical,
            unit_cost_usd=float(r.unit_cost_usd),
            lead_time_days=r.lead_time_days,
            moq_units=r.moq_units,
            last_updated=r.last_updated,
        )
        for r in rows
    ]

