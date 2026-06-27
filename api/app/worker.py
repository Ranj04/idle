"""Background worker: drains due photo-unlock jobs on an interval.

Run with:  python -m app.worker
"""

import asyncio
import logging

from app.scheduler import process_due_unlocks

logger = logging.getLogger("idle.worker")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

POLL_SECONDS = 5


async def _loop() -> None:
    logger.info("unlock worker started (poll every %ds)", POLL_SECONDS)
    while True:
        try:
            count = await process_due_unlocks()
            if count:
                logger.info("processed %d unlock job(s)", count)
        except Exception:  # keep the worker alive across transient errors
            logger.exception("unlock worker error")
        await asyncio.sleep(POLL_SECONDS)


if __name__ == "__main__":
    asyncio.run(_loop())
