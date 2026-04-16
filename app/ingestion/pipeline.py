from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models.tables import CompetitorPrice, InventorySnapshot, OrderLine, Product, SupplierCost
from app.processing.matching import match_title_to_sku
from app.processing.normalization import normalize_sku, normalize_title, normalize_title_key
from app.utils.hashing import stable_row_hash
from app.utils.parsing import parse_datetime, parse_int, parse_money_to_usd


@dataclass(frozen=True)
class IngestionCounts:
    products_upserted: int
    orders_inserted: int
    inventory_inserted: int
    supplier_costs_inserted: int
    competitor_prices_inserted: int


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])


def _read_excel(path: Path, sheet_name: str | int | None = None) -> pd.DataFrame:
    return pd.read_excel(path, sheet_name=sheet_name or 0, dtype=str)


def _safe_str(value: object) -> str | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except Exception:
        pass
    s = str(value).strip()
    if not s or s.lower() == "nan":
        return None
    return s


def _ensure_products(db: Session, rows: list[dict]) -> int:
    """
    Upsert products by SKU canonical.
    """
    upserted = 0
    for r in rows:
        sku = r.get("sku_canonical")
        if not sku:
            continue
        existing = db.execute(select(Product).where(Product.sku_canonical == sku)).scalar_one_or_none()
        if existing:
            changed = False
            for field in ("product_title", "product_title_norm", "category"):
                v = r.get(field)
                if v and getattr(existing, field) != v:
                    setattr(existing, field, v)
                    changed = True
            if changed:
                upserted += 1
        else:
            db.add(Product(**r))
            upserted += 1
    return upserted


def ingest_raw_feeds(db: Session, raw_dir: Path | None = None) -> IngestionCounts:
    raw_dir = raw_dir or settings.raw_data_dir

    shopify = _read_csv(raw_dir / "shopify_orders.csv")
    amazon = _read_csv(raw_dir / "amazon_orders.csv")
    inv = _read_csv(raw_dir / "inventory_snapshot.csv")

    supplier_xlsx = raw_dir / "supplier_costs.xlsx"
    supplier_csv = raw_dir / "supplier_costs.csv"
    if supplier_xlsx.exists():
        supplier = _read_excel(supplier_xlsx, sheet_name=0)
    else:
        supplier = _read_csv(supplier_csv)

    comp = _read_csv(raw_dir / "competitor_prices.csv")

    # Build product dimension from all sources that have SKUs.
    product_rows: dict[str, dict] = {}

    def consider_product(sku_raw: object, title_raw: object, category_raw: object):
        sku = normalize_sku(sku_raw)
        if not sku:
            return
        title = normalize_title(title_raw)
        title_key = normalize_title_key(title)
        category = normalize_title(category_raw)
        existing = product_rows.get(sku)
        if not existing:
            product_rows[sku] = {
                "sku_canonical": sku,
                "product_title": title,
                "product_title_norm": title_key,
                "category": category,
                "active": True,
            }
        else:
            if not existing.get("product_title") and title:
                existing["product_title"] = title
            if not existing.get("product_title_norm") and title_key:
                existing["product_title_norm"] = title_key
            if not existing.get("category") and category:
                existing["category"] = category

    for df in (shopify, amazon):
        for _, row in df.iterrows():
            consider_product(row.get("sku"), row.get("product_title"), row.get("category"))
    for _, row in inv.iterrows():
        consider_product(row.get("sku"), row.get("product_title"), row.get("category"))
    for _, row in supplier.iterrows():
        consider_product(row.get("sku"), row.get("product_name"), None)
    for _, row in comp.iterrows():
        consider_product(row.get("sku"), row.get("product_title"), row.get("category"))

    products_upserted = _ensure_products(db, list(product_rows.values()))
    db.flush()

    title_key_to_sku = {
        p.product_title_norm: p.sku_canonical
        for p in db.execute(select(Product).where(Product.product_title_norm.is_not(None))).scalars().all()
        if p.product_title_norm
    }

    # Helper: current unit cost per SKU (latest). Populated after supplier costs ingestion.
    latest_costs: dict[str, float] = {}

    def insert_if_new(obj) -> bool:
        try:
            # Use a SAVEPOINT so one duplicate doesn't wipe the whole batch.
            with db.begin_nested():
                db.add(obj)
                db.flush()
            return True
        except IntegrityError:
            return False

    # Ingest supplier costs first so orders compute COGS/profit realistically.
    supplier_costs_inserted = 0
    for _, row in supplier.iterrows():
        sku = normalize_sku(row.get("sku"))
        if not sku:
            continue
        supplier_name = _safe_str(row.get("supplier")) or "Unknown Supplier"
        currency = (_safe_str(row.get("currency")) or settings.default_currency).upper()
        unit_cost = parse_money_to_usd(row.get("unit_cost"), currency)
        if unit_cost is None:
            continue
        lead = parse_int(row.get("lead_time_days"))
        moq = parse_int(row.get("moq_units"))
        updated = parse_datetime(row.get("last_updated"))

        row_hash = stable_row_hash(
            {
                "supplier": supplier_name,
                "sku": sku,
                "unit_cost_usd": round(unit_cost, 4),
                "last_updated": (updated.date().isoformat() if updated else None),
            }
        )
        sc = SupplierCost(
            supplier=supplier_name,
            sku_canonical=sku,
            currency=currency,
            unit_cost_usd=unit_cost,
            lead_time_days=lead,
            moq_units=moq,
            last_updated=updated,
            source_row_hash=row_hash,
        )
        if insert_if_new(sc):
            supplier_costs_inserted += 1

    # Refresh latest costs after insert.
    for sc in db.execute(select(SupplierCost).order_by(SupplierCost.last_updated.desc().nullslast(), SupplierCost.id.desc())).scalars().all():
        if sc.sku_canonical not in latest_costs:
            latest_costs[sc.sku_canonical] = float(sc.unit_cost_usd)

    orders_inserted = 0

    def ingest_orders(df: pd.DataFrame, channel_hint: str | None = None):
        nonlocal orders_inserted
        for _, row in df.iterrows():
            sku = normalize_sku(row.get("sku"))
            if not sku:
                continue
            order_id = _safe_str(row.get("order_id"))
            channel = _safe_str(row.get("channel")) or channel_hint or "Unknown"
            order_dt = parse_datetime(row.get("order_date"))
            if not order_dt:
                continue
            units = parse_int(row.get("units")) or 0
            if units <= 0:
                continue
            currency = (_safe_str(row.get("currency")) or settings.default_currency).upper()

            unit_price = parse_money_to_usd(row.get("unit_price"), currency) or 0.0
            discount = parse_money_to_usd(row.get("discount"), currency) or 0.0
            shipping = parse_money_to_usd(row.get("shipping"), currency) or 0.0
            tax = parse_money_to_usd(row.get("tax"), currency) or 0.0
            fee = parse_money_to_usd(row.get("platform_fee"), currency) or 0.0

            revenue = max(0.0, units * unit_price - discount) + shipping + tax
            unit_cost = latest_costs.get(sku, 0.0)
            cogs = units * unit_cost
            gross_profit = revenue - cogs - fee
            margin = (gross_profit / revenue) if revenue > 0 else 0.0

            dedupe_payload = {
                "order_id": order_id,
                "channel": channel,
                "order_date": order_dt.isoformat(),
                "sku": sku,
                "units": units,
                "unit_price_usd": round(unit_price, 4),
            }
            row_hash = stable_row_hash(dedupe_payload)

            o = OrderLine(
                order_id=order_id or f"{channel[:2].upper()}-{order_dt.strftime('%Y%m%d')}-{sku}",
                channel=channel,
                order_date=order_dt,
                sku_canonical=sku,
                units=units,
                currency=currency,
                unit_price_usd=unit_price,
                discount_usd=discount,
                shipping_usd=shipping,
                tax_usd=tax,
                platform_fee_usd=fee,
                revenue_usd=revenue,
                cogs_usd=cogs,
                gross_profit_usd=gross_profit,
                margin_pct=margin,
                customer_region=_safe_str(row.get("customer_region")),
                source_row_hash=row_hash,
            )
            if insert_if_new(o):
                orders_inserted += 1

    ingest_orders(shopify, channel_hint="Shopify")
    ingest_orders(amazon, channel_hint="Amazon")

    inventory_inserted = 0
    for _, row in inv.iterrows():
        sku = normalize_sku(row.get("sku"))
        if not sku:
            continue
        snap_dt = parse_datetime(row.get("snapshot_date")) or datetime.utcnow()
        wh = _safe_str(row.get("warehouse")) or "WH1"
        on_hand = parse_int(row.get("on_hand")) or 0
        reserved = parse_int(row.get("reserved")) or 0
        inbound = parse_int(row.get("inbound")) or 0
        rp = parse_int(row.get("reorder_point"))

        row_hash = stable_row_hash(
            {
                "snapshot_date": snap_dt.date().isoformat(),
                "warehouse": wh,
                "sku": sku,
                "on_hand": on_hand,
                "reserved": reserved,
                "inbound": inbound,
            }
        )
        inv_obj = InventorySnapshot(
            snapshot_date=snap_dt,
            warehouse=wh,
            sku_canonical=sku,
            on_hand=on_hand,
            reserved=reserved,
            inbound=inbound,
            reorder_point=rp,
            source_row_hash=row_hash,
        )
        if insert_if_new(inv_obj):
            inventory_inserted += 1

    competitor_prices_inserted = 0
    for _, row in comp.iterrows():
        capture_dt = parse_datetime(row.get("capture_date"))
        if not capture_dt:
            continue
        competitor = _safe_str(row.get("competitor")) or "Unknown"
        currency = (_safe_str(row.get("currency")) or settings.default_currency).upper()
        price = parse_money_to_usd(row.get("competitor_price"), currency)
        if price is None or price <= 0:
            continue

        sku = normalize_sku(row.get("sku"))
        title = normalize_title(row.get("product_title"))
        title_key = normalize_title_key(title)

        matched_method = None
        score = None
        if not sku:
            mr = match_title_to_sku(title_key=title_key, known_title_keys_to_sku=title_key_to_sku)
            if mr.matched:
                sku = mr.sku_canonical
                matched_method = mr.method
                score = mr.score

        row_hash = stable_row_hash(
            {
                "capture_date": capture_dt.date().isoformat(),
                "competitor": competitor,
                "sku": sku,
                "title_key": title_key,
                "price_usd": round(price, 4),
            }
        )

        cp = CompetitorPrice(
            capture_date=capture_dt,
            competitor=competitor,
            sku_canonical=sku,
            product_title=title,
            currency=currency,
            competitor_price_usd=price,
            url=_safe_str(row.get("url")),
            source_row_hash=row_hash,
        )
        if insert_if_new(cp):
            competitor_prices_inserted += 1

            # If competitor title matched a known SKU, backfill product title if missing.
            if sku and matched_method and title:
                p = db.execute(select(Product).where(Product.sku_canonical == sku)).scalar_one_or_none()
                if p and not p.product_title:
                    p.product_title = title
                    p.product_title_norm = title_key

    db.commit()
    return IngestionCounts(
        products_upserted=products_upserted,
        orders_inserted=orders_inserted,
        inventory_inserted=inventory_inserted,
        supplier_costs_inserted=supplier_costs_inserted,
        competitor_prices_inserted=competitor_prices_inserted,
    )

