# Retail Inventory, Pricing & Profit Intelligence Platform

Production-style Python backend platform for multi-channel e-commerce operations: messy feed ingestion, SKU/product normalization, profitability analytics, inventory health intelligence, automated alerting, repricing recommendations, and executive-ready Excel exports—exposed through a FastAPI API and an optional Streamlit ops dashboard.

## Why this exists (business scenario)
This project simulates an internal platform used by a multi-channel e-commerce company selling across:
- Shopify orders exports
- Amazon orders exports
- supplier cost feeds
- warehouse inventory snapshots
- competitor pricing crawls/feeds

The business needs a single source of truth that:
- ingests inconsistent, messy operational feeds
- normalizes SKUs, dates, product names, prices, and currencies
- calculates revenue, COGS, profit, and margins by channel and SKU
- identifies stock risk and reorder urgency using sales velocity
- generates repricing recommendations that respect margin targets and guardrails
- outputs stakeholder-ready Excel reporting
- exposes clean API endpoints for operations tooling and dashboards

## Architecture (high level)

**Raw feeds (CSV/Excel)** → **Ingestion & normalization** → **SQLite warehouse** → **Analytics + rules engine** → **API + Excel export + dashboard**

- **Ingestion** (`app/ingestion/`)
  - reads multi-source feeds (`data/raw/`)
  - robust parsing for dates, quantities, currencies, and malformed money fields
  - SKU canonicalization + product title normalization
  - deduplication via stable row hashes (idempotent re-runs)
  - fuzzy matching for competitor items missing SKUs
- **Storage** (`app/models/`, `app/storage/`)
  - SQLite warehouse with real operational tables (`products`, `orders`, `inventory`, `supplier_costs`, `competitor_prices`, `alerts`, `repricing_recommendations`, `analytics_snapshots`)
  - clean query helpers for API + reporting
- **Analytics + rules** (`app/analytics/`)
  - KPI rollups: revenue, units, COGS, gross profit, margin %, AOV
  - top products and channel performance
  - inventory health from velocity → days of cover → stockout risk categories
  - rule-based alerts (low stock, critical stockout risk, reorder recommended, low margin)
  - repricing recommendations using competitor undercut signals with margin target + max-decrease guardrail
- **API** (`app/api/`)
  - FastAPI routing by domain (products/orders/inventory/analytics/alerts/repricing/exports)
  - clean Pydantic response models for Swagger professionalism
- **Exports** (`app/exports/`)
  - professional multi-sheet Excel workbook with business formatting
- **Dashboard** (`dashboard/`)
  - Streamlit ops dashboard for portfolio screenshots (KPI cards + tables)

## Key metrics & intelligence computed
- **Revenue / Units / COGS / Gross profit**
- **Margin %**
- **Average order value**
- **Top products / low margin products**
- **Channel-level performance**
- **Inventory health**
  - sales velocity (avg daily units)
  - days of inventory remaining
  - turnover proxy (window)
  - stockout risk classification (healthy/warning/critical)
- **Operational alerts**
  - low stock threshold
  - critical stockout risk (days of cover)
  - reorder recommended (days of cover vs target)
  - low margin vs target
- **Repricing recommendations**
  - competitor price undercut detection
  - recommendation respects:
    - margin target
    - max % decrease guardrail

## API endpoints (FastAPI)
Once running, open Swagger at `http://127.0.0.1:8000/docs`.

Required endpoints implemented:
- `GET /products`
- `GET /orders`
- `GET /inventory`
- `GET /supplier-costs`
- `GET /competitor-prices`
- `GET /alerts`
- `POST /alerts/refresh`
- `GET /analytics/overview`
- `GET /analytics/products`
- `GET /analytics/channels`
- `GET /inventory/health`
- `GET /repricing/recommendations`
- `POST /repricing/recommendations/refresh`
- `GET /exports/report`

## Excel reporting output
The export generates a stakeholder-ready workbook with:
- bold header styling
- frozen panes
- auto-sized columns
- currency + percentage formats
- conditional formatting for inventory stockout risk

Sheets included:
- Executive Summary
- Revenue & Profit Overview
- Inventory Health
- Reorder Alerts
- Low Margin Products
- Top Products
- Channel Performance
- Repricing Recommendations
- Orders Detail

## Local setup (Windows / PowerShell)

### Run the full pipeline (generate feeds → ingest → alerts → repricing → Excel export)

```powershell
.\run_pipeline.ps1
```

### Run the API

```powershell
.\run_api.ps1
```

### Run the dashboard

```powershell
.\run_dashboard.ps1
```

## Data & realism
Sample feeds are generated into `data/raw/` and intentionally include:
- missing values
- inconsistent SKU naming/casing/aliases
- inconsistent date formats
- duplicated lines
- malformed money fields
- mixed currencies
- competitor entries without SKUs (matched via fuzzy title logic)

### Dataset scale (small vs large)
The generator supports scale presets and overrides so you can demo a “real” high-volume business:

- **Large (default)**: ~1,200 SKUs and ~8,000 order lines (thousands of orders) with revenue typically in the **\$100Ks–\$1Ms** range for a 30-day window.
- **Small**: ~120 SKUs and ~800 order lines for quick iteration.

Run with a preset:

```powershell
python -m app.cli run-all --profile large --reset-db
python -m app.cli run-all --profile small --reset-db
```

Override specifics:

```powershell
python -m app.cli run-all --profile large --products 2000 --shopify-lines 8000 --amazon-lines 7000 --competitor-rows 12000 --reset-db
```

Generate raw feeds directly:

```powershell
python -m app.cli generate-sample-data
```

## Tests

```powershell
python -m pytest -q
```

## Screenshots (portfolio guidance)
Capture these for GitHub/LinkedIn/Upwork:
- **Swagger**: `GET /analytics/overview` response + endpoint list (shows professional API design)
- **Dashboard**: KPI cards + inventory health table (risk categories visible)
- **Excel workbook**: multi-tab sheet list + conditional formatting in “Inventory Health”
- **Repricing recommendations**: API response list showing margin-respecting recommendations

Suggested placements:
- `docs/screenshots/swagger.png`
- `docs/screenshots/dashboard.png`
- `docs/screenshots/excel_tabs.png`
- `docs/screenshots/inventory_conditional_format.png`

