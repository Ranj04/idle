"""Phase 7: reputation primitive — batch completion, attendance, private score."""

import asyncio

from app.reputation import complete_activity, run_completion_batch


def _approve(client, act, owner, joiner):
    client.post(f"/activities/{act['id']}/requests", headers=joiner["headers"])
    client.post(
        f"/activities/{act['id']}/requests/{joiner['user_id']}/approve",
        headers=owner["headers"],
    )


def test_completion_marks_attended_and_updates_scores(
    client, make_user, make_activity, sfsu_campus_id, force_activity_ended, user_reputation
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    a = make_user(sfsu_campus_id, "a@sfsu.edu")
    act = make_activity(owner["headers"])
    _approve(client, act, owner, a)

    force_activity_ended(act["id"])
    completed = asyncio.run(run_completion_batch())
    assert completed >= 1

    detail = client.get(f"/activities/{act['id']}", headers=owner["headers"]).json()
    assert detail["status"] == "completed"
    states = {p["user_id"]: p["state"] for p in detail["participants"]}
    assert states[str(a["user_id"])] == "attended"
    assert states[str(owner["user_id"])] == "attended"

    assert user_reputation(a["user_id"]) == 1.0
    assert user_reputation(owner["user_id"]) == 1.0


def test_no_show_lowers_reliability(
    client, make_user, make_activity, sfsu_campus_id, force_activity_ended, user_reputation
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    shows = make_user(sfsu_campus_id, "shows@sfsu.edu")
    skips = make_user(sfsu_campus_id, "skips@sfsu.edu")
    act = make_activity(owner["headers"])
    _approve(client, act, owner, shows)
    _approve(client, act, owner, skips)

    force_activity_ended(act["id"])
    asyncio.run(complete_activity(act["id"], no_show_ids={skips["user_id"]}))

    assert user_reputation(shows["user_id"]) == 1.0
    assert user_reputation(skips["user_id"]) == 0.0
    assert user_reputation(shows["user_id"]) > user_reputation(skips["user_id"])


def test_reputation_never_returned_publicly(
    client, make_user, make_activity, sfsu_campus_id, force_activity_ended
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])
    force_activity_ended(act["id"])
    asyncio.run(run_completion_batch())  # owner now has a non-zero reputation

    # Make a fresh, live activity so the feed isn't empty.
    make_activity(owner["headers"], title="live one")

    for resp in (
        client.get("/me", headers=owner["headers"]),
        client.get(f"/activities/{act['id']}", headers=owner["headers"]),
        client.get("/activities", headers=owner["headers"]),
    ):
        assert "reputation" not in resp.text
        assert "rating" not in resp.text


def test_host_reliability_affects_ranking(
    client, make_user, make_activity, sfsu_campus_id, force_activity_ended
):
    high = make_user(sfsu_campus_id, "high@sfsu.edu")
    low = make_user(sfsu_campus_id, "low@sfsu.edu")
    viewer = make_user(sfsu_campus_id, "viewer@sfsu.edu")

    # high hosts a completed activity (attends) -> reputation 1.0
    h_old = make_activity(high["headers"])
    force_activity_ended(h_old["id"])
    asyncio.run(run_completion_batch())

    # low hosts one but no-shows their own -> reputation 0.0
    l_old = make_activity(low["headers"])
    force_activity_ended(l_old["id"])
    asyncio.run(complete_activity(l_old["id"], no_show_ids={low["user_id"]}))

    # Both post a fresh, otherwise-identical activity.
    high_new = make_activity(high["headers"], title="high new")
    low_new = make_activity(low["headers"], title="low new")

    ids = [c["id"] for c in client.get("/activities", headers=viewer["headers"]).json()]
    assert ids.index(high_new["id"]) < ids.index(low_new["id"])
