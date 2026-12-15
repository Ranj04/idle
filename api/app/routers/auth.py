import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_session
from app.mailer import EmailNotConfigured, get_email_sender
from app.models import Campus, User
from app.otp import deliver_code, issue_code, rate_limit_ok, verify_code
from app.redis_client import get_redis
from app.schemas import DetailOut, RequestOtpIn, TokenOut, VerifyOtpIn
from app.security import create_access_token

logger = logging.getLogger("idle.auth")

router = APIRouter(prefix="/auth", tags=["auth"])


def _domain_of(email: str) -> str:
    return email.split("@")[-1].lower()


async def _live_campus_for_email(session: AsyncSession, email: str) -> Campus | None:
    """Return the live campus that owns this email's domain, or None."""
    return await session.scalar(
        select(Campus).where(
            Campus.email_domains.contains([_domain_of(email)]),
            Campus.is_live.is_(True),
        )
    )


@router.post("/request-otp", response_model=DetailOut)
async def request_otp(
    body: RequestOtpIn,
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(get_redis),
) -> DetailOut:
    email = str(body.edu_email)

    try:
        sender = get_email_sender()
    except EmailNotConfigured as exc:
        logger.error("request-otp refused: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="email delivery is not configured",
        ) from exc

    allowed = await rate_limit_ok(
        redis,
        f"otp:rl:{email.lower()}",
        settings.otp_rate_limit,
        settings.otp_rate_window_seconds,
    ) and await rate_limit_ok(
        redis,
        f"otp:rl:day:{email.lower()}",
        settings.otp_daily_limit,
        24 * 60 * 60,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="too many code requests; try again later",
        )

    campus = await _live_campus_for_email(session, email)
    if campus is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="email domain is not recognized for any campus",
        )

    code = await issue_code(redis, email)
    await deliver_code(sender, email, code)
    return DetailOut(detail="verification code sent")


@router.post("/verify-otp", response_model=TokenOut)
async def verify_otp(
    body: VerifyOtpIn,
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(get_redis),
) -> TokenOut:
    email = str(body.edu_email)

    campus = await _live_campus_for_email(session, email)
    if campus is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="email domain is not recognized for any campus",
        )

    if not await verify_code(redis, email, body.code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid or expired code",
        )

    user = await session.scalar(select(User).where(User.edu_email == email))
    if user is None:
        user = User(edu_email=email, campus_id=campus.id, email_verified_at=datetime.now(UTC))
        session.add(user)
    elif user.email_verified_at is None:
        user.email_verified_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(user)

    return TokenOut(access_token=create_access_token(user.id, user.campus_id))
