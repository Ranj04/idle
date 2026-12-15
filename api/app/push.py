"""Push-notification seam (Expo Push). Dev: log to console. Prod: POST to Expo
when `push_enabled` is set. Domain `notify_*` helpers resolve recipients'
device tokens and build the user-facing copy.
"""

import logging
import uuid
from collections.abc import Iterable

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Activity, User

logger = logging.getLogger("idle.push")

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"


async def send_push(
    tokens: list[str], title: str, body: str, data: dict | None = None
) -> None:
    """Deliver one notification to a set of Expo device tokens."""
    tokens = [t for t in tokens if t]
    if not tokens:
        return
    if settings.push_enabled:
        messages = [
            {"to": t, "title": title, "body": body, "data": data or {}} for t in tokens
        ]
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(EXPO_PUSH_URL, json=messages)
    else:
        logger.info("push → %d device(s): [%s] %s", len(tokens), title, body)


async def _tokens_for(session: AsyncSession, user_ids: Iterable[uuid.UUID]) -> list[str]:
    ids = {u for u in user_ids if u is not None}
    if not ids:
        return []
    rows = await session.scalars(
        select(User.expo_push_token).where(
            User.id.in_(ids), User.expo_push_token.isnot(None)
        )
    )
    return list(rows.all())


async def notify_users(
    session: AsyncSession,
    user_ids: Iterable[uuid.UUID],
    title: str,
    body: str,
    data: dict | None = None,
) -> None:
    await send_push(await _tokens_for(session, user_ids), title, body, data)


# --- domain notifications --------------------------------------------------

async def notify_join_request(session: AsyncSession, activity: Activity, requester: User) -> None:
    await notify_users(
        session,
        [activity.creator_id],
        "New request to join",
        f"{requester.display_name or 'Someone'} wants to join “{activity.title}”",
        {"type": "join_request", "activity_id": str(activity.id)},
    )


async def notify_approval(session: AsyncSession, activity: Activity, joiner_id: uuid.UUID) -> None:
    await notify_users(
        session,
        [joiner_id],
        "You're in! 🎉",
        f"You were approved for “{activity.title}”",
        {"type": "approved", "activity_id": str(activity.id)},
    )


async def notify_new_message(
    session: AsyncSession,
    activity: Activity,
    author: User,
    message_text: str,
    recipient_ids: Iterable[uuid.UUID],
) -> None:
    body = f"{author.display_name or 'Someone'}: {message_text}"
    await notify_users(
        session,
        recipient_ids,
        activity.title,
        body[:140],
        {"type": "message", "activity_id": str(activity.id)},
    )


async def notify_unlock(
    session: AsyncSession, activity: Activity, recipient_ids: Iterable[uuid.UUID]
) -> None:
    await notify_users(
        session,
        recipient_ids,
        "Your photos are ready 📸",
        f"The shots from “{activity.title}” have developed.",
        {"type": "unlock", "activity_id": str(activity.id)},
    )
