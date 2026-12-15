"""Shared activity access helpers used by activity-scoped routers. Keeps
campus and visibility checks plus capacity logic in one place.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.blocks import blocked_user_ids
from app.enums import ActivityVisibility, ParticipantState
from app.friends import are_mutual_friends
from app.models import Activity, ActivityParticipant, User
from app.schemas import ActivityDetailOut, CreatorOut, ParticipantOut

# Participant states that count as "in" the activity (occupy a spot, can chat).
GOING_STATES = (ParticipantState.approved, ParticipantState.attended)


async def get_visible_activity(
    session: AsyncSession,
    activity_id: uuid.UUID,
    viewer: User,
    *,
    for_update: bool = False,
) -> Activity | None:
    """Fetch an activity only when the viewer may know it exists."""
    stmt = select(Activity).where(Activity.id == activity_id)
    if for_update:
        stmt = stmt.with_for_update()
    act = await session.scalar(stmt)
    if act is None or act.campus_id != viewer.campus_id:
        return None
    if act.visibility != ActivityVisibility.friends or act.creator_id == viewer.id:
        return act
    # Friends-only: hidden from anyone in a block relationship with the host,
    # even if the friendship edges still exist.
    if act.creator_id in await blocked_user_ids(session, viewer.id):
        return None
    if await are_mutual_friends(session, viewer.id, act.creator_id):
        return act
    # Someone the host already let in keeps access to the activity they're part
    # of (thread, photos, leaving) even if the friendship later ends.
    part = await get_participant(session, act.id, viewer.id)
    if part is not None and part.state in GOING_STATES:
        return act
    return None


async def going_count(session: AsyncSession, activity_id: uuid.UUID) -> int:
    return await session.scalar(
        select(func.count())
        .select_from(ActivityParticipant)
        .where(
            ActivityParticipant.activity_id == activity_id,
            ActivityParticipant.state.in_(GOING_STATES),
        )
    )


async def get_participant(
    session: AsyncSession, activity_id: uuid.UUID, user_id: uuid.UUID
) -> ActivityParticipant | None:
    return await session.get(
        ActivityParticipant, {"activity_id": activity_id, "user_id": user_id}
    )


async def is_thread_member(
    session: AsyncSession, activity_id: uuid.UUID, user_id: uuid.UUID
) -> bool:
    """True if the user may read/post in the activity's group thread."""
    part = await get_participant(session, activity_id, user_id)
    return part is not None and part.state in GOING_STATES


async def build_detail(
    session: AsyncSession, act: Activity, viewer: User
) -> ActivityDetailOut:
    """Serialize an activity for `viewer`. Pending requests are creator-only."""
    rows = (
        await session.execute(
            select(ActivityParticipant, User.display_name, User.photo_url)
            .join(User, User.id == ActivityParticipant.user_id)
            .where(ActivityParticipant.activity_id == act.id)
        )
    ).all()

    going: list[ParticipantOut] = []
    pending: list[ParticipantOut] = []
    viewer_state: str | None = None
    for part, display_name, photo_url in rows:
        card = ParticipantOut(
            user_id=part.user_id,
            display_name=display_name,
            photo_url=photo_url,
            state=part.state.value,
        )
        if part.state in GOING_STATES:
            going.append(card)
        elif part.state == ParticipantState.requested:
            pending.append(card)
        if part.user_id == viewer.id:
            viewer_state = part.state.value

    is_creator = viewer.id == act.creator_id
    creator = await session.get(User, act.creator_id)
    return ActivityDetailOut(
        id=act.id,
        title=act.title,
        category=act.category,
        description=act.description,
        place_label=act.place_label,
        starts_at=act.starts_at,
        ends_at=act.ends_at,
        window_type=act.window_type,
        max_participants=act.max_participants,
        visibility=act.visibility,
        status=act.status.value,
        going_count=len(going),
        spots_left=max(act.max_participants - len(going), 0),
        creator=CreatorOut(
            id=creator.id, display_name=creator.display_name, photo_url=creator.photo_url
        ),
        created_at=act.created_at,
        participants=going,
        pending=pending if is_creator else [],
        viewer_state=viewer_state,
    )
