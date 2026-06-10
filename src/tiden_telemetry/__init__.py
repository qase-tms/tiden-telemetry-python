"""Error-tracking SDK for Python — reports errors and messages to a Tiden project.

Quick start::

    import tiden_telemetry as tiden

    tiden.init(
        dsn="http://<publicKey>@<host:ingestPort>/<projectId>",
        release="my-app@1.2.3",
        environment="production",
    )

    try:
        do_work()
    except Exception:
        tiden.capture_exception()

Uncaught exceptions are reported automatically once ``init`` is called.
"""

from __future__ import annotations

from typing import Any

from ._client import BeforeSend, Client
from ._dsn import Dsn, parse_dsn
from ._event import VERSION
from ._transport import Transport

__all__ = [
    "VERSION",
    "BeforeSend",
    "Client",
    "Dsn",
    "Transport",
    "capture_exception",
    "capture_message",
    "get_client",
    "init",
    "parse_dsn",
    "set_tag",
    "set_user",
]

_client: Client | None = None


def init(
    dsn: str,
    *,
    release: str | None = None,
    environment: str | None = None,
    send_default_pii: bool = False,
    before_send: BeforeSend | None = None,
    transport: Transport | None = None,
    http_timeout: float = 2.0,
    install_excepthook: bool = True,
) -> Client:
    """Configure the package-level client. Call once at startup.

    By default this installs ``sys.excepthook`` / ``threading.excepthook`` so
    uncaught exceptions are reported automatically.
    """
    global _client
    _client = Client(
        dsn,
        release=release,
        environment=environment,
        send_default_pii=send_default_pii,
        before_send=before_send,
        transport=transport,
        http_timeout=http_timeout,
        install_excepthook=install_excepthook,
    )
    return _client


def get_client() -> Client | None:
    """Return the package-level client (None if ``init`` was not called)."""
    return _client


def capture_exception(error: BaseException | None = None) -> str:
    """Report an exception via the package-level client."""
    return _client.capture_exception(error) if _client is not None else ""


def capture_message(message: str, level: str = "info") -> str:
    """Report a message via the package-level client."""
    return _client.capture_message(message, level) if _client is not None else ""


def set_tag(key: str, value: str) -> None:
    """Attach a tag to subsequent events on the package-level client."""
    if _client is not None:
        _client.set_tag(key, value)


def set_user(user: dict[str, Any] | None) -> None:
    """Attach a user to subsequent events on the package-level client."""
    if _client is not None:
        _client.set_user(user)
