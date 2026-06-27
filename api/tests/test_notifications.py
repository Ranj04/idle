"""Phase 9: push notifications fire on each trigger + the scheduled unlock job."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.scheduler import UNLOCK_KEY, process_due_unlocks


@pytest.fixture
def captured_push(monkeypatch):
    """Capture every send_push call (the dev/prod transport seam)."""
    calls: list[dict] = []

    async def _fake(tokens, title, body, data=None):
        calls.append({"tokens": list(tokens), "title": title, "body": body, "data": data})

    monkeypatch.setattr("app.push.send_push", _fake)
    return calls


def _register(client, headers, token):
    resp = client.post("/me/push-token", headers=headers, json={"token": token})
    assert resp.status_code == 200


def _approve(client, act, owner, joiner):
    client.post(f"/activities/{act['id']}/requests", headers=joiner["headers"])
    client.post(
        f"/activities/{act['id']}/requests/{joiner['user_id']}/approve", headers=owner["headers"]
    )


def test_join_request_notifies_host(
    client, make_user, make_activity, sfsu_campus_id, captured_push
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    joiner = make_user(sfsu_campus_id, "joiner@sfsu.edu")
    _register(client, owner["headers"], "ExponentPushToken[host]")
    act = make_activity(owner["headers"])

    client.post(f"/activities/{act['id']}/requests", headers=joiner["headers"])

    assert any(
        c["title"] == "New request to join" and "ExponentPushToken[host]" in c["tokens"]
        for c in captured_push
    )


def test_approval_notifies_joiner(client, make_user, make_activity, sfsu_campus_id, captured_push):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    joiner = make_user(sfsu_campus_id, "joiner@sfsu.edu")
    _register(client, joiner["headers"], "ExponentPushToken[joiner]")
    act = make_activity(owner["headers"])
    _approve(client, act, owner, joiner)

    assert any(
        c["title"].startswith("You're in") and "ExponentPushToken[joiner]" in c["tokens"]
        for c in captured_push
    )


def test_new_message_notifies_members(
    client, make_user, make_activity, sfsu_campus_id, captured_push
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    member = make_user(sfsu_campus_id, "member@sfsu.edu")
    _register(client, member["headers"], "ExponentPushToken[member]")
    act = make_activity(owner["headers"])
    _approve(client, act, owner, member)

    client.post(f"/activities/{act['id']}/messages", headers=owner["headers"], json={"body": "hi"})

    msg_calls = [c for c in captured_push if "ExponentPushToken[member]" in c["tokens"]]
    assert msg_calls and msg_calls[-1]["data"]["type"] == "message"


def test_unlock_is_scheduled_and_fires(
    client, make_user, make_activity, sfsu_campus_id, captured_push, redis_db, user_reputation
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    _register(client, owner["headers"], "ExponentPushToken[host]")
    act = make_activity(owner["headers"])

    # Scheduled in the Redis sorted set at create time.
    assert redis_db.zscore(UNLOCK_KEY, act["id"]) is not None

    # Run the worker's drain with a clock past ends_at → the reveal fires.
    future = datetime.now(UTC) + timedelta(days=1)
    processed = asyncio.run(process_due_unlocks(future))
    assert processed >= 1

    assert any(
        c["title"].startswith("Your photos are ready") and "ExponentPushToken[host]" in c["tokens"]
        for c in captured_push
    )
    # Job removed; activity completed (host marked attended → reputation 1.0).
    assert redis_db.zscore(UNLOCK_KEY, act["id"]) is None
    assert user_reputation(owner["user_id"]) == 1.0
