from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import (
    alerts,
    analytics,
    competitor_prices,
    exports,
    inventory,
    products,
    repricing,
    orders,
    supplier_costs,
)


api_router = APIRouter()

api_router.include_router(products.router, prefix="/products", tags=["Products"])
api_router.include_router(orders.router, prefix="/orders", tags=["Orders"])
api_router.include_router(inventory.router, prefix="/inventory", tags=["Inventory"])
api_router.include_router(supplier_costs.router, prefix="/supplier-costs", tags=["Supplier Costs"])
api_router.include_router(competitor_prices.router, prefix="/competitor-prices", tags=["Competitor Prices"])
api_router.include_router(alerts.router, prefix="/alerts", tags=["Alerts"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Analytics"])
api_router.include_router(repricing.router, prefix="/repricing", tags=["Repricing"])
api_router.include_router(exports.router, prefix="/exports", tags=["Exports"])

