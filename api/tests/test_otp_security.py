"""OTP hardening: guess budget survives reissue, daily cap, dev-only console email."""

import asyncio
import logging

import pytest

from app.config import settings
from app.mailer import ConsoleEmailSender, EmailNotConfigured, get_email_sender

EMAIL = "guesser@sfsu.edu"


def _request(client, email=EMAIL):
    return client.post("/auth/request-otp", json={"edu_email": email})


def _verify(client, code, email=EMAIL):
    return client.post("/auth/verify-otp", json={"edu_email": email, "code": code})


def _wrong(code: str) -> str:
    return "000000" if code != "000000" else "111111"


def test_guess_limit_survives_new_code(client, redis_db):
    assert _request(client).status_code == 200
    code = redis_db.get(f"otp:code:{EMAIL}")
    for _ in range(settings.otp_max_verify_attempts):
        assert _verify(client, _wrong(code)).status_code == 401

    # A fresh code must not reset the wrong-attempt counter.
    assert _request(client).status_code == 200
    new_code = redis_db.get(f"otp:code:{EMAIL}")
    assert _verify(client, new_code).status_code == 401
    assert redis_db.get(f"otp:code:{EMAIL}") is None  # burned


def test_success_resets_attempts(client, redis_db):
    assert _request(client).status_code == 200
    code = redis_db.get(f"otp:code:{EMAIL}")
    assert _verify(client, _wrong(code)).status_code == 401
    assert _verify(client, code).status_code == 200
    assert redis_db.get(f"otp:attempts:{EMAIL}") is None


def test_daily_cap(client, monkeypatch):
    monkeypatch.setattr(settings, "otp_rate_limit", 100)
    monkeypatch.setattr(settings, "otp_daily_limit", 3)
    codes = [_request(client).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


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


def test_wrong_guesses_do_not_extend_the_attempt_window(client, redis_db):
    assert _request(client).status_code == 200
    code = redis_db.get(f"otp:code:{EMAIL}")
    assert _verify(client, _wrong(code)).status_code == 401
    redis_db.expire(f"otp:attempts:{EMAIL}", 100)
    assert _verify(client, _wrong(code)).status_code == 401
    assert 0 < redis_db.ttl(f"otp:attempts:{EMAIL}") <= 100
