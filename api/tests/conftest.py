"""Test harness.

Integration tests run against a dedicated `idle_test` database and Redis db
index 1, so dev data is never touched. Environment is set BEFORE importing the
app so `settings` (and the module-level engine) bind to the test infra.

Hosts come from env so the suite runs on the host and inside the compose `api`
container alike: TEST_DATABASE_URL / TEST_REDIS_URL win; otherwise the test DB
and Redis db 1 are derived from DATABASE_URL / REDIS_URL; otherwise localhost.
"""

import asyncio
import os
import uuid

from sqlalchemy.engine import make_url

TEST_DB = os.environ.get("TEST_DB_NAME", "idle_test")


def _test_database_url() -> str:
    """Test DB URL: TEST_DATABASE_URL, else DATABASE_URL (e.g. the compose env)
    with its database swapped for the test DB, else localhost."""
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        return explicit
    base = os.environ.get("DATABASE_URL", "postgresql+asyncpg://idle:idle@localhost:5432/idle")
    return make_url(base).set(database=TEST_DB).render_as_string(hide_password=False)


def _test_redis_url() -> str:
    """Test Redis URL: TEST_REDIS_URL, else REDIS_URL's host on db 1, else localhost."""
    explicit = os.environ.get("TEST_REDIS_URL")
    if explicit:
        return explicit
    base = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    return base.rsplit("/", 1)[0] + "/1" if base.count("/") >= 3 else base.rstrip("/") + "/1"


_DB_URL = make_url(_test_database_url())
TEST_DB = _DB_URL.database
TEST_REDIS_URL = _test_redis_url()

# Must be set before any `app.*` import.
os.environ["DATABASE_URL"] = _DB_URL.render_as_string(hide_password=False)
os.environ["REDIS_URL"] = TEST_REDIS_URL
os.environ["SECRET_KEY"] = "test-secret-test-secret-test-secret-0123"
os.environ["S3_BUCKET"] = "idle-test-photos"
os.environ["ENVIRONMENT"] = "dev"
os.environ["IDLE_TEST"] = "1"

import psycopg2  # noqa: E402
import pytest  # noqa: E402
import redis as redispy  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from psycopg2 import sql  # noqa: E402

ADMIN_DSN = dict(
    host=_DB_URL.host or "localhost",
    port=_DB_URL.port or 5432,
    user=_DB_URL.username,
    password=_DB_URL.password,
)
# Maintenance DB used to drop/create the test DB (always exists in Postgres).
ADMIN_DB = os.environ.get("TEST_ADMIN_DB", "postgres")


def _admin_exec(dbname: str, *statements) -> None:
    """Run statements in autocommit. Each is SQL text/Composed, or (sql, params)."""
    conn = psycopg2.connect(dbname=dbname, **ADMIN_DSN)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            for stmt in statements:
                if isinstance(stmt, tuple):
                    cur.execute(*stmt)
                else:
                    cur.execute(stmt)
    finally:
        conn.close()


@pytest.fixture(scope="session", autouse=True)
def _setup_test_db():
    # Recreate a pristine test database and migrate it. Refresh template1's
    # collation first (the PostGIS image ships an older collation version, which
    # otherwise blocks CREATE DATABASE from copying the template).
    _admin_exec(
        ADMIN_DB,
        "ALTER DATABASE template1 REFRESH COLLATION VERSION",
        (
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = %s AND pid <> pg_backend_pid()",
            (TEST_DB,),
        ),
        sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(TEST_DB)),
        sql.SQL("CREATE DATABASE {}").format(sql.Identifier(TEST_DB)),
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
    redispy.Redis.from_url(TEST_REDIS_URL).flushdb()
    yield


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def redis_db():
    return redispy.Redis.from_url(TEST_REDIS_URL, decode_responses=True)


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
