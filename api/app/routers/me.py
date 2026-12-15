from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Campus, Interest, User, UserInterest
from app.schemas import CampusOut, DetailOut, InterestOut, MeOut, MeUpdateIn, PushTokenIn
from app.security import get_current_user

router = APIRouter(tags=["me"])


@router.post("/me/push-token", response_model=DetailOut)
async def register_push_token(
    body: PushTokenIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> DetailOut:
    """Register this device's Expo push token for the current user."""
    await session.execute(
        update(User)
        .where(User.id != user.id, User.expo_push_token == body.token)
        .values(expo_push_token=None)
    )
    user.expo_push_token = body.token
    await session.commit()
    return DetailOut(detail="registered")


@router.delete("/me/push-token", status_code=status.HTTP_204_NO_CONTENT)
async def clear_push_token(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    user.expo_push_token = None
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _serialize_me(session: AsyncSession, user: User) -> MeOut:
    campus = await session.get(Campus, user.campus_id)
    interests = (
        await session.scalars(
            select(Interest)
            .join(UserInterest, UserInterest.interest_id == Interest.id)
            .where(UserInterest.user_id == user.id)
            .order_by(Interest.label)
        )
    ).all()
    return MeOut(
        id=user.id,
        edu_email=user.edu_email,
        display_name=user.display_name,
        photo_url=user.photo_url,
        bio=user.bio,
        campus=CampusOut(id=campus.id, name=campus.name),
        interests=[InterestOut(id=i.id, label=i.label) for i in interests],
    )


@router.get("/me", response_model=MeOut)
async def get_me(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> MeOut:
    return await _serialize_me(session, user)


@router.patch("/me", response_model=MeOut)
async def update_me(
    body: MeUpdateIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> MeOut:
    if body.display_name is not None:
        user.display_name = body.display_name
    if body.photo_url is not None:
        user.photo_url = body.photo_url
    if body.bio is not None:
        user.bio = body.bio

    if body.interest_ids is not None:
        ids = set(body.interest_ids)
        if ids:
            existing = set(
                (await session.scalars(select(Interest.id).where(Interest.id.in_(ids)))).all()
            )
            unknown = ids - existing
            if unknown:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"unknown interest ids: {sorted(unknown)}",
                )
        # Replace the full set.
        await session.execute(delete(UserInterest).where(UserInterest.user_id == user.id))
        for interest_id in ids:
            session.add(UserInterest(user_id=user.id, interest_id=interest_id))

    await session.commit()
    await session.refresh(user)
    return await _serialize_me(session, user)
