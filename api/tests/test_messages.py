"""Phase 4: group thread — access restricted to approved/attended, moderated, no DMs."""


def _approve(client, act, owner, joiner):
    client.post(f"/activities/{act['id']}/requests", headers=joiner["headers"])
    client.post(
        f"/activities/{act['id']}/requests/{joiner['user_id']}/approve", headers=owner["headers"]
    )


def test_host_and_approved_member_can_chat(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu", display_name="Owner")
    member = make_user(sfsu_campus_id, "member@sfsu.edu", display_name="Mem")
    act = make_activity(owner["headers"])
    _approve(client, act, owner, member)

    assert (
        client.post(
            f"/activities/{act['id']}/messages", headers=owner["headers"], json={"body": "hi all"}
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/activities/{act['id']}/messages", headers=member["headers"], json={"body": "hello!"}
        ).status_code
        == 201
    )

    msgs = client.get(f"/activities/{act['id']}/messages", headers=member["headers"]).json()
    assert [m["body"] for m in msgs] == ["hi all", "hello!"]


def test_non_participant_cannot_read_or_post(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    outsider = make_user(sfsu_campus_id, "out@sfsu.edu")
    act = make_activity(owner["headers"])

    assert (
        client.get(f"/activities/{act['id']}/messages", headers=outsider["headers"]).status_code
        == 403
    )
    assert (
        client.post(
            f"/activities/{act['id']}/messages", headers=outsider["headers"], json={"body": "hey"}
        ).status_code
        == 403
    )


def test_requested_but_not_approved_cannot_chat(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    joiner = make_user(sfsu_campus_id, "joiner@sfsu.edu")
    act = make_activity(owner["headers"])
    client.post(f"/activities/{act['id']}/requests", headers=joiner["headers"])  # requested only

    assert (
        client.get(f"/activities/{act['id']}/messages", headers=joiner["headers"]).status_code
        == 403
    )
    assert (
        client.post(
            f"/activities/{act['id']}/messages",
            headers=joiner["headers"],
            json={"body": "let me in"},
        ).status_code
        == 403
    )


def test_other_campus_cannot_access_thread(
    client, make_user, make_campus, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])
    other_campus = make_campus("UC Berkeley", "berkeley.edu", -122.2585, 37.8719)
    bear = make_user(other_campus, "b@berkeley.edu")

    assert (
        client.get(f"/activities/{act['id']}/messages", headers=bear["headers"]).status_code == 404
    )


def test_message_blocked_by_moderation(
    client, make_user, make_activity, sfsu_campus_id, monkeypatch
):
    from app.moderation import ModerationResult

    async def _blocked(_text):
        return ModerationResult(allowed=False, reason="blocked")

    monkeypatch.setattr("app.routers.messages.moderate_text", _blocked)

    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])
    resp = client.post(
        f"/activities/{act['id']}/messages", headers=owner["headers"], json={"body": "bad stuff"}
    )
    assert resp.status_code == 422


def test_no_dm_endpoints_exist():
    from app.main import app

    # Included routers aren't flattened into app.routes on current FastAPI.
    paths = set(app.openapi()["paths"]) | {getattr(r, "path", None) for r in app.routes}
    message_paths = {p for p in paths if p and "messages" in p}
    # Messaging exists ONLY inside an activity thread.
    assert message_paths == {"/activities/{activity_id}/messages"}
    # No DM-style or per-user message routes.
    dm_prefixes = ("/dm", "/messages", "/conversations", "/threads")
    assert not any(p and p.startswith(dm_prefixes) for p in paths)
