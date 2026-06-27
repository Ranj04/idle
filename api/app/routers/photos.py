import mimetypes
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.activity_access import get_scoped_activity, is_thread_member
from app.blocks import blocked_user_ids
from app.config import settings
from app.db import get_session
from app.enums import ActivityStatus, PhotoStatus, PhotoVisibility
from app.models import Activity, Photo, User
from app.moderation import moderate_image
from app.schemas import MemoryOut, PhotoOut, PhotoVisibilityIn
from app.security import get_current_user
from app.storage import presigned_get_url, put_object

router = APIRouter(tags=["photos"])

# Visibilities that mean "shared beyond the owner".
_SHARED = (PhotoVisibility.profile, PhotoVisibility.campus)


def _signed_url(key: str) -> str:
    return presigned_get_url(key, settings.photo_url_ttl_seconds)


async def _photo_out(photo: Photo, now: datetime, *, with_url: bool) -> PhotoOut:
    locked = now < photo.unlocks_at
    url = None
    if with_url and not locked:
        url = await run_in_threadpool(_signed_url, photo.storage_key)
    return PhotoOut(
        id=photo.id,
        activity_id=photo.activity_id,
        user_id=photo.user_id,
        captured_at=photo.captured_at,
        unlocks_at=photo.unlocks_at,
        visibility=photo.visibility,
        locked=locked,
        url=url,
    )


@router.post(
    "/activities/{activity_id}/photos",
    status_code=status.HTTP_201_CREATED,
    response_model=PhotoOut,
)
async def upload_photo(
    activity_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PhotoOut:
    act = await get_scoped_activity(session, activity_id, user.campus_id)
    if act is None:
        raise HTTPException(status_code=404, detail="activity not found")
    if not await is_thread_member(session, act.id, user.id):
        raise HTTPException(status_code=403, detail="only participants can add photos")
    if act.status == ActivityStatus.cancelled:
        raise HTTPException(status_code=400, detail="activity is cancelled")

    content_type = file.content_type or "application/octet-stream"
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="only image uploads are allowed")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="empty upload")
    if len(data) > settings.max_photo_bytes:
        raise HTTPException(status_code=413, detail="image too large")

    photo_id = uuid.uuid4()
    ext = mimetypes.guess_extension(content_type) or ".bin"
    key = f"activities/{activity_id}/{photo_id}{ext}"
    await run_in_threadpool(put_object, key, data, content_type)

    now = datetime.now(UTC)
    photo = Photo(
        id=photo_id,
        activity_id=act.id,
        user_id=user.id,
        storage_key=key,
        captured_at=now,
        unlocks_at=act.ends_at,  # locked until the activity ends
        visibility=PhotoVisibility.private,
        status=PhotoStatus.locked,
    )
    session.add(photo)
    await session.commit()
    await session.refresh(photo)
    # Freshly uploaded => unlocks_at is in the future => locked, no URL.
    return await _photo_out(photo, now, with_url=False)


@router.get("/activities/{activity_id}/photos", response_model=list[PhotoOut])
async def list_photos(
    activity_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[PhotoOut]:
    act = await get_scoped_activity(session, activity_id, user.campus_id)
    if act is None:
        raise HTTPException(status_code=404, detail="activity not found")
    if not await is_thread_member(session, act.id, user.id):
        raise HTTPException(status_code=403, detail="only participants can view photos")

    now = datetime.now(UTC)
    blocked = await blocked_user_ids(session, user.id)
    photos = (
        await session.scalars(
            select(Photo)
            .where(Photo.activity_id == act.id, Photo.status != PhotoStatus.removed)
            .order_by(Photo.captured_at)
        )
    ).all()

    out: list[PhotoOut] = []
    for photo in photos:
        # Hide photos from blocked users (both directions).
        if photo.user_id in blocked:
            continue
        # Others only ever see shared photos; the owner sees their own.
        if photo.user_id != user.id and photo.visibility not in _SHARED:
            continue
        # Server-side unlock gate: a usable URL is issued only past unlocks_at.
        out.append(await _photo_out(photo, now, with_url=True))
    return out


@router.patch("/photos/{photo_id}", response_model=PhotoOut)
async def set_photo_visibility(
    photo_id: uuid.UUID,
    body: PhotoVisibilityIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PhotoOut:
    photo = await session.get(Photo, photo_id)
    if photo is not None:
        act = await session.get(Activity, photo.activity_id)
    if photo is None or act.campus_id != user.campus_id:
        raise HTTPException(status_code=404, detail="photo not found")
    if photo.user_id != user.id:
        raise HTTPException(status_code=403, detail="only the owner can change visibility")
    if photo.status == PhotoStatus.removed:
        raise HTTPException(status_code=404, detail="photo not found")

    # Moderate when sharing beyond the owner.
    if body.visibility in _SHARED:
        result = await moderate_image(photo.storage_key)
        if not result.allowed:
            photo.status = PhotoStatus.removed
            await session.commit()
            raise HTTPException(status_code=422, detail="photo blocked by moderation")

    photo.visibility = body.visibility
    await session.commit()
    await session.refresh(photo)
    return await _photo_out(photo, datetime.now(UTC), with_url=True)


@router.get("/me/memories", response_model=list[MemoryOut])
async def my_memories(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[MemoryOut]:
    now = datetime.now(UTC)
    rows = (
        await session.execute(
            select(Photo, Activity.title)
            .join(Activity, Activity.id == Photo.activity_id)
            .where(
                Photo.user_id == user.id,
                Photo.status != PhotoStatus.removed,
                Photo.unlocks_at <= now,  # unlocked only
            )
            .order_by(Photo.captured_at.desc())
        )
    ).all()

    memories: list[MemoryOut] = []
    for photo, title in rows:
        url = await run_in_threadpool(_signed_url, photo.storage_key)
        memories.append(
            MemoryOut(
                id=photo.id,
                activity_id=photo.activity_id,
                activity_title=title,
                captured_at=photo.captured_at,
                unlocks_at=photo.unlocks_at,
                visibility=photo.visibility,
                url=url,
            )
        )
    return memories
