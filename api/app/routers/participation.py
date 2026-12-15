import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.activity_access import (
    GOING_STATES,
    build_detail,
    get_participant,
    get_visible_activity,
    going_count,
)
from app.blocks import blocked_user_ids
from app.db import get_session
from app.enums import ActivityStatus, ParticipantState
from app.models import ActivityParticipant, User
from app.push import notify_approval, notify_join_request
from app.schemas import ActivityDetailOut
from app.security import get_current_user

router = APIRouter(prefix="/activities", tags=["participation"])

_ACTIVE_STATES = (
    ParticipantState.requested,
    ParticipantState.approved,
    ParticipantState.attended,
)


async def _visible_or_404(session, activity_id, user, *, for_update=False):
    act = await get_visible_activity(
        session, activity_id, user, for_update=for_update
    )
    if act is None:
        raise HTTPException(status_code=404, detail="activity not found")
    return act


@router.post(
    "/{activity_id}/requests",
    status_code=status.HTTP_201_CREATED,
    response_model=ActivityDetailOut,
)
async def request_to_join(
    activity_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ActivityDetailOut:
    act = await _visible_or_404(session, activity_id, user)
    if act.status == ActivityStatus.cancelled:
        raise HTTPException(status_code=400, detail="activity is cancelled")
    if act.ends_at <= datetime.now(UTC):
        raise HTTPException(status_code=400, detail="activity has already ended")
    if act.creator_id == user.id:
        raise HTTPException(status_code=400, detail="you are the host of this activity")
    if act.creator_id in await blocked_user_ids(session, user.id):
        raise HTTPException(status_code=403, detail="you can't join this activity")

    part = await get_participant(session, act.id, user.id)
    if part is None:
        session.add(
            ActivityParticipant(
                activity_id=act.id, user_id=user.id, state=ParticipantState.requested
            )
        )
    elif part.state in _ACTIVE_STATES:
        raise HTTPException(status_code=409, detail="you have already requested or joined")
    else:
        # Previously declined/left — allow re-requesting.
        part.state = ParticipantState.requested

    await session.commit()
    await notify_join_request(session, act, user)  # tell the host
    return await build_detail(session, act, user)


@router.post("/{activity_id}/requests/{target_user_id}/approve", response_model=ActivityDetailOut)
async def approve_request(
    activity_id: uuid.UUID,
    target_user_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ActivityDetailOut:
    act = await _visible_or_404(session, activity_id, user, for_update=True)
    if act.creator_id != user.id:
        raise HTTPException(status_code=403, detail="only the host can approve requests")

    part = await get_participant(session, act.id, target_user_id)
    if part is None or part.state != ParticipantState.requested:
        raise HTTPException(status_code=404, detail="no pending request from this user")

    count = await going_count(session, act.id)
    if count >= act.max_participants:
        raise HTTPException(status_code=409, detail="activity is full")

    part.state = ParticipantState.approved
    if count + 1 >= act.max_participants:
        act.status = ActivityStatus.full

    await session.commit()
    await notify_approval(session, act, target_user_id)  # tell the joiner
    return await build_detail(session, act, user)


@router.post("/{activity_id}/requests/{target_user_id}/decline", response_model=ActivityDetailOut)
async def decline_request(
    activity_id: uuid.UUID,
    target_user_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ActivityDetailOut:
    act = await _visible_or_404(session, activity_id, user)
    if act.creator_id != user.id:
        raise HTTPException(status_code=403, detail="only the host can decline requests")

    part = await get_participant(session, act.id, target_user_id)
    if part is None or part.state != ParticipantState.requested:
        raise HTTPException(status_code=404, detail="no pending request from this user")

    part.state = ParticipantState.declined
    await session.commit()
    return await build_detail(session, act, user)


@router.post("/{activity_id}/leave", response_model=ActivityDetailOut)
async def leave_activity(
    activity_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ActivityDetailOut:
    act = await _visible_or_404(session, activity_id, user)
    if act.creator_id == user.id:
        raise HTTPException(
            status_code=400, detail="the host can't leave; cancel the activity instead"
        )

    part = await get_participant(session, act.id, user.id)
    if part is None or part.state not in _ACTIVE_STATES:
        raise HTTPException(status_code=400, detail="you are not part of this activity")

    was_going = part.state in GOING_STATES
    part.state = ParticipantState.left
    if was_going and act.status == ActivityStatus.full:
        act.status = ActivityStatus.open  # a spot opened up

    await session.commit()
    return await build_detail(session, act, user)
