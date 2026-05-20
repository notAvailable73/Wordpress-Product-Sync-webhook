"""Singleton async MongoDB client + database accessor."""

from __future__ import annotations

from functools import lru_cache

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config import get_settings


@lru_cache(maxsize=1)
def get_client() -> AsyncIOMotorClient:
    settings = get_settings()
    return AsyncIOMotorClient(settings.mongodb_uri)


def get_db() -> AsyncIOMotorDatabase:
    return get_client()[get_settings().mongodb_db_name]


async def close_client() -> None:
    client = get_client()
    client.close()
    get_client.cache_clear()
