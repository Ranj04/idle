"""Phase 3: activity create/get/patch + campus-scoped ranked feed."""

from datetime import UTC, datetime, timedelta


def _future(hours: int) -> str:
    return (datetime.now(UTC) + timedelta(hours=hours)).isoformat()


def _create(client, headers, **overrides):
    body = {
        "title": "Morning coffee",
        "category": "coffee",
        "place_label": "Cafe near the quad",
        "ends_at": _future(2),
        "window_type": "this_week",
        "max_participants": 5,
    }
    body.update(overrides)
    return client.post("/activities", headers=headers, json=body)


def _ids(feed_json):
    return [c["id"] for c in feed_json]


def test_create_requires_auth(client):
    assert _create(client, {}).status_code in (401, 403)


def test_create_appears_in_feed(client, make_user, sfsu_campus_id):
    user = make_user(sfsu_campus_id, "a@sfsu.edu")
    resp = _create(client, user["headers"], title="Morning coffee")
    assert resp.status_code == 201, resp.text
    detail = resp.json()
    assert detail["going_count"] == 1  # host auto-joined
    assert detail["spots_left"] == 4

    feed = client.get("/activities", headers=user["headers"]).json()
    assert detail["id"] in _ids(feed)


def test_campus_isolation(client, make_user, make_campus, sfsu_campus_id):
    sfsu = make_user(sfsu_campus_id, "a@sfsu.edu")
    aid = _create(client, sfsu["headers"]).json()["id"]

    berkeley_id = make_campus("UC Berkeley", "berkeley.edu", -122.2585, 37.8719)
    bear = make_user(berkeley_id, "b@berkeley.edu")

    # The other campus's feed must NOT contain it...
    assert aid not in _ids(client.get("/activities", headers=bear["headers"]).json())
    # ...and direct fetch must 404 (no existence leak).
    assert client.get(f"/activities/{aid}", headers=bear["headers"]).status_code == 404
    # Sanity: the owning campus does see it.
    assert aid in _ids(client.get("/activities", headers=sfsu["headers"]).json())


def test_category_filter(client, make_user, sfsu_campus_id):
    user = make_user(sfsu_campus_id, "a@sfsu.edu")
    _create(client, user["headers"], category="coffee")
    _create(client, user["headers"], category="sports")

    feed = client.get("/activities?category=coffee", headers=user["headers"]).json()
    assert feed and all(c["category"] == "coffee" for c in feed)


def test_when_filter(client, make_user, sfsu_campus_id):
    user = make_user(sfsu_campus_id, "a@sfsu.edu")
    _create(client, user["headers"], window_type="today")
    _create(client, user["headers"], window_type="this_week")

    feed = client.get("/activities?when=today", headers=user["headers"]).json()
    assert feed and all(c["window_type"] == "today" for c in feed)


def test_past_and_cancelled_excluded(client, make_user, sfsu_campus_id):
    user = make_user(sfsu_campus_id, "a@sfsu.edu")
    live = _create(client, user["headers"], title="live").json()["id"]

    past = _create(client, user["headers"], title="past").json()["id"]
    # Push ends_at into the past via PATCH (create requires a future ends_at).
    assert (
        client.patch(
            f"/activities/{past}", headers=user["headers"], json={"ends_at": _future(-1)}
        ).status_code
        == 200
    )

    cancelled = _create(client, user["headers"], title="cancelled").json()["id"]
    assert (
        client.patch(
            f"/activities/{cancelled}", headers=user["headers"], json={"cancel": True}
        ).status_code
        == 200
    )

    feed_ids = _ids(client.get("/activities", headers=user["headers"]).json())
    assert live in feed_ids
    assert past not in feed_ids
    assert cancelled not in feed_ids


def test_ranking_favours_interest_match(client, make_user, sfsu_campus_id, seeded_interest_ids):
    user = make_user(sfsu_campus_id, "a@sfsu.edu")
    # Give the user every seeded interest (includes "Coffee").
    client.patch("/me", headers=user["headers"], json={"interest_ids": seeded_interest_ids})

    coffee = _create(client, user["headers"], title="coffee", category="coffee").json()["id"]
    sports = _create(client, user["headers"], title="sports", category="sports").json()["id"]

    feed = client.get("/activities", headers=user["headers"]).json()
    ids = _ids(feed)
    assert ids.index(coffee) < ids.index(sports)
    coffee_card = next(c for c in feed if c["id"] == coffee)
    assert "matches your interests" in coffee_card["reasons"]


def test_patch_creator_only(client, make_user, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    other = make_user(sfsu_campus_id, "other@sfsu.edu")
    aid = _create(client, owner["headers"]).json()["id"]

    # Non-creator cannot edit.
    assert (
        client.patch(
            f"/activities/{aid}", headers=other["headers"], json={"title": "hijack"}
        ).status_code
        == 403
    )
    # Creator can edit.
    resp = client.patch(f"/activities/{aid}", headers=owner["headers"], json={"title": "updated"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "updated"


def test_create_rejects_past_ends_at(client, make_user, sfsu_campus_id):
    user = make_user(sfsu_campus_id, "a@sfsu.edu")
    assert _create(client, user["headers"], ends_at=_future(-1)).status_code == 400


def test_editing_end_time_updates_existing_photo_unlock(
    client, make_user, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    activity = make_activity(owner["headers"])
    uploaded = client.post(
        f"/activities/{activity['id']}/photos",
        headers=owner["headers"],
        files={"file": ("shot.jpg", b"\xff\xd8\xffphoto", "image/jpeg")},
    )
    assert uploaded.status_code == 201, uploaded.text

    new_end = _future(8)
    updated = client.patch(
        f"/activities/{activity['id']}",
        headers=owner["headers"],
        json={"ends_at": new_end},
    )
    assert updated.status_code == 200, updated.text
    photos = client.get(
        f"/activities/{activity['id']}/photos", headers=owner["headers"]
    ).json()
    assert datetime.fromisoformat(photos[0]["unlocks_at"]) == datetime.fromisoformat(new_end)


def test_cannot_reduce_capacity_below_going_count(
    client, make_user, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    first = make_user(sfsu_campus_id, "first@sfsu.edu")
    second = make_user(sfsu_campus_id, "second@sfsu.edu")
    activity = make_activity(owner["headers"], max_participants=5)
    for joiner in (first, second):
        client.post(
            f"/activities/{activity['id']}/requests", headers=joiner["headers"]
        )
        client.post(
            f"/activities/{activity['id']}/requests/{joiner['user_id']}/approve",
            headers=owner["headers"],
        )

    response = client.patch(
        f"/activities/{activity['id']}",
        headers=owner["headers"],
        json={"max_participants": 2},
    )
    assert response.status_code == 400
    detail = client.get(
        f"/activities/{activity['id']}", headers=owner["headers"]
    ).json()
    assert detail["max_participants"] == 5
