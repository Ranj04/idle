"""Reputation primitive — computed in a batch on activity completion, never on
the hot path. The score is private: it is surfaced only as `host_reliability`
in feed ranking, never returned as a public per-user rating.

reputation_score in [0, 1] = attended / (attended + no_show) across all of a
user's participations; 0.0 for users with no completed history yet.
"""

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import func, select, update

from app.db import SessionLocal
from app.enums import ActivityStatus, ParticipantState
from app.models import Activity, ActivityParticipant, User

NEUTRAL_SCORE = 0.0

# Activities that are still "live" and thus eligible for completion.
_LIVE_STATES = (ActivityStatus.open, ActivityStatus.full, ActivityStatus.active)


async def _count(session, user_id: uuid.UUID, state: ParticipantState) -> int:
    return await session.scalar(
        select(func.count())
        .select_from(ActivityParticipant)
        .where(ActivityParticipant.user_id == user_id, ActivityParticipant.state == state)
    )


async def _recompute(session, user_ids: Iterable[uuid.UUID]) -> None:
    for user_id in set(user_ids):
        attended = await _count(session, user_id, ParticipantState.attended)
        no_show = await _count(session, user_id, ParticipantState.no_show)
        total = attended + no_show
        score = (attended / total) if total else NEUTRAL_SCORE
        await session.execute(
            update(User).where(User.id == user_id).values(reputation_score=score)
        )


async def complete_activity(
    activity_id: uuid.UUID, no_show_ids: Iterable[uuid.UUID] = ()
) -> bool:
    """Complete one activity: settle attendance and recompute reputations.

    Approved participants become `attended`, except those in `no_show_ids`.
    Returns True if the activity was completed, False if it was skipped.
    """
    no_shows = set(no_show_ids)
    async with SessionLocal() as session:
        act = await session.get(Activity, activity_id)
        if act is None or act.status in (
            ActivityStatus.completed,
            ActivityStatus.cancelled,
        ):
            return False

        participants = (
            await session.scalars(
                select(ActivityParticipant).where(
                    ActivityParticipant.activity_id == act.id,
                    ActivityParticipant.state == ParticipantState.approved,
                )
            )
        ).all()

        affected: list[uuid.UUID] = []
        for part in participants:
            part.state = (
                ParticipantState.no_show
                if part.user_id in no_shows
                else ParticipantState.attended
            )
            affected.append(part.user_id)

        act.status = ActivityStatus.completed
        await session.flush()
        await _recompute(session, affected)
        await session.commit()
        return True


async def run_completion_batch(now: datetime | None = None) -> int:
    """Complete every activity whose end time has passed. Returns the count."""
    now = now or datetime.now(UTC)
    async with SessionLocal() as session:
        ended = (
            await session.scalars(
                select(Activity.id).where(
                    Activity.ends_at <= now,
                    Activity.status.in_(_LIVE_STATES),
                )
            )
        ).all()

    completed = 0
    for activity_id in ended:
        if await complete_activity(activity_id):
            completed += 1
    return completed
