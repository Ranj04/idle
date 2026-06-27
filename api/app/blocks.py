"""Block relationship helper. A block hides content in BOTH directions, so the
set of "hidden" users for a viewer includes everyone they blocked and everyone
who blocked them.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Block


async def blocked_user_ids(session: AsyncSession, user_id: uuid.UUID) -> set[uuid.UUID]:
    blocked = await session.scalars(
        select(Block.blocked_id).where(Block.blocker_id == user_id)
    )
    blockers = await session.scalars(
        select(Block.blocker_id).where(Block.blocked_id == user_id)
    )
    return set(blocked.all()) | set(blockers.all())
