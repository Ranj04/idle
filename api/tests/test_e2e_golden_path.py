"""Phase 10: the entire golden path, end to end, in one scripted test.

verify .edu → see campus feed → create → request-to-join → host approves →
group thread → upload photo (locked) → unlock → reveal → memories.
"""

import asyncio
from datetime import UTC, datetime, timedelta

import httpx

from app.scheduler import process_due_unlocks

IMG = b"\xff\xd8\xff\xe0golden-path-jpeg"


def test_full_golden_path(client, redis_db, make_user, force_unlock):
    email = "newgrad@sfsu.edu"

    # 1. Verify a .edu email via OTP.
    assert client.post("/auth/request-otp", json={"edu_email": email}).status_code == 200
    code = redis_db.get(f"otp:code:{email}")
    token = client.post(
        "/auth/verify-otp", json={"edu_email": email, "code": code}
    ).json()["access_token"]
    H = {"Authorization": f"Bearer {token}"}

    # 2. /me is scoped to the user's campus.
    me = client.get("/me", headers=H).json()
    assert me["campus"]["name"] == "San Francisco State University"

    # 3. Onboarding: pick interests.
    interests = client.get("/interests", headers=H).json()
    client.patch(
        "/me",
        headers=H,
        json={"display_name": "New Grad", "interest_ids": [i["id"] for i in interests[:3]]},
    )

    # 4. Create an activity; the host auto-joins.
    ends = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    act = client.post(
        "/activities",
        headers=H,
        json={
            "title": "Coffee at the quad",
            "category": "coffee",
            "place_label": "Quad cafe",
            "ends_at": ends,
            "window_type": "this_week",
            "max_participants": 5,
        },
    ).json()
    aid = act["id"]
    assert act["going_count"] == 1

    # 5. It appears in the campus feed.
    assert aid in [c["id"] for c in client.get("/activities", headers=H).json()]

    # 6. A second user requests to join; the host approves.
    joiner = make_user(me["campus"]["id"], "joiner-e2e@sfsu.edu")
    assert client.post(f"/activities/{aid}/requests", headers=joiner["headers"]).status_code == 201
    approve = client.post(
        f"/activities/{aid}/requests/{joiner['user_id']}/approve", headers=H
    )
    assert approve.status_code == 200 and approve.json()["going_count"] == 2

    # 7. Group thread: joiner posts, host reads.
    assert (
        client.post(
            f"/activities/{aid}/messages", headers=joiner["headers"], json={"body": "on my way"}
        ).status_code
        == 201
    )
    assert any(
        m["body"] == "on my way"
        for m in client.get(f"/activities/{aid}/messages", headers=H).json()
    )

    # 8. Upload a disposable-camera photo — stored locked, no URL.
    photo = client.post(
        f"/activities/{aid}/photos",
        headers=H,
        files={"file": ("shot.jpg", IMG, "image/jpeg")},
    ).json()
    assert photo["locked"] is True and photo["url"] is None
    before = client.get(f"/activities/{aid}/photos", headers=H).json()
    assert before[0]["locked"] is True and before[0]["url"] is None

    # 9. Time passes the end → the scheduled reveal fires + photos unlock.
    force_unlock(photo["id"])  # photo unlocks_at now in the past
    assert asyncio.run(process_due_unlocks(datetime.now(UTC) + timedelta(days=1))) >= 1

    after = client.get(f"/activities/{aid}/photos", headers=H).json()
    assert after[0]["locked"] is False and after[0]["url"]

    # 10. Reveal: the unlocked shot shows up in My memories with a working URL.
    memories = client.get("/me/memories", headers=H).json()
    mine = next(m for m in memories if m["id"] == photo["id"])
    fetched = httpx.get(mine["url"])
    assert fetched.status_code == 200 and fetched.content == IMG
