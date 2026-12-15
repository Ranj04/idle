import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from geoalchemy2.elements import WKTElement
from redis.asyncio import Redis
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.activity_access import GOING_STATES, build_detail, get_visible_activity, going_count
from app.blocks import blocked_user_ids
from app.db import get_session
from app.enums import (
    ActivityCategory,
    ActivityStatus,
    ActivityVisibility,
    ParticipantState,
    WindowType,
)
from app.friends import mutual_friend_ids
from app.models import Activity, ActivityParticipant, Campus, Interest, Photo, User, UserInterest
from app.ranking import score_card
from app.redis_client import get_redis
from app.scheduler import schedule_unlock, unschedule_unlock
from app.schemas import (
    ActivityCreateIn,
    ActivityDetailOut,
    ActivityUpdateIn,
    FeedCardOut,
)
from app.security import get_current_user

router = APIRouter(prefix="/activities", tags=["activities"])


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _point(lat: float | None, lon: float | None) -> WKTElement | None:
    if lat is None or lon is None:
        return None
    return WKTElement(f"POINT({lon} {lat})", srid=4326)


def _interest_match(category_value: str, labels: set[str]) -> bool:
    cat = category_value.lower()
    return any(cat in label or label in cat for label in labels)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ActivityDetailOut)
async def create_activity(
    body: ActivityCreateIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(get_redis),
) -> ActivityDetailOut:
    if _aware(body.ends_at) <= datetime.now(UTC):
        raise HTTPException(status_code=400, detail="ends_at must be in the future")

    act = Activity(
        creator_id=user.id,
        campus_id=user.campus_id,  # campus is server-derived, never from the client
        title=body.title,
        category=body.category,
        description=body.description,
        place_label=body.place_label,
        geo=_point(body.lat, body.lon),
        starts_at=_aware(body.starts_at),
        ends_at=_aware(body.ends_at),
        window_type=body.window_type,
        max_participants=body.max_participants,
        visibility=body.visibility,
    )
    session.add(act)
    await session.flush()
    # The host is a participant of their own activity.
    session.add(
        ActivityParticipant(
            activity_id=act.id, user_id=user.id, state=ParticipantState.approved
        )
    )
    await session.commit()
    await session.refresh(act)
    # Schedule the photo-unlock reveal for when the activity ends.
    await schedule_unlock(redis, act.id, act.ends_at)
    return await build_detail(session, act, user)


@router.get("", response_model=list[FeedCardOut])
async def feed(
    when: WindowType | None = None,
    category: ActivityCategory | None = None,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[FeedCardOut]:
    now = datetime.now(UTC)

    labels = {
        label.lower()
        for label in (
            await session.scalars(
                select(Interest.label)
                .join(UserInterest, UserInterest.interest_id == Interest.id)
                .where(UserInterest.user_id == user.id)
            )
        ).all()
    }

    creator = aliased(User)
    going = (
        select(func.count())
        .select_from(ActivityParticipant)
        .where(
            ActivityParticipant.activity_id == Activity.id,
            ActivityParticipant.state.in_(GOING_STATES),
        )
        .correlate(Activity)
        .scalar_subquery()
    )
    distance = func.ST_Distance(Activity.geo, Campus.geo_center)

    stmt = (
        select(
            Activity,
            going.label("going"),
            distance.label("distance"),
            creator.display_name.label("creator_name"),
            creator.reputation_score.label("rep"),
        )
        .join(Campus, Campus.id == Activity.campus_id)
        .join(creator, creator.id == Activity.creator_id)
        .where(
            Activity.campus_id == user.campus_id,  # absolute campus scoping
            Activity.status != ActivityStatus.cancelled,
            Activity.ends_at > now,  # excludes past activities
        )
    )
    if when is not None:
        stmt = stmt.where(Activity.window_type == when)
    if category is not None:
        stmt = stmt.where(Activity.category == category)

    mutual_ids = await mutual_friend_ids(session, user.id)
    stmt = stmt.where(
        or_(
            Activity.visibility == ActivityVisibility.campus,
            Activity.creator_id == user.id,
            Activity.creator_id.in_(mutual_ids),
        )
    )

    # Hide activities hosted by anyone in a block relationship (either direction).
    blocked = await blocked_user_ids(session, user.id)
    if blocked:
        stmt = stmt.where(Activity.creator_id.notin_(blocked))

    cards: list[tuple[float, datetime, FeedCardOut]] = []
    for act, going_total, distance_m, creator_name, rep in (await session.execute(stmt)).all():
        spots_left = max(act.max_participants - going_total, 0)
        ranked = score_card(
            created_at=act.created_at,
            now=now,
            distance_m=float(distance_m) if distance_m is not None else None,
            interest_match=_interest_match(act.category.value, labels),
            spots_left=spots_left,
            max_participants=act.max_participants,
            reputation=float(rep or 0),
            window_type=act.window_type.value,
            starts_at=act.starts_at,
        )
        cards.append(
            (
                ranked.score,
                act.ends_at,
                FeedCardOut(
                    id=act.id,
                    title=act.title,
                    category=act.category,
                    place_label=act.place_label,
                    starts_at=act.starts_at,
                    ends_at=act.ends_at,
                    window_type=act.window_type,
                    status=act.status.value,
                    going_count=going_total,
                    max_participants=act.max_participants,
                    spots_left=spots_left,
                    creator_display_name=creator_name,
                    reasons=ranked.reasons,
                    score=ranked.score,
                ),
            )
        )

    # Highest score first; tie-break on the soonest-ending activity.
    cards.sort(key=lambda c: (-c[0], c[1]))
    return [card for _, _, card in cards]


@router.get("/{activity_id}", response_model=ActivityDetailOut)
async def get_activity(
    activity_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ActivityDetailOut:
    act = await get_visible_activity(session, activity_id, user)
    if act is None:
        raise HTTPException(status_code=404, detail="activity not found")
    return await build_detail(session, act, user)


@router.patch("/{activity_id}", response_model=ActivityDetailOut)
async def update_activity(
    activity_id: uuid.UUID,
    body: ActivityUpdateIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(get_redis),
) -> ActivityDetailOut:
    act = await get_visible_activity(
        session, activity_id, user, for_update=True  # serialize with approvals
    )
    if act is None:
        raise HTTPException(status_code=404, detail="activity not found")
    if act.creator_id != user.id:
        raise HTTPException(status_code=403, detail="only the host can edit this activity")

    if (body.lat is None) != (body.lon is None):
        raise HTTPException(status_code=400, detail="lat and lon must be provided together")

    if body.title is not None:
        act.title = body.title
    if body.description is not None:
        act.description = body.description
    if body.place_label is not None:
        act.place_label = body.place_label
    if body.window_type is not None:
        act.window_type = body.window_type
    if body.max_participants is not None:
        if body.max_participants < await going_count(session, act.id):
            raise HTTPException(
                status_code=400,
                detail="max_participants cannot be below the current going count",
            )
        act.max_participants = body.max_participants
    if body.visibility is not None:
        act.visibility = body.visibility
    if body.starts_at is not None:
        act.starts_at = _aware(body.starts_at)
    if body.ends_at is not None:
        act.ends_at = _aware(body.ends_at)
        await session.execute(
            update(Photo).where(Photo.activity_id == act.id).values(unlocks_at=act.ends_at)
        )
    if body.lat is not None and body.lon is not None:
        act.geo = _point(body.lat, body.lon)
    if body.cancel:
        act.status = ActivityStatus.cancelled

    if act.starts_at is not None and act.starts_at >= act.ends_at:
        raise HTTPException(status_code=400, detail="starts_at must be before ends_at")

    await session.commit()
    await session.refresh(act)
    # Keep the unlock job in sync with the (possibly edited / cancelled) activity.
    if act.status == ActivityStatus.cancelled:
        await unschedule_unlock(redis, act.id)
    elif body.ends_at is not None:
        await schedule_unlock(redis, act.id, act.ends_at)
    return await build_detail(session, act, user)
