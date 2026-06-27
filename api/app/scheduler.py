"""Scheduled photo-unlock reveal. Each activity is scheduled in a Redis sorted
set keyed by its `ends_at`. A worker drains due jobs: it completes the activity
(attendance + reputation) and sends the "your photos are ready" reveal push.
"""

import uuid
from datetime import UTC, datetime

from redis.asyncio import from_url
from sqlalchemy import select

from app.activity_access import GOING_STATES
from app.config import settings
from app.db import SessionLocal
from app.models import Activity, ActivityParticipant
from app.push import notify_unlock
from app.reputation import complete_activity

UNLOCK_KEY = "idle:unlock_jobs"


async def schedule_unlock(redis, activity_id: uuid.UUID, ends_at: datetime) -> None:
    await redis.zadd(UNLOCK_KEY, {str(activity_id): ends_at.timestamp()})


async def unschedule_unlock(redis, activity_id: uuid.UUID) -> None:
    await redis.zrem(UNLOCK_KEY, str(activity_id))


async def process_due_unlocks(now: datetime | None = None) -> int:
    """Drain unlock jobs whose time has passed. Returns how many were processed."""
    now = now or datetime.now(UTC)
    redis = from_url(settings.redis_url, decode_responses=True)
    try:
        due = await redis.zrangebyscore(UNLOCK_KEY, 0, now.timestamp())
        for aid_str in due:
            activity_id = uuid.UUID(aid_str)
            # Settle attendance + reputation, then notify everyone who was in it.
            await complete_activity(activity_id)
            async with SessionLocal() as session:
                act = await session.get(Activity, activity_id)
                if act is not None:
                    recipients = (
                        await session.scalars(
                            select(ActivityParticipant.user_id).where(
                                ActivityParticipant.activity_id == activity_id,
                                ActivityParticipant.state.in_(GOING_STATES),
                            )
                        )
                    ).all()
                    await notify_unlock(session, act, recipients)
            await redis.zrem(UNLOCK_KEY, aid_str)
        return len(due)
    finally:
        await redis.aclose()
