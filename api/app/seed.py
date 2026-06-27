"""Idempotent dev seed: one live campus (SFSU) + a small interest list.

Run with:  python -m app.seed
"""

import asyncio

from geoalchemy2.elements import WKTElement
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db import SessionLocal
from app.models import Campus, Interest

# SF State University, roughly campus centre (lon, lat).
SFSU_LON, SFSU_LAT = -122.4799, 37.7241

INTERESTS = [
    "Coffee",
    "Study groups",
    "Basketball",
    "Hiking",
    "Photography",
    "Live music",
    "Food trucks",
    "Board games",
    "Art",
    "Yoga",
    "Running",
    "Movies",
]


async def seed() -> None:
    async with SessionLocal() as session:
        # Campus (idempotent: keyed on the sfsu.edu domain).
        existing = await session.scalar(
            select(Campus).where(Campus.email_domains.contains(["sfsu.edu"]))
        )
        if existing is None:
            session.add(
                Campus(
                    name="San Francisco State University",
                    email_domains=["sfsu.edu"],
                    geo_center=WKTElement(f"POINT({SFSU_LON} {SFSU_LAT})", srid=4326),
                    is_live=True,
                )
            )
            print("seeded campus: San Francisco State University (sfsu.edu)")
        else:
            print("campus already present, skipping")

        # Interests (idempotent via ON CONFLICT DO NOTHING on the unique label).
        stmt = (
            pg_insert(Interest)
            .values([{"label": label} for label in INTERESTS])
            .on_conflict_do_nothing(index_elements=["label"])
        )
        await session.execute(stmt)
        await session.commit()

        total = await session.scalar(select(func.count()).select_from(Interest))
        print(f"interests ensured: {total} total in db ({len(INTERESTS)} in seed list)")


if __name__ == "__main__":
    asyncio.run(seed())
