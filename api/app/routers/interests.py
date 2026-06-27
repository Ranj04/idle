from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Interest, User
from app.schemas import InterestOut
from app.security import get_current_user

router = APIRouter(tags=["interests"])


@router.get("/interests", response_model=list[InterestOut])
async def list_interests(
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[InterestOut]:
    """The interest catalog, used during onboarding to pick interests."""
    rows = (await session.scalars(select(Interest).order_by(Interest.label))).all()
    return [InterestOut(id=i.id, label=i.label) for i in rows]
