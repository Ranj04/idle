from collections.abc import AsyncGenerator

from redis.asyncio import Redis, from_url

from app.config import settings


async def get_redis() -> AsyncGenerator[Redis, None]:
    """FastAPI dependency: a Redis client scoped to the request.

    Created and closed per request so the client is never reused across event
    loops (matters for tests). At MVP traffic this overhead is negligible.
    """
    client = from_url(settings.redis_url, decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()
