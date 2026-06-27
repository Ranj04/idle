import os
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.config import settings

# pool_pre_ping recovers transparently from connections the DB has dropped
# (idle timeouts, restarts) instead of raising "connection is closed".
_engine_kwargs: dict = {"echo": False, "future": True, "pool_pre_ping": True}
# In tests we disable connection pooling so asyncpg connections are never reused
# across event loops (each test / TestClient request may run on its own loop).
if os.environ.get("IDLE_TEST") == "1":
    _engine_kwargs["poolclass"] = NullPool

engine = create_async_engine(settings.database_url, **_engine_kwargs)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding a database session."""
    async with SessionLocal() as session:
        yield session
