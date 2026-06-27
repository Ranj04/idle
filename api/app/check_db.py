"""Phase 1 verification: insert a campus + user + activity, run a PostGIS
distance query, then roll back (nothing is persisted).

Run with:  python -m app.check_db
"""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

from geoalchemy2.elements import WKTElement
from sqlalchemy import func, select

from app.db import SessionLocal
from app.enums import ActivityCategory, WindowType
from app.models import Activity, Campus, User

# Two nearby points near SF State; expected distance is a few hundred metres.
CAMPUS_POINT = "POINT(-122.4799 37.7241)"
ACTIVITY_POINT = "POINT(-122.4750 37.7280)"


async def run_check() -> dict:
    """Insert campus/user/activity, measure ST_Distance, then roll back.

    Returns the created ids and the geodesic distance in metres.
    """
    async with SessionLocal() as session:
        try:
            campus = Campus(
                name="Verification University",
                email_domains=["verify.edu"],
                geo_center=WKTElement(CAMPUS_POINT, srid=4326),
                is_live=True,
            )
            session.add(campus)
            await session.flush()

            user = User(
                edu_email=f"check-{uuid.uuid4().hex[:8]}@verify.edu",
                campus_id=campus.id,
            )
            session.add(user)
            await session.flush()

            activity = Activity(
                creator_id=user.id,
                campus_id=campus.id,
                title="Coffee run",
                category=ActivityCategory.coffee,
                place_label="Café near the quad",
                geo=WKTElement(ACTIVITY_POINT, srid=4326),
                ends_at=datetime.now(UTC) + timedelta(hours=2),
                window_type=WindowType.today,
                max_participants=5,
            )
            session.add(activity)
            await session.flush()

            distance_m = await session.scalar(
                select(func.ST_Distance(Activity.geo, Campus.geo_center))
                .where(Activity.id == activity.id)
                .where(Campus.id == Activity.campus_id)
            )
            return {
                "campus_id": campus.id,
                "user_id": user.id,
                "activity_id": activity.id,
                "distance_m": float(distance_m),
            }
        finally:
            # Never persist verification data.
            await session.rollback()


async def _main() -> None:
    result = await run_check()
    print(f"inserted campus={result['campus_id']}")
    print(f"inserted user={result['user_id']}")
    print(f"inserted activity={result['activity_id']}")
    print(f"ST_Distance(activity, campus centre) = {result['distance_m']:.1f} m")
    assert 0 < result["distance_m"] < 5000, "distance not in a sane range"
    print("PostGIS distance query returned a sane result; transaction rolled back.")


if __name__ == "__main__":
    asyncio.run(_main())
