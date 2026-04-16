from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.analytics.service import generate_alerts
from app.schemas.models import AlertOut
from app.storage.db import get_db
from app.storage.repositories import list_alerts

router = APIRouter()


@router.get("", response_model=list[AlertOut])
def get_alerts(
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    rows = list_alerts(db, limit=limit, offset=offset)
    return [
        AlertOut(
            created_at=r.created_at,
            alert_type=r.alert_type,
            severity=r.severity,
            sku=r.sku_canonical,
            message=r.message,
            context=r.context,
        )
        for r in rows
    ]


@router.post("/refresh", response_model=dict)
def refresh_alerts(db: Session = Depends(get_db)):
    return generate_alerts(db)

