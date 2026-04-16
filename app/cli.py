from __future__ import annotations

import argparse
from pathlib import Path
from dataclasses import dataclass

from app.config import settings
from app.analytics.service import generate_alerts, generate_repricing_recommendations, snapshot_analytics
from app.exports.excel_report import build_excel_report
from app.ingestion.pipeline import ingest_raw_feeds
from app.ingestion.sample_data import SampleDataSpec, generate_raw_feeds, spec_from_profile
from app.storage.db import SessionLocal, init_db


@dataclass(frozen=True)
class CliResult:
    ok: bool
    message: str


def _build_spec(args: argparse.Namespace) -> SampleDataSpec:
    base = spec_from_profile(args.profile or settings.sample_data_profile)
    return SampleDataSpec(
        n_products=args.products or base.n_products,
        shopify_order_lines=args.shopify_lines or base.shopify_order_lines,
        amazon_order_lines=args.amazon_lines or base.amazon_order_lines,
        competitor_rows=args.competitor_rows or base.competitor_rows,
        avg_lines_per_order=args.avg_lines_per_order if args.avg_lines_per_order is not None else base.avg_lines_per_order,
        avg_units_per_line=args.avg_units_per_line if args.avg_units_per_line is not None else base.avg_units_per_line,
    )


def cmd_generate_sample_data(args: argparse.Namespace) -> CliResult:
    spec = _build_spec(args)
    paths = generate_raw_feeds(settings.raw_data_dir, spec=spec, seed=args.seed or settings.sample_seed)
    rendered = "\n".join([f"- {k}: {v}" for k, v in paths.items()])
    return CliResult(ok=True, message=f"Generated raw feeds:\n{rendered}")


def cmd_run_all(args: argparse.Namespace) -> CliResult:
    out: list[str] = []
    out.append(cmd_generate_sample_data(args).message)

    if args.reset_db:
        try:
            Path(settings.sqlite_path).unlink(missing_ok=True)  # type: ignore[arg-type]
        except Exception:
            # Best-effort; init_db will create if missing.
            pass

    init_db()
    with SessionLocal() as db:
        counts = ingest_raw_feeds(db)
        alerts = generate_alerts(db)
        repricing = generate_repricing_recommendations(db)
        snapshot_analytics(db)
        report = build_excel_report(db, window_days=30)
    out.append(
        "Ingestion complete:\n"
        f"- products_upserted: {counts.products_upserted}\n"
        f"- orders_inserted: {counts.orders_inserted}\n"
        f"- inventory_inserted: {counts.inventory_inserted}\n"
        f"- supplier_costs_inserted: {counts.supplier_costs_inserted}\n"
        f"- competitor_prices_inserted: {counts.competitor_prices_inserted}"
    )
    out.append(f"Alerts generated: {alerts['alerts_created']}")
    out.append(f"Repricing recommendations generated: {repricing['repricing_recommendations_created']}")
    out.append(f"Excel report exported: {report.path}")

    return CliResult(ok=True, message="\n\n".join(out))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="retail-intelligence")
    sub = p.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate-sample-data", help="Create messy multi-source raw feeds in data/raw/")
    g.add_argument("--profile", choices=["small", "large"], default=None, help="Dataset scale preset")
    g.add_argument("--seed", type=int, default=None)
    g.add_argument("--products", type=int, default=None, help="Number of products/SKUs to generate")
    g.add_argument("--shopify-lines", type=int, default=None, help="Shopify order line count")
    g.add_argument("--amazon-lines", type=int, default=None, help="Amazon order line count")
    g.add_argument("--competitor-rows", type=int, default=None, help="Competitor pricing row count")
    g.add_argument("--avg-lines-per-order", type=float, default=None)
    g.add_argument("--avg-units-per-line", type=float, default=None)
    g.set_defaults(func=cmd_generate_sample_data)

    a = sub.add_parser("run-all", help="Generate feeds, ingest, compute alerts, export Excel report")
    a.add_argument("--profile", choices=["small", "large"], default=None, help="Dataset scale preset")
    a.add_argument("--seed", type=int, default=None)
    a.add_argument("--products", type=int, default=None)
    a.add_argument("--shopify-lines", type=int, default=None)
    a.add_argument("--amazon-lines", type=int, default=None)
    a.add_argument("--competitor-rows", type=int, default=None)
    a.add_argument("--avg-lines-per-order", type=float, default=None)
    a.add_argument("--avg-units-per-line", type=float, default=None)
    a.add_argument("--reset-db", action="store_true", default=False, help="Delete SQLite DB first (fresh regenerate)")
    a.set_defaults(func=cmd_run_all)

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    result: CliResult = args.func(args)
    print(result.message)
    raise SystemExit(0 if result.ok else 1)


if __name__ == "__main__":
    main()

