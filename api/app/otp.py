"""One-time passcode issuance/verification and a small Redis rate limiter.

Codes live in Redis with a TTL. Wrong verify attempts are counted per email,
not per code, so requesting a fresh code doesn't reset the guess budget.
Delivery goes through the `app.mailer` seam: in dev the console backend logs
the code; outside dev a real provider must be configured or delivery fails.
"""

import logging
import secrets

from redis.asyncio import Redis

from app.config import settings
from app.mailer import EmailSender

logger = logging.getLogger("idle.otp")


def _code_key(email: str) -> str:
    return f"otp:code:{email.lower()}"


def _attempts_key(email: str) -> str:
    return f"otp:attempts:{email.lower()}"


async def rate_limit_ok(redis: Redis, key: str, limit: int, window_seconds: int) -> bool:
    """Fixed-window limiter: returns False once `limit` is exceeded in the window."""
    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, window_seconds)
    return count <= limit


async def issue_code(redis: Redis, email: str) -> str:
    """Generate, store (with TTL), and return a fresh 6-digit code.

    The wrong-attempt counter is deliberately left alone: it only resets on a
    successful verify or when it expires, so reissuing can't buy more guesses.
    """
    code = f"{secrets.randbelow(1_000_000):06d}"
    await redis.set(_code_key(email), code, ex=settings.otp_ttl_seconds)
    return code


async def get_stored_code(redis: Redis, email: str) -> str | None:
    """Read the current code (used by tests; never exposed via the API)."""
    return await redis.get(_code_key(email))


async def verify_code(redis: Redis, email: str, code: str) -> bool:
    """Check a submitted code. Consumes it on success; caps wrong attempts."""
    stored = await redis.get(_code_key(email))
    if stored is None:
        return False

    attempts = await redis.incr(_attempts_key(email))
    if attempts == 1:
        # Fixed window from the first wrong guess, so extra guesses can't extend
        # a lockout indefinitely.
        await redis.expire(_attempts_key(email), settings.otp_ttl_seconds)
    if attempts > settings.otp_max_verify_attempts:
        # Too many wrong tries: burn the code.
        await redis.delete(_code_key(email))
        return False

    if secrets.compare_digest(stored, code):
        await redis.delete(_code_key(email))
        await redis.delete(_attempts_key(email))
        return True
    return False


async def deliver_code(sender: EmailSender, email: str, code: str) -> None:
    """Email the code. The code itself is never logged here."""
    minutes = max(settings.otp_ttl_seconds // 60, 1)
    await sender.send(
        to=email,
        subject="Your idle sign-in code",
        body=f"Your idle sign-in code is {code}. It expires in {minutes} minutes.",
    )
    logger.info("otp.delivered to=%s", email)
