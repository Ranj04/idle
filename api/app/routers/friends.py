import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.blocks import blocked_user_ids
from app.db import get_session
from app.enums import UserStatus
from app.friends import mutual_friend_ids
from app.models import Friendship, User
from app.schemas import DetailOut, FriendOut
from app.security import get_current_user

router = APIRouter(prefix="/me/friends", tags=["friends"])


@router.put("/{user_id}", response_model=DetailOut)
async def add_friend(
    user_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> DetailOut:
    if user_id == user.id:
        raise HTTPException(status_code=400, detail="you can't friend yourself")

    target = await session.get(User, user_id)
    if (
        target is None
        or target.status != UserStatus.active
        or target.campus_id != user.campus_id
    ):
        raise HTTPException(status_code=404, detail="user not found")
    if user_id in await blocked_user_ids(session, user.id):
        raise HTTPException(status_code=403, detail="you can't friend this user")

    await session.execute(
        insert(Friendship)
        .values(user_id=user.id, friend_id=user_id)
        .on_conflict_do_nothing(index_elements=["user_id", "friend_id"])
    )
    await session.commit()
    return DetailOut(detail="friend added")


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_friend(
    user_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    edge = await session.get(
        Friendship, {"user_id": user.id, "friend_id": user_id}
    )
    if edge is not None:
        await session.delete(edge)
        await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("", response_model=list[FriendOut])
async def list_friends(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[FriendOut]:
    friend_ids = await mutual_friend_ids(session, user.id)
    if not friend_ids:
        return []
    friends = (
        await session.scalars(
            select(User)
            .where(User.id.in_(friend_ids), User.status == UserStatus.active)
            .order_by(User.display_name, User.id)
        )
    ).all()
    return [
        FriendOut(id=friend.id, display_name=friend.display_name, photo_url=friend.photo_url)
        for friend in friends
    ]
