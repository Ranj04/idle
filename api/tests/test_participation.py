"""Phase 4: join flow — request/approve/decline/leave, capacity, creator-only."""


def test_request_then_approve(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    joiner = make_user(sfsu_campus_id, "joiner@sfsu.edu")
    act = make_activity(owner["headers"], max_participants=5)

    r = client.post(f"/activities/{act['id']}/requests", headers=joiner["headers"])
    assert r.status_code == 201
    assert r.json()["viewer_state"] == "requested"

    # Owner sees the pending request; a non-creator would not.
    detail = client.get(f"/activities/{act['id']}", headers=owner["headers"]).json()
    assert str(joiner["user_id"]) in [p["user_id"] for p in detail["pending"]]

    r = client.post(
        f"/activities/{act['id']}/requests/{joiner['user_id']}/approve",
        headers=owner["headers"],
    )
    assert r.status_code == 200
    assert r.json()["going_count"] == 2  # host + joiner


def test_capacity_blocks_n_plus_1_and_auto_full(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    a = make_user(sfsu_campus_id, "a@sfsu.edu")
    b = make_user(sfsu_campus_id, "b@sfsu.edu")
    act = make_activity(owner["headers"], max_participants=2)  # host + 1

    client.post(f"/activities/{act['id']}/requests", headers=a["headers"])
    client.post(f"/activities/{act['id']}/requests", headers=b["headers"])

    # Approving 'a' fills the activity.
    r1 = client.post(
        f"/activities/{act['id']}/requests/{a['user_id']}/approve", headers=owner["headers"]
    )
    assert r1.status_code == 200
    assert r1.json()["status"] == "full"

    # The N+1 joiner cannot be approved.
    r2 = client.post(
        f"/activities/{act['id']}/requests/{b['user_id']}/approve", headers=owner["headers"]
    )
    assert r2.status_code == 409


def test_leave_frees_a_spot(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    a = make_user(sfsu_campus_id, "a@sfsu.edu")
    act = make_activity(owner["headers"], max_participants=2)

    client.post(f"/activities/{act['id']}/requests", headers=a["headers"])
    client.post(
        f"/activities/{act['id']}/requests/{a['user_id']}/approve", headers=owner["headers"]
    )

    r = client.post(f"/activities/{act['id']}/leave", headers=a["headers"])
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "open"
    assert body["going_count"] == 1


def test_creator_only_approve_and_decline(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    joiner = make_user(sfsu_campus_id, "joiner@sfsu.edu")
    outsider = make_user(sfsu_campus_id, "out@sfsu.edu")
    act = make_activity(owner["headers"])
    client.post(f"/activities/{act['id']}/requests", headers=joiner["headers"])

    assert (
        client.post(
            f"/activities/{act['id']}/requests/{joiner['user_id']}/approve",
            headers=outsider["headers"],
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/activities/{act['id']}/requests/{joiner['user_id']}/decline",
            headers=outsider["headers"],
        ).status_code
        == 403
    )


def test_decline_sets_state(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    joiner = make_user(sfsu_campus_id, "joiner@sfsu.edu")
    act = make_activity(owner["headers"])
    client.post(f"/activities/{act['id']}/requests", headers=joiner["headers"])

    client.post(
        f"/activities/{act['id']}/requests/{joiner['user_id']}/decline", headers=owner["headers"]
    )
    detail = client.get(f"/activities/{act['id']}", headers=joiner["headers"]).json()
    assert detail["viewer_state"] == "declined"
    assert detail["going_count"] == 1  # just the host


def test_host_cannot_leave(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])
    resp = client.post(f"/activities/{act['id']}/leave", headers=owner["headers"])
    assert resp.status_code == 400


def test_cannot_request_own_or_cancelled(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    joiner = make_user(sfsu_campus_id, "joiner@sfsu.edu")
    act = make_activity(owner["headers"])

    # Host requesting own activity.
    assert (
        client.post(f"/activities/{act['id']}/requests", headers=owner["headers"]).status_code
        == 400
    )
    # Requesting a cancelled activity.
    client.patch(f"/activities/{act['id']}", headers=owner["headers"], json={"cancel": True})
    assert (
        client.post(f"/activities/{act['id']}/requests", headers=joiner["headers"]).status_code
        == 400
    )


def test_pending_hidden_from_non_creator(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    member = make_user(sfsu_campus_id, "member@sfsu.edu")
    requester = make_user(sfsu_campus_id, "req@sfsu.edu")
    act = make_activity(owner["headers"])

    # member joins fully; requester only requests.
    client.post(f"/activities/{act['id']}/requests", headers=member["headers"])
    client.post(
        f"/activities/{act['id']}/requests/{member['user_id']}/approve",
        headers=owner["headers"],
    )
    client.post(f"/activities/{act['id']}/requests", headers=requester["headers"])

    member_view = client.get(f"/activities/{act['id']}", headers=member["headers"]).json()
    assert member_view["pending"] == []  # non-creator sees no pending list

    owner_view = client.get(f"/activities/{act['id']}", headers=owner["headers"]).json()
    assert str(requester["user_id"]) in [p["user_id"] for p in owner_view["pending"]]
