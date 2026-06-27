"""Content-moderation seam, applied at the write path for messages and photos.

Dev: a stub that always passes (and logs the call). Prod: wire a real provider
here behind the same `moderate_text` / `moderate_image` interface via env.
"""

import logging
from dataclasses import dataclass

logger = logging.getLogger("idle.moderation")


@dataclass
class ModerationResult:
    allowed: bool
    reason: str | None = None


async def moderate_text(text: str) -> ModerationResult:
    logger.info("moderation.text (stub pass) len=%d", len(text))
    return ModerationResult(allowed=True)


async def moderate_image(storage_key: str) -> ModerationResult:
    logger.info("moderation.image (stub pass) key=%s", storage_key)
    return ModerationResult(allowed=True)
