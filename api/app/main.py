import logging
import sys

from fastapi import FastAPI

from app.config import settings
from app.routers import (
    activities,
    auth,
    friends,
    interests,
    me,
    messages,
    participation,
    photos,
    safety,
)

# Ensure app INFO logs (e.g. the dev OTP code) reach the console.
_idle_logger = logging.getLogger("idle")
if not _idle_logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    _idle_logger.addHandler(_handler)
    _idle_logger.setLevel(logging.INFO)

app = FastAPI(title=settings.app_name)
app.include_router(auth.router)
app.include_router(me.router)
app.include_router(friends.router)
app.include_router(interests.router)
app.include_router(activities.router)
app.include_router(participation.router)
app.include_router(messages.router)
app.include_router(photos.router)
app.include_router(safety.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
