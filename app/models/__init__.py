"""
SQLAlchemy ORM models live in this package.

Importing `app.models` should register all tables with SQLAlchemy metadata.
"""

from app.models.tables import (  # noqa: F401
    Alert,
    AnalyticsSnapshot,
    CompetitorPrice,
    InventorySnapshot,
    OrderLine,
    Product,
    RepricingRecommendation,
    SupplierCost,
)

