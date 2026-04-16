from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.schemas.models import CompetitorPriceOut
from app.storage.db import get_db
from app.storage.repositories import list_competitor_prices

router = APIRouter()


@router.get("", response_model=list[CompetitorPriceOut])
def get_competitor_prices(
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    rows = list_competitor_prices(db, limit=limit, offset=offset)
    return [
        CompetitorPriceOut(
            capture_date=r.capture_date,
            competitor=r.competitor,
            sku=r.sku_canonical,
            product_title=r.product_title,
            competitor_price_usd=float(r.competitor_price_usd),
            url=r.url,
        )
        for r in rows
    ]

