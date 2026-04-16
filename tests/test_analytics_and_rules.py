from __future__ import annotations

from datetime import datetime, timedelta

from app.analytics.service import analytics_overview, default_window, generate_alerts, generate_repricing_recommendations
from app.config import settings
from app.models.tables import CompetitorPrice, InventorySnapshot, OrderLine, Product, RepricingRecommendation, SupplierCost
from sqlalchemy import select


def _seed_base_entities(db_session):
    p = Product(sku_canonical="SKU-1201", product_title="Ion USB-C Fast Charger 30W", product_title_norm="ion usb c fast charger 30w", category="Electronics", active=True)
    db_session.add(p)
    db_session.commit()


def test_overview_kpis_math(db_session):
    _seed_base_entities(db_session)
    now = datetime.utcnow()
    o1 = OrderLine(
        order_id="SH-1",
        channel="Shopify",
        order_date=now - timedelta(days=2),
        sku_canonical="SKU-1201",
        units=2,
        currency="USD",
        unit_price_usd=50.0,
        discount_usd=0.0,
        shipping_usd=0.0,
        tax_usd=0.0,
        platform_fee_usd=5.0,
        revenue_usd=100.0,
        cogs_usd=40.0,
        gross_profit_usd=55.0,
        margin_pct=0.55,
        customer_region="US",
        source_row_hash="h1",
    )
    db_session.add(o1)
    db_session.commit()

    ov = analytics_overview(db_session, default_window(30))
    assert ov["kpis"]["total_revenue_usd"] == 100.0
    assert ov["kpis"]["gross_profit_usd"] == 55.0
    assert abs(ov["kpis"]["margin_pct"] - 0.55) < 1e-9
    assert ov["kpis"]["total_units_sold"] == 2
    assert ov["kpis"]["order_count"] == 1


def test_generate_alerts_low_stock(db_session):
    _seed_base_entities(db_session)
    now = datetime.utcnow()
    inv = InventorySnapshot(
        snapshot_date=now,
        warehouse="WH1",
        sku_canonical="SKU-1201",
        on_hand=5,
        reserved=0,
        inbound=0,
        reorder_point=12,
        source_row_hash="inv1",
    )
    db_session.add(inv)
    db_session.add(
        OrderLine(
            order_id="AM-1",
            channel="Amazon",
            order_date=now - timedelta(days=3),
            sku_canonical="SKU-1201",
            units=10,
            currency="USD",
            unit_price_usd=49.0,
            discount_usd=0.0,
            shipping_usd=0.0,
            tax_usd=0.0,
            platform_fee_usd=0.0,
            revenue_usd=490.0,
            cogs_usd=200.0,
            gross_profit_usd=290.0,
            margin_pct=0.59,
            source_row_hash="h2",
        )
    )
    db_session.commit()

    out = generate_alerts(db_session, default_window(30))
    assert out["alerts_created"] >= 1


def test_generate_repricing_recommendations_respects_margin(db_session):
    _seed_base_entities(db_session)
    now = datetime.utcnow()
    db_session.add(SupplierCost(supplier="Northwind", sku_canonical="SKU-1201", currency="USD", unit_cost_usd=30.0, lead_time_days=10, moq_units=48, last_updated=now, source_row_hash="c1"))
    db_session.add(
        OrderLine(
            order_id="SH-2",
            channel="Shopify",
            order_date=now - timedelta(days=1),
            sku_canonical="SKU-1201",
            units=1,
            currency="USD",
            unit_price_usd=60.0,
            discount_usd=0.0,
            shipping_usd=0.0,
            tax_usd=0.0,
            platform_fee_usd=0.0,
            revenue_usd=60.0,
            cogs_usd=30.0,
            gross_profit_usd=30.0,
            margin_pct=0.5,
            source_row_hash="h3",
        )
    )
    db_session.add(CompetitorPrice(capture_date=now, competitor="PriceRunner", sku_canonical="SKU-1201", product_title="Ion USB-C Fast Charger 30W", currency="USD", competitor_price_usd=55.0, url=None, source_row_hash="cp1"))
    db_session.commit()

    out = generate_repricing_recommendations(db_session)
    assert out["repricing_recommendations_created"] >= 1

    rec = db_session.execute(select(RepricingRecommendation).order_by(RepricingRecommendation.id.desc())).scalars().first()
    assert rec is not None
    assert float(rec.recommended_price_usd) < 60.0
    assert float(rec.expected_margin_pct) >= settings.margin_target_pct

