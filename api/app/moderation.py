"""Content-moderation seam, applied at the write path for messages and photos.

`ModerationProvider` is the interface every provider implements. The only
built-in backend is `allow_all`, a stub that passes everything (and logs the
call); it is allowed in dev only. Outside dev, register a real provider with
`register_backend` and select it with `MODERATION_BACKEND`. Until then the
write paths fail closed with 503 instead of publishing unmoderated content.

Callers use the module-level `moderate_text` / `moderate_image` functions.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from fastapi import HTTPException, status

from app.config import settings

logger = logging.getLogger("idle.moderation")


@dataclass
class ModerationResult:
    allowed: bool
    reason: str | None = None


class ModerationUnavailable(HTTPException):
    """No usable moderation backend for this environment (fails closed: 503)."""

    def __init__(self, reason: str) -> None:
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="content moderation is not configured",
        )
        self.reason = reason


class ModerationProvider(Protocol):
    async def check_text(self, text: str) -> ModerationResult: ...

    async def check_image(self, storage_key: str) -> ModerationResult: ...


class AllowAllModerator:
    """Dev-only stub: passes everything."""

    async def check_text(self, text: str) -> ModerationResult:
        logger.info("moderation.text (stub pass) len=%d", len(text))
        return ModerationResult(allowed=True)

    async def check_image(self, storage_key: str) -> ModerationResult:
        logger.info("moderation.image (stub pass) key=%s", storage_key)
        return ModerationResult(allowed=True)


_BACKENDS: dict[str, Callable[[], ModerationProvider]] = {"allow_all": AllowAllModerator}
_DEV_ONLY_BACKENDS = frozenset({"allow_all"})


def register_backend(name: str, factory: Callable[[], ModerationProvider]) -> None:
    """Make a provider selectable via MODERATION_BACKEND=<name>."""
    _BACKENDS[name] = factory


def get_moderator() -> ModerationProvider:
    """Return the configured provider, refusing dev-only backends outside dev."""
    name = settings.moderation_backend.strip().lower()
    if name in _DEV_ONLY_BACKENDS and not settings.is_dev:
        reason = (
            f"MODERATION_BACKEND={name!r} is dev-only "
            f"(ENVIRONMENT={settings.environment!r})"
        )
        logger.error("moderation refused: %s", reason)
        raise ModerationUnavailable(reason)
    factory = _BACKENDS.get(name)
    if factory is None:
        logger.error("moderation refused: unknown MODERATION_BACKEND %r", name)
        raise ModerationUnavailable(f"unknown MODERATION_BACKEND {name!r}")
    return factory()


async def moderate_text(text: str) -> ModerationResult:
    return await get_moderator().check_text(text)


async def moderate_image(storage_key: str) -> ModerationResult:
    return await get_moderator().check_image(storage_key)
