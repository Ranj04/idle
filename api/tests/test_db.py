import asyncio

import pytest
from sqlalchemy.exc import InterfaceError, OperationalError

from app.check_db import run_check


def test_postgis_distance_query_is_sane():
    """Insert campus+user+activity and confirm a PostGIS distance query is sane.

    Skips (rather than fails) when no database is reachable, so the suite can
    run in environments without infra.
    """
    try:
        result = asyncio.run(run_check())
    except (OperationalError, InterfaceError, ConnectionError, OSError):
        pytest.skip("database not reachable")

    assert result["campus_id"] is not None
    assert result["user_id"] is not None
    assert result["activity_id"] is not None
    # ~600 m between the two seeded points; assert a sane geodesic range.
    assert 0 < result["distance_m"] < 5000
