"""Outbound email seam.

`EmailSender` is the interface every provider implements. The only built-in
backend is `console`, which logs the message (including any OTP) to the server
log and is therefore allowed in dev only. Outside dev, register a real provider
with `register_backend` and select it with `EMAIL_BACKEND`; until then,
`get_email_sender` raises `EmailNotConfigured` and callers fail closed.
"""

import logging
from collections.abc import Callable
from typing import Protocol

from app.config import settings

logger = logging.getLogger("idle.email")


class EmailNotConfigured(RuntimeError):
    """No usable email backend for this environment."""


class EmailSender(Protocol):
    async def send(self, to: str, subject: str, body: str) -> None: ...


class ConsoleEmailSender:
    """Dev-only: writes the email to the server log instead of sending it."""

    async def send(self, to: str, subject: str, body: str) -> None:
        if not settings.is_dev:
            raise EmailNotConfigured("the console email backend is dev-only")
        logger.info("email to=%s subject=%r\n%s", to, subject, body)


_BACKENDS: dict[str, Callable[[], EmailSender]] = {"console": ConsoleEmailSender}
_DEV_ONLY_BACKENDS = frozenset({"console"})


def register_backend(name: str, factory: Callable[[], EmailSender]) -> None:
    """Make a provider selectable via EMAIL_BACKEND=<name>."""
    _BACKENDS[name] = factory


def get_email_sender() -> EmailSender:
    """Return the configured sender, refusing dev-only backends outside dev."""
    name = settings.email_backend.strip().lower()
    if name in _DEV_ONLY_BACKENDS and not settings.is_dev:
        raise EmailNotConfigured(
            f"EMAIL_BACKEND={name!r} is dev-only; configure a real email provider "
            f"(ENVIRONMENT={settings.environment!r})"
        )
    factory = _BACKENDS.get(name)
    if factory is None:
        raise EmailNotConfigured(f"unknown EMAIL_BACKEND {name!r}")
    return factory()
