from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from app.config import settings


@dataclass(frozen=True)
class SampleDataSpec:
    """
    Controls for synthetic feed generation.

    Notes:
    - Order feeds are *order-line* exports (each row is a line item).
    - `avg_lines_per_order` controls how many lines share an `order_id`.
    """

    n_products: int
    shopify_order_lines: int
    amazon_order_lines: int
    competitor_rows: int

    avg_lines_per_order: float = 1.6
    avg_units_per_line: float = 1.4
    order_days_span: int = 35
    # Popularity curve: lower = more diverse baskets, higher = more concentrated
    popularity_zipf_s: float = 0.85
    popularity_long_tail_share: float = 0.55

    # Pricing realism
    usd_price_min: float = 12.0
    usd_price_max: float = 220.0
    promo_discount_pct_max: float = 0.18

    # Catalog realism / match quality
    competitor_only_sku_ratio: float = 0.02
    competitor_missing_sku_ratio: float = 0.06


def spec_from_profile(profile: str) -> SampleDataSpec:
    p = (profile or "").strip().lower() or settings.sample_data_profile
    if p == "small":
        return SampleDataSpec(
            n_products=settings.sample_n_products_small,
            shopify_order_lines=settings.sample_shopify_order_lines_small,
            amazon_order_lines=settings.sample_amazon_order_lines_small,
            competitor_rows=settings.sample_competitor_rows_small,
            avg_lines_per_order=settings.sample_avg_lines_per_order_small,
            avg_units_per_line=settings.sample_avg_units_per_line_small,
            order_days_span=55,
            popularity_zipf_s=0.95,
            popularity_long_tail_share=0.45,
        )
    return SampleDataSpec(
        n_products=settings.sample_n_products_large,
        shopify_order_lines=settings.sample_shopify_order_lines_large,
        amazon_order_lines=settings.sample_amazon_order_lines_large,
        competitor_rows=settings.sample_competitor_rows_large,
        avg_lines_per_order=settings.sample_avg_lines_per_order_large,
        avg_units_per_line=settings.sample_avg_units_per_line_large,
        order_days_span=35,
        popularity_zipf_s=0.82,
        popularity_long_tail_share=0.60,
    )


def _sku_aliases(canonical: str) -> list[str]:
    base = canonical.replace("-", "")
    return [
        canonical,
        canonical.lower(),
        canonical.upper(),
        canonical.replace("-", "_"),
        f" {canonical} ",
        base,
        base.lower(),
        base.upper(),
    ]


def _messy_money(amount: float, currency: str, rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.04:
        return ""
    if roll < 0.07:
        return "N/A"
    if roll < 0.09:
        return "$-"
    if currency == "USD":
        if roll < 0.22:
            return f"${amount:,.2f}"
        if roll < 0.30:
            return f"USD {amount:,.2f}"
        if roll < 0.33:
            return f"{amount:,.2f} usd"
        return f"{amount:.2f}"
    if currency == "EUR":
        if roll < 0.22:
            return f"€{amount:,.2f}"
        if roll < 0.33:
            # decimal comma
            return f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " €"
        return f"EUR {amount:.2f}"
    if currency == "GBP":
        if roll < 0.22:
            return f"£{amount:,.2f}"
        return f"GBP {amount:.2f}"
    return f"{amount:.2f}"


def _messy_date(dt: datetime, rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.12:
        return dt.strftime("%m/%d/%y")  # US short
    if roll < 0.24:
        return dt.strftime("%Y/%m/%d %H:%M")  # slash + time
    if roll < 0.34:
        return dt.strftime("%b %d %Y")  # textual
    if roll < 0.40:
        return dt.strftime("%d-%m-%Y")  # EU order
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def generate_raw_feeds(raw_dir: Path, spec: SampleDataSpec | None = None, seed: int = 7) -> dict[str, Path]:
    """
    Generate messy-but-realistic raw feeds into `raw_dir`.

    Outputs:
      - shopify_orders.csv
      - amazon_orders.csv
      - inventory_snapshot.csv
      - supplier_costs.xlsx (and supplier_costs.csv)
      - competitor_prices.csv
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    spec = spec or spec_from_profile(settings.sample_data_profile)
    rng = random.Random(seed)

    categories = [
        ("Electronics", ["Ion", "Orbit", "Lumen", "VoltEdge"], ["USB-C Fast Charger", "Phone Stand", "Desk Lamp", "Cable Kit", "Power Bank"]),
        ("Apparel", ["Nimbus", "Boreal", "Terra", "Summit"], ["Running Socks", "Beanie", "Hoodie", "Performance Tee", "Trail Cap"]),
        ("Fitness", ["Pulse", "Summit", "Apex"], ["Yoga Mat", "Resistance Bands", "Kettlebell", "Foam Roller", "Jump Rope"]),
        ("Home", ["Lumen", "Terra", "Northwind"], ["Lunch Bag", "Storage Bin", "Desk Organizer", "Water Pitcher", "Travel Mug"]),
        ("Bottles", ["Apex", "Terra"], ["Stainless Bottle", "Insulated Bottle", "Kids Bottle", "Bottle Lid Replacement"]),
        ("Accessories", ["Apex", "Orbit", "Nimbus"], ["Replacement Lid", "Carabiner Clip", "Travel Pouch", "Accessory Kit"]),
    ]
    colors = ["Black", "White", "Navy", "Sand", "Forest", "Graphite", "Coral", "Stone"]
    sizes = ["Small", "Medium", "Large"]
    watt = ["20W", "30W", "45W", "65W", "100W"]
    ounce = ["18oz", "24oz", "32oz", "40oz"]
    packs = ["1 Pack", "2 Pack", "3 Pack", "5 Pack"]

    def build_catalog(n: int) -> list[dict]:
        rows: list[dict] = []
        base_sku = 200000
        for i in range(n):
            cat, brands, nouns = rng.choice(categories)
            brand = rng.choice(brands)
            noun = rng.choice(nouns)

            variant_bits: list[str] = []
            if cat == "Electronics":
                variant_bits.append(rng.choice(watt))
            if cat == "Bottles":
                variant_bits.append(rng.choice(ounce))
            if cat in ("Apparel",):
                variant_bits.append(rng.choice(sizes))
            if rng.random() < 0.65:
                variant_bits.append(rng.choice(colors))
            if cat in ("Apparel", "Accessories") and rng.random() < 0.35:
                variant_bits.append(rng.choice(packs))

            title = f"{brand} {noun}"
            if variant_bits:
                title = f"{title} - " + " / ".join(variant_bits)

            sku = f"SKU-{base_sku + i}"
            rows.append({"sku": sku, "product_title": title, "category": cat})
        return rows

    catalog = build_catalog(spec.n_products)

    # Popularity curve: mixture of bestsellers + long tail (diversity).
    # Zipf-like weights: w(k) ~ 1/k^s
    s = float(spec.popularity_zipf_s)
    weights = [1.0 / (math.pow(k + 1, s)) for k in range(len(catalog))]
    total_w = sum(weights)
    weights = [w / total_w for w in weights]

    # Add competitor-only SKUs that appear in competitor pricing but not internal feeds yet.
    competitor_only_count = max(8, int(spec.n_products * spec.competitor_only_sku_ratio))
    competitor_only = []
    for j in range(competitor_only_count):
        cat, brands, nouns = rng.choice(categories)
        sku = f"SKU-{900000 + j}"
        competitor_only.append((sku, f"{rng.choice(brands)} {rng.choice(nouns)} - New", cat))

    def pick_catalog_item() -> tuple[str, str, str]:
        # Force diversity: with `long_tail_share` pick uniformly from the bottom 80% of SKUs.
        if rng.random() < float(spec.popularity_long_tail_share):
            start = int(len(catalog) * 0.20)
            idx = rng.randrange(start, len(catalog))
        else:
            idx = rng.choices(range(len(catalog)), weights=weights, k=1)[0]
        item = catalog[idx]
        return item["sku"], item["product_title"], item["category"]

    def price_for(category: str) -> float:
        if category == "Electronics":
            return rng.uniform(24.0, 169.0)
        if category == "Apparel":
            return rng.uniform(16.0, 84.0)
        if category == "Fitness":
            return rng.uniform(18.0, 149.0)
        if category == "Home":
            return rng.uniform(14.0, 109.0)
        if category == "Bottles":
            return rng.uniform(19.0, 79.0)
        return rng.uniform(spec.usd_price_min, spec.usd_price_max)

    sku_to_msrp: dict[str, float] = {}
    for item in catalog:
        sku_to_msrp[item["sku"]] = price_for(item["category"])

    # Orders
    def generate_orders(channel: str, n_lines: int) -> pd.DataFrame:
        # Keep orders in a recent window so 30-day analytics reflects full scale.
        base = datetime.utcnow() - timedelta(days=int(spec.order_days_span))
        rows: list[dict] = []
        # approximate order count based on average lines per order
        approx_orders = max(1, int(n_lines / max(1e-9, spec.avg_lines_per_order)))
        line_i = 0
        for order_i in range(approx_orders):
            days_offset = rng.randint(0, int(spec.order_days_span))
            order_dt = base + timedelta(days=days_offset, hours=rng.randint(0, 23), minutes=rng.randint(0, 59))
            order_id = f"{channel[:2].upper()}-{2000000 + order_i}"

            # per-order shared fields (some exports repeat them on every line)
            order_currency = rng.choices(["USD", "USD", "USD", "EUR", "GBP"], weights=[82, 0, 0, 13, 5])[0]
            customer_region = rng.choice(["US", "US", "US", "US", "CA", "GB", "DE", "FR", "AU", ""])

            # number of lines in this order
            n_this = rng.choices([1, 2, 3, 4], weights=[55, 28, 12, 5])[0]
            for _ in range(n_this):
                if line_i >= n_lines:
                    break
                sku, title, cat = pick_catalog_item()
                sku_raw = rng.choice(_sku_aliases(sku))

                # Units: mostly 1–2, sometimes 3–5, rare bulk
                units = max(1, int(round(rng.gauss(spec.avg_units_per_line, 0.8))))
                if rng.random() < 0.03:
                    units = rng.randint(6, 12)

                msrp = sku_to_msrp[sku]
                channel_mult = 0.96 if channel == "Amazon" else 1.00
                unit_price = msrp * rng.uniform(0.92, 1.04) * channel_mult

                discount = 0.0
                if rng.random() < 0.22:
                    discount = (unit_price * units) * rng.uniform(0.03, spec.promo_discount_pct_max)

                # Shipping/tax modeled per-line for simplicity; total still realistic.
                shipping = 0.0 if rng.random() < 0.55 else rng.uniform(3.99, 9.99)
                tax = max(0.0, (unit_price * units - discount) * rng.uniform(0.035, 0.095))

                if channel == "Amazon":
                    fee = (unit_price * units) * rng.uniform(0.09, 0.17)
                else:
                    fee = (unit_price * units) * rng.uniform(0.022, 0.055)

                # messy title behavior
                if rng.random() < 0.08:
                    title = title.replace(" - ", "-").replace("  ", " ")
                if rng.random() < 0.05:
                    title = title.replace("USB-C", "USBC")
                if rng.random() < 0.05:
                    title = title.upper()

                row = {
                    "order_id": order_id,
                    "channel": channel,
                    "order_date": _messy_date(order_dt, rng),
                    "sku": sku_raw,
                    "product_title": title if rng.random() > 0.03 else "",
                    "category": cat if rng.random() > 0.06 else "",
                    "units": units if rng.random() > 0.01 else "",
                    "currency": order_currency if rng.random() > 0.02 else "",
                    "unit_price": _messy_money(unit_price, order_currency, rng),
                    "discount": _messy_money(discount, order_currency, rng),
                    "shipping": _messy_money(shipping, order_currency, rng),
                    "tax": _messy_money(tax, order_currency, rng),
                    "platform_fee": _messy_money(fee, order_currency, rng),
                    "customer_region": customer_region,
                }
                rows.append(row)
                line_i += 1

                # occasional duplicate lines
                if rng.random() < 0.012:
                    rows.append(row.copy())

        df = pd.DataFrame(rows)
        if rng.random() < 0.5:
            df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)
        return df

    shopify_df = generate_orders("Shopify", spec.shopify_order_lines)
    amazon_df = generate_orders("Amazon", spec.amazon_order_lines)

    shopify_path = raw_dir / "shopify_orders.csv"
    amazon_path = raw_dir / "amazon_orders.csv"
    shopify_df.to_csv(shopify_path, index=False)
    amazon_df.to_csv(amazon_path, index=False)

    # Inventory snapshot (warehouse export style)
    inv_rows: list[dict] = []
    snapshot_dt = datetime(2026, 4, 8, 6, 0, 0)
    for item in catalog:
        sku = item["sku"]
        name = item["product_title"]
        cat = item["category"]
        warehouse = rng.choice(["WH1", "WH2", "WH3"])

        # Inventory: most SKUs have meaningful on-hand; some are low to trigger alerts.
        on_hand = max(0, int(rng.lognormvariate(4.3, 0.65)))  # ~ 40–120 typical
        reserved = max(0, int(rng.gauss(10, 8)))
        inbound = max(0, int(rng.lognormvariate(3.4, 0.8))) if rng.random() < 0.55 else 0

        if rng.random() < 0.08:
            on_hand = max(0, int(rng.gauss(10, 8)))
        if rng.random() < 0.03:
            on_hand = max(0, int(rng.gauss(3, 3)))

        # Reorder point by category (higher for fast-moving, lower for niche)
        reorder_point = {
            "Electronics": rng.choice([12, 15, 18, 24]),
            "Apparel": rng.choice([10, 12, 15, 18]),
            "Fitness": rng.choice([10, 12, 15, 20]),
            "Home": rng.choice([8, 10, 12, 15]),
            "Bottles": rng.choice([12, 15, 18, 24]),
            "Accessories": rng.choice([8, 10, 12, 15]),
        }.get(cat, rng.choice([10, 12, 15, 20]))

        inv_rows.append(
            {
                "snapshot_date": _messy_date(snapshot_dt, rng),
                "warehouse": warehouse,
                "sku": rng.choice(_sku_aliases(sku)),
                "product_title": name if rng.random() > 0.08 else "",
                "category": cat,
                "on_hand": on_hand if rng.random() > 0.03 else "",
                "reserved": reserved if rng.random() > 0.06 else "",
                "inbound": inbound if rng.random() > 0.10 else "",
                "reorder_point": reorder_point if rng.random() > 0.06 else rng.choice(["", None]),
            }
        )

    inv_df = pd.DataFrame(inv_rows)
    inv_path = raw_dir / "inventory_snapshot.csv"
    inv_df.to_csv(inv_path, index=False)

    # Supplier costs (Excel + CSV)
    cost_rows: list[dict] = []
    suppliers = [
        "Northwind Supply Co.",
        "BluePeak Imports",
        "Everlane Manufacturing",
        "SinoTrade Logistics",
        "Pacific Rim Wholesale",
    ]
    for item in catalog:
        sku = item["sku"]
        name = item["product_title"]
        cat = item["category"]

        currency = rng.choices(["USD", "USD", "USD", "EUR", "GBP"], weights=[80, 0, 0, 15, 5])[0]
        msrp = sku_to_msrp[sku]
        # cost ratio by category; electronics usually lower margin than accessories
        if cat == "Electronics":
            cost_ratio = rng.uniform(0.52, 0.74)
        elif cat in ("Bottles", "Home"):
            cost_ratio = rng.uniform(0.38, 0.58)
        elif cat == "Apparel":
            cost_ratio = rng.uniform(0.32, 0.52)
        else:
            cost_ratio = rng.uniform(0.36, 0.60)

        base_cost = msrp * cost_ratio
        lead = rng.choice([7, 10, 14, 18, 21, 28, 35])
        moq = rng.choice([24, 48, 72, 96, 120, 180, 240])
        cost_rows.append(
            {
                "supplier": rng.choice(suppliers),
                "sku": rng.choice(_sku_aliases(sku)),
                "product_name": name if rng.random() > 0.10 else name.replace(" - ", "-"),
                "currency": currency if rng.random() > 0.02 else "",
                "unit_cost": _messy_money(base_cost, currency, rng),
                "lead_time_days": lead if rng.random() > 0.06 else "",
                "moq_units": moq if rng.random() > 0.08 else "",
                "last_updated": _messy_date(snapshot_dt - timedelta(days=rng.randint(1, 60)), rng),
            }
        )

    costs_df = pd.DataFrame(cost_rows)
    supplier_csv_path = raw_dir / "supplier_costs.csv"
    supplier_xlsx_path = raw_dir / "supplier_costs.xlsx"
    costs_df.to_csv(supplier_csv_path, index=False)
    with pd.ExcelWriter(supplier_xlsx_path, engine="openpyxl") as writer:
        costs_df.to_excel(writer, index=False, sheet_name="Costs")

    # Competitor pricing feed
    comp_rows: list[dict] = []
    competitors = ["PriceRunner", "ChannelWatch", "Competitrack", "ShopCompare", "MarketPulse"]
    all_for_comp = [(i["sku"], i["product_title"], i["category"]) for i in catalog] + competitor_only

    for _ in range(spec.competitor_rows):
        sku, name, cat = rng.choice(all_for_comp)
        sku_raw = rng.choice(_sku_aliases(sku))
        competitor = rng.choice(competitors)
        currency = rng.choices(["USD", "EUR", "GBP"], weights=[82, 13, 5])[0]

        msrp = sku_to_msrp.get(sku, rng.uniform(18.0, 120.0))
        price = msrp * rng.uniform(0.86, 1.05)
        if rng.random() < 0.20:
            price = msrp * rng.uniform(0.80, 0.93)  # aggressive undercut

        comp_rows.append(
            {
                "capture_date": _messy_date(snapshot_dt - timedelta(days=rng.randint(0, 10)), rng),
                "competitor": competitor,
                "sku": sku_raw if rng.random() > spec.competitor_missing_sku_ratio else "",
                "product_title": name if rng.random() > 0.08 else name.upper(),
                "category": cat if rng.random() > 0.07 else "",
                "currency": currency if rng.random() > 0.02 else "",
                "competitor_price": _messy_money(price, currency, rng),
                "url": rng.choice(
                    [
                        "https://example.com/p/123",
                        "https://example.com/p/124?ref=cmp",
                        "",
                        None,
                    ]
                ),
            }
        )

    comp_df = pd.DataFrame(comp_rows)
    comp_path = raw_dir / "competitor_prices.csv"
    comp_df.to_csv(comp_path, index=False)

    return {
        "shopify_orders": shopify_path,
        "amazon_orders": amazon_path,
        "inventory_snapshot": inv_path,
        "supplier_costs_csv": supplier_csv_path,
        "supplier_costs_xlsx": supplier_xlsx_path,
        "competitor_prices": comp_path,
    }

