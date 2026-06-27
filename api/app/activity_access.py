"""Shared activity access helpers used by the activity, participation, and
message routers. Keeps campus scoping and capacity logic in one place.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import ParticipantState
from app.models import Activity, ActivityParticipant, User
from app.schemas import ActivityDetailOut, CreatorOut, ParticipantOut

# Participant states that count as "in" the activity (occupy a spot, can chat).
GOING_STATES = (ParticipantState.approved, ParticipantState.attended)


async def get_scoped_activity(
    session: AsyncSession, activity_id: uuid.UUID, campus_id: uuid.UUID
) -> Activity | None:
    """Fetch an activity only if it belongs to the caller's campus."""
    act = await session.get(Activity, activity_id)
    if act is None or act.campus_id != campus_id:
        return None
    return act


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
