from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.schemas.models import ProductOut
from app.storage.db import get_db
from app.storage.repositories import list_products

router = APIRouter()


@router.get("", response_model=list[ProductOut])
def get_products(
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    rows = list_products(db, limit=limit, offset=offset)
    return [
        ProductOut(
            sku=r.sku_canonical,
            product_title=r.product_title,
            category=r.category,
            active=r.active,
            created_at=r.created_at,
        )
        for r in rows
    ]

