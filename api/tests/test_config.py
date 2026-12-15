"""Startup config checks: outside dev, a forgeable JWT key must refuse to start."""

import pytest
from pydantic import ValidationError

from app.config import DEV_SECRET_KEY, Settings

STRONG_KEY = "x" * 48


def _settings(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_dev_allows_default_secret():
    assert _settings(environment="dev", secret_key=DEV_SECRET_KEY).secret_key == DEV_SECRET_KEY


@pytest.mark.parametrize("env", ["production", "prod", "staging"])
def test_non_dev_rejects_default_secret(env):
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        _settings(environment=env, secret_key=DEV_SECRET_KEY)


def test_non_dev_rejects_short_secret():
    with pytest.raises(ValidationError, match="at least 32 bytes"):
        _settings(environment="production", secret_key="too-short")


def test_non_dev_accepts_strong_secret():
    s = _settings(environment="production", secret_key=STRONG_KEY)
    assert not s.is_dev
