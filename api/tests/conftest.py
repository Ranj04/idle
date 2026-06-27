"""Test harness.

Integration tests run against a dedicated `idle_test` database and Redis db
index 1, so dev data is never touched. Environment is set BEFORE importing the
app so `settings` (and the module-level engine) bind to the test infra.
"""

import asyncio
import os
import uuid

# Must be set before any `app.*` import.
os.environ["DATABASE_URL"] = "postgresql+asyncpg://idle:idle@localhost:5432/idle_test"
os.environ["REDIS_URL"] = "redis://localhost:6379/1"
os.environ["SECRET_KEY"] = "test-secret-test-secret-test-secret-0123"
os.environ["S3_BUCKET"] = "idle-test-photos"
os.environ["IDLE_TEST"] = "1"

import psycopg2  # noqa: E402
import pytest  # noqa: E402
import redis as redispy  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

ADMIN_DSN = dict(host="localhost", port=5432, user="idle", password="idle")
TEST_DB = "idle_test"


def _admin_exec(dbname: str, *statements: str) -> None:
    conn = psycopg2.connect(dbname=dbname, **ADMIN_DSN)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            for stmt in statements:
                cur.execute(stmt)
    finally:
        conn.close()


@pytest.fixture(scope="session", autouse=True)
def _setup_test_db():
    # Recreate a pristine test database and migrate it. Refresh template1's
    # collation first (the PostGIS image ships an older collation version, which
    # otherwise blocks CREATE DATABASE from copying the template).
    _admin_exec(
        "idle",
        "ALTER DATABASE template1 REFRESH COLLATION VERSION",
        f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
        f"WHERE datname='{TEST_DB}' AND pid <> pg_backend_pid()",
        f"DROP DATABASE IF EXISTS {TEST_DB}",
        f"CREATE DATABASE {TEST_DB}",
    )

    from alembic import command
    from alembic.config import Config

    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")

    from app.seed import seed

    asyncio.run(seed())
    yield


@pytest.fixture(autouse=True)
def _clean_state(_setup_test_db):
    # Fresh per-test state: drop user-created rows + test campuses, reset Redis.
    # (TRUNCATE users CASCADE clears activities/participants; the seeded SFSU
    # campus and interests are preserved.)
    _admin_exec(
        TEST_DB,
        "TRUNCATE TABLE users CASCADE",
        "DELETE FROM campuses WHERE 'sfsu.edu' <> ALL(email_domains)",
    )
    redispy.Redis(host="localhost", port=6379, db=1).flushdb()
    yield


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def redis_db():
    return redispy.Redis(host="localhost", port=6379, db=1, decode_responses=True)


@pytest.fixture
def seeded_interest_ids():
    conn = psycopg2.connect(dbname=TEST_DB, **ADMIN_DSN)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM interests ORDER BY id")
            return [row[0] for row in cur.fetchall()]
    finally:
        conn.close()


@pytest.fixture
def sfsu_campus_id():
    conn = psycopg2.connect(dbname=TEST_DB, **ADMIN_DSN)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM campuses WHERE 'sfsu.edu' = ANY(email_domains)")
            return str(cur.fetchone()[0])
    finally:
        conn.close()


@pytest.fixture
def make_campus():
    def _make(name, domain, lon, lat):
        cid = uuid.uuid4()
        _exec = psycopg2.connect(dbname=TEST_DB, **ADMIN_DSN)
        _exec.autocommit = True
        try:
            with _exec.cursor() as cur:
                cur.execute(
                    "INSERT INTO campuses (id, name, email_domains, geo_center, is_live) "
                    "VALUES (%s, %s, %s, ST_GeogFromText(%s), true)",
                    (str(cid), name, [domain], f"SRID=4326;POINT({lon} {lat})"),
                )
        finally:
            _exec.close()
        return str(cid)

    return _make


@pytest.fixture
def force_unlock():
    """Simulate time passing the activity's end by moving unlocks_at into the past."""

    def _unlock(photo_id):
        conn = psycopg2.connect(dbname=TEST_DB, **ADMIN_DSN)
        conn.autocommit = True
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE photos SET unlocks_at = now() - interval '1 hour' WHERE id = %s",
                    (str(photo_id),),
                )
        finally:
            conn.close()

    return _unlock


@pytest.fixture
def force_activity_ended():
    """Move an activity's end time into the past so the completion batch picks it up."""

    def _end(activity_id):
        conn = psycopg2.connect(dbname=TEST_DB, **ADMIN_DSN)
        conn.autocommit = True
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE activities SET ends_at = now() - interval '1 hour' WHERE id = %s",
                    (str(activity_id),),
                )
        finally:
            conn.close()

    return _end


@pytest.fixture
def user_reputation():
    """Read the private reputation_score directly (it is never exposed via the API)."""

    def _read(user_id):
        conn = psycopg2.connect(dbname=TEST_DB, **ADMIN_DSN)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT reputation_score FROM users WHERE id = %s", (str(user_id),))
                return float(cur.fetchone()[0])
        finally:
            conn.close()

    return _read


@pytest.fixture
def make_activity(client):
    from datetime import UTC, datetime, timedelta

    def _make(headers, **overrides):
        body = {
            "title": "Coffee",
            "category": "coffee",
            "place_label": "Cafe",
            "ends_at": (datetime.now(UTC) + timedelta(hours=3)).isoformat(),
            "window_type": "this_week",
            "max_participants": 5,
        }
        body.update(overrides)
        resp = client.post("/activities", headers=headers, json=body)
        assert resp.status_code == 201, resp.text
        return resp.json()

    return _make


@pytest.fixture
def make_user():
    from app.security import create_access_token

    def _make(campus_id, email, *, display_name=None):
        uid = uuid.uuid4()
        conn = psycopg2.connect(dbname=TEST_DB, **ADMIN_DSN)
        conn.autocommit = True
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO users (id, edu_email, email_verified_at, display_name, "
                    "campus_id, reputation_score, status) "
                    "VALUES (%s, %s, now(), %s, %s, 0, 'active')",
                    (str(uid), email, display_name, str(campus_id)),
                )
        finally:
            conn.close()
        token = create_access_token(uid, uuid.UUID(str(campus_id)))
        return {
            "user_id": uid,
            "campus_id": str(campus_id),
            "email": email,
            "headers": {"Authorization": f"Bearer {token}"},
        }

    return _make
