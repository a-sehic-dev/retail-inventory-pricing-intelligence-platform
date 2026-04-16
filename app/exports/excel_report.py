from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.analytics.service import analytics_overview, channel_analytics, default_window, inventory_health, product_analytics
from app.config import settings
from app.models.tables import Alert, OrderLine, RepricingRecommendation


@dataclass(frozen=True)
class ReportBuildResult:
    path: Path
    created_at: datetime


HEADER_FONT = Font(bold=True)
HEADER_FILL = PatternFill("solid", fgColor="1F2937")  # slate-800
HEADER_TEXT = Font(bold=True, color="FFFFFF")
MONEY_FMT = '"$"#,##0.00'
PCT_FMT = "0.0%"


def _apply_table_style(ws):
    ws.freeze_panes = "A2"
    for cell in ws[1]:
        cell.font = HEADER_TEXT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _autosize_columns(ws, max_width: int = 60):
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            v = "" if cell.value is None else str(cell.value)
            max_len = max(max_len, len(v))
        ws.column_dimensions[col_letter].width = min(max_width, max(10, max_len + 2))


def _format_columns(ws, currency_cols: set[str] | None = None, pct_cols: set[str] | None = None):
    currency_cols = currency_cols or set()
    pct_cols = pct_cols or set()
    header = [c.value for c in ws[1]]
    for idx, name in enumerate(header, start=1):
        col_letter = get_column_letter(idx)
        if name in currency_cols:
            for cell in ws[col_letter][1:]:
                cell.number_format = MONEY_FMT
        if name in pct_cols:
            for cell in ws[col_letter][1:]:
                cell.number_format = PCT_FMT


def _conditional_inventory(ws):
    # Highlight stockout risk cells.
    header = [c.value for c in ws[1]]
    if "stockout_risk" not in header:
        return
    col = get_column_letter(header.index("stockout_risk") + 1)
    rng = f"{col}2:{col}{ws.max_row}"
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"critical"'], fill=PatternFill("solid", fgColor="FEE2E2")))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"warning"'], fill=PatternFill("solid", fgColor="FEF3C7")))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"healthy"'], fill=PatternFill("solid", fgColor="DCFCE7")))


def build_excel_report(db: Session, *, window_days: int = 30, out_dir: Path | None = None) -> ReportBuildResult:
    out_dir = out_dir or settings.exports_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    window = default_window(window_days)
    overview = analytics_overview(db, window)
    prod = product_analytics(db, window, limit=500)
    inv = inventory_health(db, window)
    channels = channel_analytics(db, window)

    alerts_rows = db.query(Alert).order_by(Alert.created_at.desc()).limit(500).all()
    repricing_rows = db.query(RepricingRecommendation).order_by(RepricingRecommendation.created_at.desc()).limit(500).all()
    orders_rows = db.query(OrderLine).order_by(OrderLine.order_date.desc()).limit(2000).all()

    created_at = datetime.utcnow()
    path = out_dir / f"retail_intelligence_report_{created_at.strftime('%Y%m%d_%H%M%S')}.xlsx"

    # Build DataFrames
    kpis_df = pd.DataFrame(
        [
            {"Metric": "Total Revenue (USD)", "Value": overview["kpis"]["total_revenue_usd"]},
            {"Metric": "Gross Profit (USD)", "Value": overview["kpis"]["gross_profit_usd"]},
            {"Metric": "Margin %", "Value": overview["kpis"]["margin_pct"]},
            {"Metric": "Units Sold", "Value": overview["kpis"]["total_units_sold"]},
            {"Metric": "Order Count", "Value": overview["kpis"]["order_count"]},
            {"Metric": "Avg Order Value (USD)", "Value": overview["kpis"]["average_order_value_usd"]},
            {"Metric": "Window Start", "Value": overview["window"]["start"]},
            {"Metric": "Window End", "Value": overview["window"]["end"]},
        ]
    )

    channels_df = pd.DataFrame(channels)
    top_df = pd.DataFrame(overview["top_products"])
    inv_df = pd.DataFrame(inv)
    alerts_df = pd.DataFrame(
        [
            {
                "created_at": a.created_at.isoformat(),
                "alert_type": a.alert_type,
                "severity": a.severity,
                "sku": a.sku_canonical,
                "message": a.message,
            }
            for a in alerts_rows
        ]
    )
    low_margin_rows = [r for r in prod if float(r.get("avg_margin_pct") or 0) < settings.margin_target_pct]
    low_margin_df = pd.DataFrame(low_margin_rows)
    if low_margin_df.empty:
        # Keep the sheet stable for stakeholders even when empty.
        low_margin_df = pd.DataFrame(columns=pd.DataFrame(prod).columns.tolist())
    else:
        low_margin_df = low_margin_df.sort_values(by="avg_margin_pct", ascending=True)
    repricing_df = pd.DataFrame(
        [
            {
                "created_at": r.created_at.isoformat(),
                "sku": r.sku_canonical,
                "current_price_usd": float(r.current_price_usd),
                "competitor_price_usd": float(r.competitor_price_usd),
                "recommended_price_usd": float(r.recommended_price_usd),
                "expected_margin_pct": float(r.expected_margin_pct),
                "reason": r.reason,
            }
            for r in repricing_rows
        ]
    )
    orders_df = pd.DataFrame(
        [
            {
                "order_date": o.order_date.isoformat(),
                "order_id": o.order_id,
                "channel": o.channel,
                "sku": o.sku_canonical,
                "units": o.units,
                "revenue_usd": float(o.revenue_usd),
                "cogs_usd": float(o.cogs_usd),
                "gross_profit_usd": float(o.gross_profit_usd),
                "margin_pct": float(o.margin_pct),
            }
            for o in orders_rows
        ]
    )

    profit_df = pd.DataFrame(
        [
            {
                "revenue_usd": overview["kpis"]["total_revenue_usd"],
                "cogs_usd": overview["kpis"]["cogs_usd"],
                "gross_profit_usd": overview["kpis"]["gross_profit_usd"],
                "margin_pct": overview["kpis"]["margin_pct"],
            }
        ]
    )

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        kpis_df.to_excel(writer, index=False, sheet_name="Executive Summary")
        profit_df.to_excel(writer, index=False, sheet_name="Revenue & Profit Overview")
        inv_df.to_excel(writer, index=False, sheet_name="Inventory Health")
        alerts_df.to_excel(writer, index=False, sheet_name="Reorder Alerts")
        low_margin_df.to_excel(writer, index=False, sheet_name="Low Margin Products")
        top_df.to_excel(writer, index=False, sheet_name="Top Products")
        channels_df.to_excel(writer, index=False, sheet_name="Channel Performance")
        repricing_df.to_excel(writer, index=False, sheet_name="Repricing Recommendations")
        orders_df.to_excel(writer, index=False, sheet_name="Orders Detail")

        wb = writer.book
        for name in wb.sheetnames:
            ws = wb[name]
            _apply_table_style(ws)
            _autosize_columns(ws)

        _format_columns(
            wb["Executive Summary"],
            currency_cols={"Value"},
            pct_cols=set(),
        )
        _format_columns(
            wb["Revenue & Profit Overview"],
            currency_cols={"revenue_usd", "cogs_usd", "gross_profit_usd"},
            pct_cols={"margin_pct"},
        )
        _format_columns(
            wb["Top Products"],
            currency_cols={"revenue_usd", "gross_profit_usd"},
            pct_cols={"margin_pct"},
        )
        _format_columns(
            wb["Channel Performance"],
            currency_cols={"revenue_usd", "gross_profit_usd"},
            pct_cols={"margin_pct"},
        )
        _format_columns(
            wb["Low Margin Products"],
            currency_cols={"revenue_usd", "gross_profit_usd"},
            pct_cols={"avg_margin_pct"},
        )
        _format_columns(
            wb["Orders Detail"],
            currency_cols={"revenue_usd", "cogs_usd", "gross_profit_usd"},
            pct_cols={"margin_pct"},
        )
        _format_columns(
            wb["Repricing Recommendations"],
            currency_cols={"current_price_usd", "competitor_price_usd", "recommended_price_usd"},
            pct_cols={"expected_margin_pct"},
        )

        _conditional_inventory(wb["Inventory Health"])

    return ReportBuildResult(path=path, created_at=created_at)

