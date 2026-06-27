import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_session
from app.enums import ReportState, ReportTargetType
from app.models import Activity, Block, Message, Photo, Report, User
from app.otp import rate_limit_ok
from app.redis_client import get_redis
from app.schemas import BlockedUserOut, BlockIn, DetailOut, ReportIn, ReportOut
from app.security import get_current_user

router = APIRouter(tags=["safety"])


@router.get("/blocks", response_model=list[BlockedUserOut])
async def list_blocks(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[BlockedUserOut]:
    rows = (
        await session.execute(
            select(User.id, User.display_name)
            .join(Block, Block.blocked_id == User.id)
            .where(Block.blocker_id == user.id)
        )
    ).all()
    return [BlockedUserOut(user_id=uid, display_name=name) for uid, name in rows]


@router.post("/blocks", status_code=status.HTTP_201_CREATED, response_model=DetailOut)
async def create_block(
    body: BlockIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> DetailOut:
    if body.blocked_id == user.id:
        raise HTTPException(status_code=400, detail="you can't block yourself")
    if await session.get(User, body.blocked_id) is None:
        raise HTTPException(status_code=404, detail="user not found")

    existing = await session.get(
        Block, {"blocker_id": user.id, "blocked_id": body.blocked_id}
    )
    if existing is None:
        session.add(Block(blocker_id=user.id, blocked_id=body.blocked_id))
        await session.commit()
    return DetailOut(detail="blocked")


@router.delete("/blocks/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_block(
    user_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    existing = await session.get(Block, {"blocker_id": user.id, "blocked_id": user_id})
    if existing is not None:
        await session.delete(existing)
        await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _validate_target(
    session: AsyncSession,
    target_type: ReportTargetType,
    target_id: uuid.UUID,
    campus_id: uuid.UUID,
) -> None:
    """Ensure the report target exists and is within the reporter's campus."""
    ok = False
    if target_type == ReportTargetType.user:
        obj = await session.get(User, target_id)
        ok = obj is not None and obj.campus_id == campus_id
    elif target_type == ReportTargetType.activity:
        obj = await session.get(Activity, target_id)
        ok = obj is not None and obj.campus_id == campus_id
    elif target_type == ReportTargetType.message:
        msg = await session.get(Message, target_id)
        if msg is not None:
            act = await session.get(Activity, msg.activity_id)
            ok = act is not None and act.campus_id == campus_id
    elif target_type == ReportTargetType.photo:
        photo = await session.get(Photo, target_id)
        if photo is not None:
            act = await session.get(Activity, photo.activity_id)
            ok = act is not None and act.campus_id == campus_id

    if not ok:
        raise HTTPException(status_code=404, detail="report target not found")


@router.post("/reports", status_code=status.HTTP_201_CREATED, response_model=ReportOut)
async def create_report(
    body: ReportIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(get_redis),
) -> ReportOut:
    allowed = await rate_limit_ok(
        redis,
        f"report:rl:{user.id}",
        settings.report_rate_limit,
        settings.report_rate_window_seconds,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="too many reports"
        )

    await _validate_target(session, body.target_type, body.target_id, user.campus_id)

    report = Report(
        reporter_id=user.id,
        target_type=body.target_type,
        target_id=body.target_id,
        reason=body.reason,
        detail=body.detail,
        state=ReportState.open,  # queued for review
    )
    session.add(report)
    await session.commit()
    await session.refresh(report)
    return ReportOut(id=report.id, state=report.state.value)
