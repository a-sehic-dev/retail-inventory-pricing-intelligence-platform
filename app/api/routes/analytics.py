from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.analytics.service import analytics_overview, channel_analytics, default_window, product_analytics
from app.schemas.analytics import AnalyticsOverviewOut
from app.storage.db import get_db

router = APIRouter()


@router.get("/overview", response_model=AnalyticsOverviewOut)
def get_overview(
    window_days: int = Query(30, ge=7, le=180),
    db: Session = Depends(get_db),
):
    return analytics_overview(db, default_window(window_days))


@router.get("/products", response_model=list[dict])
def get_products_analytics(
    window_days: int = Query(30, ge=7, le=180),
    limit: int = Query(200, ge=1, le=2000),
    db: Session = Depends(get_db),
):
    return product_analytics(db, default_window(window_days), limit=limit)


@router.get("/channels", response_model=list[dict])
def get_channels_analytics(
    window_days: int = Query(30, ge=7, le=180),
    db: Session = Depends(get_db),
):
    return channel_analytics(db, default_window(window_days))

