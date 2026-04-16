from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.analytics.service import generate_alerts, generate_repricing_recommendations
from app.exports.excel_report import build_excel_report
from app.storage.db import get_db

router = APIRouter()


@router.get("/report", response_class=FileResponse)
def export_report(
    window_days: int = Query(30, ge=7, le=180),
    refresh_intelligence: bool = Query(True, description="Regenerate alerts/repricing before exporting"),
    db: Session = Depends(get_db),
):
    if refresh_intelligence:
        generate_alerts(db)
        generate_repricing_recommendations(db)
    result = build_excel_report(db, window_days=window_days)
    return FileResponse(
        path=str(result.path),
        filename=result.path.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

