from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Retail Inventory, Pricing & Profit Intelligence Platform"
    environment: Literal["dev", "test", "prod"] = "dev"

    workspace_root: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1])
    data_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data")
    raw_data_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data" / "raw")
    processed_data_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data" / "processed")
    exports_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1] / "exports_out")

    sqlite_path: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data" / "retail_intelligence.sqlite3")

    default_currency: str = "USD"
    fx_usd_per_eur: float = 1.08
    fx_usd_per_gbp: float = 1.27

    low_stock_threshold_units: int = 12
    critical_stockout_days: int = 7
    reorder_days_target: int = 21
    margin_target_pct: float = 0.30
    max_price_decrease_pct: float = 0.12

    # Synthetic data generation defaults (portfolio demos)
    sample_data_profile: Literal["small", "large"] = "large"
    sample_seed: int = 7

    sample_n_products_large: int = 2000
    sample_shopify_order_lines_large: int = 15000
    sample_amazon_order_lines_large: int = 14000
    sample_avg_lines_per_order_large: float = 1.6
    sample_avg_units_per_line_large: float = 1.4
    sample_competitor_rows_large: int = 14000

    sample_n_products_small: int = 120
    sample_shopify_order_lines_small: int = 450
    sample_amazon_order_lines_small: int = 350
    sample_avg_lines_per_order_small: float = 1.4
    sample_avg_units_per_line_small: float = 1.2
    sample_competitor_rows_small: int = 600


settings = Settings()

