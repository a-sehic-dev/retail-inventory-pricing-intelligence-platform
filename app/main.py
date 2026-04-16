from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api.router import api_router
from app.config import settings
from app.storage.db import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        lifespan=lifespan,
        contact={"name": "Data & Ops Engineering"},
        description=(
            "Internal platform API for multi-channel e-commerce inventory health, "
            "pricing intelligence, profitability analytics, and operational exports."
        ),
    )

    app.include_router(api_router)

    @app.get("/health", tags=["Ops"])
    def health():
        return {"status": "ok", "environment": settings.environment}

    return app


app = create_app()

