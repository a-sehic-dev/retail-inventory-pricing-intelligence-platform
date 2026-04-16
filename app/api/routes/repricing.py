from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.analytics.service import generate_repricing_recommendations
from app.schemas.models import RepricingRecommendationOut
from app.storage.db import get_db
from app.storage.repositories import list_repricing_recommendations

router = APIRouter()


@router.get("/recommendations", response_model=list[RepricingRecommendationOut])
def get_repricing_recommendations(
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    rows = list_repricing_recommendations(db, limit=limit, offset=offset)
    return [
        RepricingRecommendationOut(
            created_at=r.created_at,
            sku=r.sku_canonical,
            current_price_usd=float(r.current_price_usd),
            competitor_price_usd=float(r.competitor_price_usd),
            recommended_price_usd=float(r.recommended_price_usd),
            expected_margin_pct=float(r.expected_margin_pct),
            reason=r.reason,
            context=r.context,
        )
        for r in rows
    ]


@router.post("/recommendations/refresh", response_model=dict)
def refresh_repricing_recommendations(db: Session = Depends(get_db)):
    return generate_repricing_recommendations(db)

