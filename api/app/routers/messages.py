import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.activity_access import GOING_STATES, get_visible_activity, is_thread_member
from app.blocks import blocked_user_ids
from app.config import settings
from app.db import get_session
from app.models import ActivityParticipant, Message, User
from app.moderation import moderate_text
from app.otp import rate_limit_ok
from app.push import notify_new_message
from app.redis_client import get_redis
from app.schemas import MessageCreateIn, MessageOut
from app.security import get_current_user

router = APIRouter(prefix="/activities", tags=["messages"])


async def _thread_or_403(session, activity_id, user):
    """Fetch a campus-scoped activity the user may participate in, else 404/403."""
    act = await get_visible_activity(session, activity_id, user)
    if act is None:
        raise HTTPException(status_code=404, detail="activity not found")
    if not await is_thread_member(session, act.id, user.id):
        # Messaging exists ONLY for approved/attended participants. No DMs.
        raise HTTPException(
            status_code=403, detail="only participants can access this thread"
        )
    return act


@router.get("/{activity_id}/messages", response_model=list[MessageOut])
async def list_messages(
    activity_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[MessageOut]:
    act = await _thread_or_403(session, activity_id, user)
    blocked = await blocked_user_ids(session, user.id)
    query = (
        select(Message, User.display_name)
        .join(User, User.id == Message.user_id)
        .where(Message.activity_id == act.id)
        .order_by(Message.created_at)
    )
    # Hide messages from blocked users (both directions).
    if blocked:
        query = query.where(Message.user_id.notin_(blocked))
    rows = (await session.execute(query)).all()
    return [
        MessageOut(
            id=msg.id,
            activity_id=msg.activity_id,
            user_id=msg.user_id,
            author_display_name=display_name,
            body=msg.body,
            created_at=msg.created_at,
        )
        for msg, display_name in rows
    ]


@router.post(
    "/{activity_id}/messages",
    status_code=status.HTTP_201_CREATED,
    response_model=MessageOut,
)
async def post_message(
    activity_id: uuid.UUID,
    body: MessageCreateIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(get_redis),
) -> MessageOut:
    act = await _thread_or_403(session, activity_id, user)

    allowed = await rate_limit_ok(
        redis,
        f"msg:rl:{user.id}:{act.id}",
        settings.message_rate_limit,
        settings.message_rate_window_seconds,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="slow down a little"
        )

    # Moderate on write — block before the message becomes visible.
    result = await moderate_text(body.body)
    if not result.allowed:
        raise HTTPException(status_code=422, detail="message blocked by moderation")

    msg = Message(activity_id=act.id, user_id=user.id, body=body.body)
    session.add(msg)
    await session.commit()
    await session.refresh(msg)

    # Notify the other thread members (block-aware, never the author).
    blocked = await blocked_user_ids(session, user.id)
    recipients = [
        uid
        for uid in (
            await session.scalars(
                select(ActivityParticipant.user_id).where(
                    ActivityParticipant.activity_id == act.id,
                    ActivityParticipant.state.in_(GOING_STATES),
                    ActivityParticipant.user_id != user.id,
                )
            )
        ).all()
        if uid not in blocked
    ]
    await notify_new_message(session, act, user, body.body, recipients)

    return MessageOut(
        id=msg.id,
        activity_id=msg.activity_id,
        user_id=msg.user_id,
        author_display_name=user.display_name,
        body=msg.body,
        created_at=msg.created_at,
    )
