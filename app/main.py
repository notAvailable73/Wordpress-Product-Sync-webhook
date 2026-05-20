"""FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import connect, dev, disconnect, health, tenants
from app.config import get_settings
from app.db.client import close_client
from app.jobs.daily_sync import start_scheduler, stop_scheduler
from app.utils.logging import configure_logging, get_logger
from app.webhooks import router as webhooks_router

log = get_logger("main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    start_scheduler()
    log.info("application started")
    try:
        yield
    finally:
        stop_scheduler()
        await close_client()
        log.info("application stopped")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="WooCommerce Webhook Sync Service",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins(),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(connect.router)
    app.include_router(disconnect.router)
    app.include_router(tenants.router)
    app.include_router(webhooks_router.router)

    if settings.enable_dev_endpoints:
        app.include_router(dev.router)
        log.warning("dev endpoints enabled — do not use in production")

    return app


app = create_app()
