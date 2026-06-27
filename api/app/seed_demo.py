"""Realistic single-campus demo seed, so a fresh install's feed feels alive.

Idempotent: re-running is a no-op once the demo users exist.

Run with:  python -m app.seed_demo
"""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

from geoalchemy2.elements import WKTElement
from sqlalchemy import select

from app.db import SessionLocal
from app.enums import ActivityCategory, ActivityStatus, ParticipantState, WindowType
from app.models import (
    Activity,
    ActivityParticipant,
    Campus,
    Interest,
    Message,
    User,
    UserInterest,
)
from app.seed import seed as seed_base

SFSU_LON, SFSU_LAT = -122.4799, 37.7241

# (name, email, [interest labels])
DEMO_USERS = [
    ("Ava", "ava@sfsu.edu", ["Coffee", "Photography", "Live music"]),
    ("Mateo", "mateo@sfsu.edu", ["Basketball", "Running", "Food trucks"]),
    ("Priya", "priya@sfsu.edu", ["Study groups", "Yoga", "Art"]),
    ("Jordan", "jordan@sfsu.edu", ["Board games", "Movies", "Coffee"]),
    ("Lena", "lena@sfsu.edu", ["Hiking", "Photography", "Yoga"]),
    ("Sam", "sam.demo@sfsu.edu", ["Coffee", "Food trucks", "Live music"]),
]

# (host, title, category, place, window, hours_to_end, cap, [member names], [(author, body)])
DEMO_ACTIVITIES = [
    ("Ava", "Sunrise coffee + sketching", ActivityCategory.coffee, "Quad lawn",
     WindowType.today, 3, 5, ["Jordan", "Lena"],
     [("Ava", "bringing extra pens!"), ("Jordan", "see you there ☕️")]),
    ("Mateo", "Pickup basketball", ActivityCategory.sports, "Mashouf courts",
     WindowType.today, 5, 8, ["Priya"], [("Mateo", "first to 21")]),
    ("Priya", "Finals study grind", ActivityCategory.study, "Library 4th floor",
     WindowType.this_week, 28, 6, ["Ava", "Lena", "Jordan"], []),
    ("Jordan", "Board game night", ActivityCategory.games, "Cesar Chavez lounge",
     WindowType.this_week, 30, 4, ["Mateo"], [("Jordan", "Catan or Codenames?")]),
    ("Lena", "Lands End sunset hike", ActivityCategory.outdoors, "Lands End trailhead",
     WindowType.scheduled, 50, 6, ["Ava"], []),
    ("Ava", "Open mic warm-up", ActivityCategory.music, "Knuth Hall",
     WindowType.this_week, 26, 10, [], []),
    ("Mateo", "Food truck crawl", ActivityCategory.food, "19th & Holloway",
     WindowType.today, 6, 3, ["Priya", "Jordan"], []),  # host + 2 = full
    ("Lena", "Morning yoga flow", ActivityCategory.wellness, "Gym studio B",
     WindowType.this_week, 22, 5, [], []),
]


async def seed_demo() -> None:
    await seed_base()  # campus + interests

    async with SessionLocal() as session:
        if await session.scalar(select(User).where(User.edu_email == "ava@sfsu.edu")):
            print("demo data already present, skipping")
            return

        campus = await session.scalar(
            select(Campus).where(Campus.email_domains.contains(["sfsu.edu"]))
        )
        interest_by_label = {
            i.label: i.id for i in (await session.scalars(select(Interest))).all()
        }
        now = datetime.now(UTC)

        users: dict[str, User] = {}
        for name, email, interests in DEMO_USERS:
            user = User(
                id=uuid.uuid4(),
                edu_email=email,
                email_verified_at=now,
                display_name=name,
                campus_id=campus.id,
            )
            session.add(user)
            await session.flush()
            for label in interests:
                if label in interest_by_label:
                    session.add(
                        UserInterest(user_id=user.id, interest_id=interest_by_label[label])
                    )
            users[name] = user

        for idx, (host, title, cat, place, window, hours, cap, members, msgs) in enumerate(
            DEMO_ACTIVITIES
        ):
            host_user = users[host]
            ends_at = now + timedelta(hours=hours)
            lon = SFSU_LON + (idx % 4) * 0.0012
            lat = SFSU_LAT + (idx % 3) * 0.0010
            activity = Activity(
                id=uuid.uuid4(),
                creator_id=host_user.id,
                campus_id=campus.id,
                title=title,
                category=cat,
                place_label=place,
                geo=WKTElement(f"POINT({lon} {lat})", srid=4326),
                starts_at=now + timedelta(hours=max(hours - 1, 0)),
                ends_at=ends_at,
                window_type=window,
                max_participants=cap,
            )
            session.add(activity)
            await session.flush()
            # Host + approved members.
            session.add(
                ActivityParticipant(
                    activity_id=activity.id,
                    user_id=host_user.id,
                    state=ParticipantState.approved,
                )
            )
            for member in members:
                session.add(
                    ActivityParticipant(
                        activity_id=activity.id,
                        user_id=users[member].id,
                        state=ParticipantState.approved,
                    )
                )
            if len(members) + 1 >= cap:
                activity.status = ActivityStatus.full
            for author, body in msgs:
                session.add(
                    Message(activity_id=activity.id, user_id=users[author].id, body=body)
                )

        await session.commit()
        print(f"seeded {len(DEMO_USERS)} users and {len(DEMO_ACTIVITIES)} activities")


if __name__ == "__main__":
    asyncio.run(seed_demo())
