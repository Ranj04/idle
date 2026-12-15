import uuid

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models import Friendship


def _mutual_friend_ids_query(user_id: uuid.UUID):
    reverse = aliased(Friendship)
    return (
        select(Friendship.friend_id)
        .join(
            reverse,
            and_(
                reverse.user_id == Friendship.friend_id,
                reverse.friend_id == Friendship.user_id,
            ),
        )
        .where(Friendship.user_id == user_id)
    )


async def mutual_friend_ids(
    session: AsyncSession, user_id: uuid.UUID
) -> set[uuid.UUID]:
    rows = await session.scalars(_mutual_friend_ids_query(user_id))
    return set(rows.all())


async def are_mutual_friends(
    session: AsyncSession, a: uuid.UUID, b: uuid.UUID
) -> bool:
    if a == b:
        return False
    return (
        await session.scalar(
            select(_mutual_friend_ids_query(a).where(Friendship.friend_id == b).exists())
        )
    ) is True
