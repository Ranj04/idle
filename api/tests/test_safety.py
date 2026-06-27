"""Phase 6: safety — bidirectional block filtering, report state machine."""


def _feed_ids(client, headers):
    return [c["id"] for c in client.get("/activities", headers=headers).json()]


def _block(client, headers, target_id):
    return client.post("/blocks", headers=headers, json={"blocked_id": str(target_id)})


def _msg_bodies(client, headers, act_id):
    resp = client.get(f"/activities/{act_id}/messages", headers=headers)
    return [m["body"] for m in resp.json()]


def _approve(client, act, owner, joiner):
    client.post(f"/activities/{act['id']}/requests", headers=joiner["headers"])
    client.post(
        f"/activities/{act['id']}/requests/{joiner['user_id']}/approve",
        headers=owner["headers"],
    )


def test_block_hides_activities_both_directions(client, make_user, make_activity, sfsu_campus_id):
    a = make_user(sfsu_campus_id, "a@sfsu.edu")
    b = make_user(sfsu_campus_id, "b@sfsu.edu")
    act_a = make_activity(a["headers"], title="by A")
    act_b = make_activity(b["headers"], title="by B")

    # Before blocking, each sees the other's activity.
    assert act_b["id"] in _feed_ids(client, a["headers"])
    assert act_a["id"] in _feed_ids(client, b["headers"])

    assert _block(client, a["headers"], b["user_id"]).status_code == 201

    # After: hidden in BOTH directions.
    assert act_b["id"] not in _feed_ids(client, a["headers"])
    assert act_a["id"] not in _feed_ids(client, b["headers"])


def test_unblock_restores_visibility(client, make_user, make_activity, sfsu_campus_id):
    a = make_user(sfsu_campus_id, "a@sfsu.edu")
    b = make_user(sfsu_campus_id, "b@sfsu.edu")
    act_b = make_activity(b["headers"])

    client.post("/blocks", headers=a["headers"], json={"blocked_id": str(b["user_id"])})
    assert act_b["id"] not in _feed_ids(client, a["headers"])

    assert client.delete(f"/blocks/{b['user_id']}", headers=a["headers"]).status_code == 204
    assert act_b["id"] in _feed_ids(client, a["headers"])


def test_block_hides_messages_both_directions(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    a = make_user(sfsu_campus_id, "a@sfsu.edu")
    b = make_user(sfsu_campus_id, "b@sfsu.edu")
    act = make_activity(owner["headers"])
    _approve(client, act, owner, a)
    _approve(client, act, owner, b)

    client.post(f"/activities/{act['id']}/messages", headers=a["headers"], json={"body": "from A"})
    client.post(f"/activities/{act['id']}/messages", headers=b["headers"], json={"body": "from B"})

    _block(client, a["headers"], b["user_id"])

    a_view = _msg_bodies(client, a["headers"], act["id"])
    b_view = _msg_bodies(client, b["headers"], act["id"])
    assert "from B" not in a_view and "from A" in a_view
    assert "from A" not in b_view and "from B" in b_view

    # The uninvolved host still sees everything.
    owner_view = _msg_bodies(client, owner["headers"], act["id"])
    assert "from A" in owner_view and "from B" in owner_view


def test_blocked_user_cannot_join(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    b = make_user(sfsu_campus_id, "b@sfsu.edu")
    act = make_activity(owner["headers"])

    _block(client, owner["headers"], b["user_id"])
    resp = client.post(f"/activities/{act['id']}/requests", headers=b["headers"])
    assert resp.status_code == 403


def test_block_validation(client, make_user, sfsu_campus_id):
    a = make_user(sfsu_campus_id, "a@sfsu.edu")
    # Can't block yourself.
    assert _block(client, a["headers"], a["user_id"]).status_code == 400
    # Unknown user.
    assert (
        _block(client, a["headers"], "00000000-0000-0000-0000-000000000000").status_code == 404
    )


def test_report_persists_with_open_state(client, make_user, make_activity, sfsu_campus_id):
    reporter = make_user(sfsu_campus_id, "rep@sfsu.edu")
    target = make_user(sfsu_campus_id, "bad@sfsu.edu")
    act = make_activity(target["headers"])

    r_user = client.post(
        "/reports",
        headers=reporter["headers"],
        json={"target_type": "user", "target_id": str(target["user_id"]), "reason": "harassment"},
    )
    assert r_user.status_code == 201
    assert r_user.json()["state"] == "open"

    r_act = client.post(
        "/reports",
        headers=reporter["headers"],
        json={
            "target_type": "activity",
            "target_id": act["id"],
            "reason": "inappropriate",
            "detail": "not okay",
        },
    )
    assert r_act.status_code == 201
    assert r_act.json()["state"] == "open"


def test_report_unknown_or_other_campus_target_404(
    client, make_user, make_campus, make_activity, sfsu_campus_id
):
    reporter = make_user(sfsu_campus_id, "rep@sfsu.edu")
    # Unknown activity.
    assert (
        client.post(
            "/reports",
            headers=reporter["headers"],
            json={
                "target_type": "activity",
                "target_id": "00000000-0000-0000-0000-000000000000",
                "reason": "spam",
            },
        ).status_code
        == 404
    )
    # Other-campus activity.
    other = make_campus("UC Berkeley", "berkeley.edu", -122.2585, 37.8719)
    bear = make_user(other, "b@berkeley.edu")
    act = make_activity(bear["headers"])
    assert (
        client.post(
            "/reports",
            headers=reporter["headers"],
            json={"target_type": "activity", "target_id": act["id"], "reason": "spam"},
        ).status_code
        == 404
    )
