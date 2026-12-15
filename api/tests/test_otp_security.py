"""OTP delivery goes through the email seam; the console sender is dev-only."""

import asyncio
import logging

import pytest

from app.config import settings
from app.mailer import ConsoleEmailSender, EmailNotConfigured, get_email_sender

EMAIL = "guesser@sfsu.edu"


def _request(client, email=EMAIL):
    return client.post("/auth/request-otp", json={"edu_email": email})


def test_dev_console_sender_logs_code(client, redis_db, caplog):
    with caplog.at_level(logging.INFO, logger="idle"):
        assert _request(client).status_code == 200
    code = redis_db.get(f"otp:code:{EMAIL}")
    email_logs = [r.getMessage() for r in caplog.records if r.name == "idle.email"]
    other_logs = [r.getMessage() for r in caplog.records if r.name != "idle.email"]
    assert any(code in m for m in email_logs)
    assert not any(code in m for m in other_logs)


@pytest.mark.parametrize("env", ["production", "staging"])
def test_non_dev_refuses_console_email(client, redis_db, monkeypatch, caplog, env):
    monkeypatch.setattr(settings, "environment", env)
    with caplog.at_level(logging.INFO, logger="idle"):
        resp = _request(client)
    assert resp.status_code == 503
    assert redis_db.get(f"otp:code:{EMAIL}") is None
    assert not [r for r in caplog.records if r.name == "idle.email"]


def test_console_sender_is_dev_only(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    with pytest.raises(EmailNotConfigured):
        get_email_sender()
    with pytest.raises(EmailNotConfigured):
        asyncio.run(ConsoleEmailSender().send("a@sfsu.edu", "s", "b"))


def test_unknown_backend_fails_closed(monkeypatch):
    monkeypatch.setattr(settings, "email_backend", "nope")
    with pytest.raises(EmailNotConfigured):
        get_email_sender()
