from fastapi import APIRouter
from redis.asyncio import from_url as redis_from_url
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import engine

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict:
    settings = get_settings()
    status = {
        "app": settings.app_name,
        "env": settings.app_env,
        "database": "down",
        "redis": "down",
        "status": "degraded",
    }

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        status["database"] = "up"
    except Exception as exc:  # noqa: BLE001 — surface health only
        status["database_error"] = str(exc.__class__.__name__)

    try:
        redis = redis_from_url(settings.redis_url, decode_responses=True)
        pong = await redis.ping()
        await redis.aclose()
        status["redis"] = "up" if pong else "down"
    except Exception as exc:  # noqa: BLE001
        status["redis_error"] = str(exc.__class__.__name__)

    if status["database"] == "up" and status["redis"] == "up":
        status["status"] = "ok"

    return status
