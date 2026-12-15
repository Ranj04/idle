"""Moderation seam: the allow-all stub is dev-only; outside dev writes fail closed."""

import asyncio

import pytest

from app.config import settings
from app.moderation import ModerationUnavailable, moderate_image, moderate_text


def test_dev_stub_allows():
    assert asyncio.run(moderate_text("hello")).allowed
    assert asyncio.run(moderate_image("k")).allowed


def test_stub_refused_outside_dev(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    with pytest.raises(ModerationUnavailable):
        asyncio.run(moderate_text("hello"))
    with pytest.raises(ModerationUnavailable):
        asyncio.run(moderate_image("k"))


def test_unknown_backend_fails_closed(monkeypatch):
    monkeypatch.setattr(settings, "moderation_backend", "nope")
    with pytest.raises(ModerationUnavailable):
        asyncio.run(moderate_text("hello"))


def test_message_write_fails_closed_outside_dev(
    client, make_user, make_activity, sfsu_campus_id, monkeypatch
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])
    monkeypatch.setattr(settings, "environment", "production")
    resp = client.post(
        f"/activities/{act['id']}/messages", headers=owner["headers"], json={"body": "hi"}
    )
    assert resp.status_code == 503
    monkeypatch.setattr(settings, "environment", "dev")
    msgs = client.get(f"/activities/{act['id']}/messages", headers=owner["headers"]).json()
    assert msgs == []
