from __future__ import annotations

import streamlit as st

from app.analytics.service import analytics_overview, channel_analytics, default_window, inventory_health, product_analytics
from app.storage.db import SessionLocal, init_db


st.set_page_config(
    page_title="Retail Intelligence Ops Dashboard",
    page_icon="📈",
    layout="wide",
)

def _fmt_money(n: float) -> str:
    n = float(n or 0.0)
    if n >= 1_000_000:
        return f"${n/1_000_000:.2f}M"
    if n >= 100_000:
        return f"${n/1_000:.0f}K"
    return f"${n:,.0f}"


@st.cache_data(ttl=60)
def load_overview(window_days: int):
    init_db()
    with SessionLocal() as db:
        return analytics_overview(db, default_window(window_days))


@st.cache_data(ttl=60)
def load_inventory(window_days: int):
    init_db()
    with SessionLocal() as db:
        return inventory_health(db, default_window(window_days))


@st.cache_data(ttl=60)
def load_products(window_days: int, limit: int):
    init_db()
    with SessionLocal() as db:
        return product_analytics(db, default_window(window_days), limit=limit)


@st.cache_data(ttl=60)
def load_channels(window_days: int):
    init_db()
    with SessionLocal() as db:
        return channel_analytics(db, default_window(window_days))


st.title("Retail Inventory, Pricing & Profit Intelligence")
st.caption("Internal ops dashboard for multi-channel e-commerce performance, inventory health, and pricing intelligence.")

with st.sidebar:
    st.subheader("Controls")
    window_days = st.slider("Lookback window (days)", min_value=7, max_value=180, value=30, step=1)
    product_limit = st.slider("Products to load", min_value=50, max_value=500, value=200, step=50)
    st.divider()
    st.write("Tip: run `python -m app.cli run-all` to (re)generate data and refresh the database.")

overview = load_overview(window_days)
kpis = overview["kpis"]

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Revenue (USD)", _fmt_money(kpis["total_revenue_usd"]))
c2.metric("Gross Profit (USD)", _fmt_money(kpis["gross_profit_usd"]))
c3.metric("Margin", f"{kpis['margin_pct']*100:.1f}%")
c4.metric("Units Sold", f"{kpis['total_units_sold']:,}")
c5.metric("Orders", f"{kpis['order_count']:,}")
c6.metric("AOV (USD)", f"${kpis['average_order_value_usd']:,.2f}")

left, right = st.columns([1.2, 1])

with left:
    st.subheader("Channel performance")
    st.dataframe(overview["channels"], use_container_width=True, hide_index=True)

with right:
    st.subheader("Top products (by revenue)")
    st.dataframe(overview["top_products"], use_container_width=True, hide_index=True)

st.divider()

inv = load_inventory(window_days)
inv_critical = [r for r in inv if r["stockout_risk"] == "critical"]
inv_warning = [r for r in inv if r["stockout_risk"] == "warning"]

ic1, ic2, ic3 = st.columns(3)
ic1.metric("SKUs at critical risk", len(inv_critical))
ic2.metric("SKUs needing reorder attention", len(inv_warning))
ic3.metric("Tracked SKUs (inventory)", len(inv))

st.subheader("Inventory health (sorted by days of cover)")
inv_focus = (inv_critical + inv_warning)[:250]
st.caption("Showing critical + warning SKUs (focus view). Expand for full inventory table.")
st.dataframe(inv_focus, use_container_width=True, hide_index=True)
with st.expander("Show full inventory table"):
    st.dataframe(inv, use_container_width=True, hide_index=True)

st.divider()

st.subheader("Product profitability (window)")
prod = load_products(window_days, product_limit)
low_margin = sorted(prod, key=lambda r: r.get("avg_margin_pct") or 0.0)[:25]
top_profit = sorted(prod, key=lambda r: r.get("gross_profit_usd") or 0.0, reverse=True)[:25]

pm1, pm2 = st.columns(2)
with pm1:
    st.markdown("**Low margin products**")
    st.dataframe(low_margin, use_container_width=True, hide_index=True)
with pm2:
    st.markdown("**Top gross profit contributors**")
    st.dataframe(top_profit, use_container_width=True, hide_index=True)

