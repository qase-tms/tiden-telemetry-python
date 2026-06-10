"""The Client: builds events, applies scrubbing + before_send, sends the envelope."""

from __future__ import annotations

import sys
import threading
import time
from types import TracebackType
from typing import Any, Callable, Optional

from ._dsn import parse_dsn
from ._envelope import serialize_envelope
from ._event import _SDK, base_event, exception_from, new_event_id
from ._scrub import scrub
from ._transport import HttpTransport, Transport

BeforeSend = Callable[[dict[str, Any]], Optional[dict[str, Any]]]


class Client:
    """Captures errors and messages and reports them to a Tiden project.

    Capture methods never raise into the host application.
    """

    def __init__(
        self,
        dsn: str,
        *,
        release: str | None = None,
        environment: str | None = None,
        send_default_pii: bool = False,
        before_send: BeforeSend | None = None,
        transport: Transport | None = None,
        http_timeout: float = 2.0,
        install_excepthook: bool = False,
    ) -> None:
        self._dsn = parse_dsn(dsn)
        self._release = release
        self._environment = environment
        self._send_default_pii = send_default_pii
        self._before_send = before_send
        self._transport: Transport = transport or HttpTransport(self._dsn.ingest_url, http_timeout)
        self._lock = threading.Lock()
        self._tags: dict[str, str] = {}
        self._user: dict[str, Any] | None = None
        if install_excepthook:
            self._install_excepthook()

    def set_tag(self, key: str, value: str) -> None:
        """Attach a tag to subsequent events."""
        with self._lock:
            self._tags[key] = value

    def set_user(self, user: dict[str, Any] | None) -> None:
        """Attach a user to subsequent events (None clears it)."""
        with self._lock:
            self._user = user

    def capture_exception(
        self,
        error: BaseException | None = None,
        *,
        level: str = "error",
        request: dict[str, Any] | None = None,
    ) -> str:
        """Report an exception. With no argument, captures the active exception."""
        if error is None:
            error = sys.exc_info()[1]
        if error is None:
            return ""
        event = self._new_event(level)
        event["exception"] = exception_from(error)
        if request is not None:
            event["request"] = request
        return self.capture_event(event)

    def capture_message(self, message: str, level: str = "info") -> str:
        """Report a message at the given level."""
        event = self._new_event(level or "info")
        event["message"] = message
        return self.capture_event(event)

    def capture_event(self, event: dict[str, Any]) -> str:
        """Send a pre-built event, filling in any missing required fields."""
        try:
            event.setdefault("event_id", new_event_id())
            event.setdefault("timestamp", time.time())
            event.setdefault("platform", "python")
            event.setdefault("level", "error")
            event.setdefault("sdk", dict(_SDK))

            if not self._send_default_pii:
                event = scrub(event)
            if self._before_send is not None:
                result = self._before_send(event)
                if result is None:
                    return ""
                event = result

            self._transport.send(serialize_envelope(event))
            event_id = event.get("event_id", "")
            return event_id if isinstance(event_id, str) else ""
        except Exception:
            # Monitoring must never crash the app it monitors.
            return ""

    def _new_event(self, level: str) -> dict[str, Any]:
        event = base_event(level, self._release, self._environment)
        with self._lock:
            if self._tags:
                event["tags"] = dict(self._tags)
            if self._user is not None:
                event["user"] = self._user
        return event

    def _install_excepthook(self) -> None:
        prev = sys.excepthook

        def hook(
            exc_type: type[BaseException],
            exc_value: BaseException,
            exc_tb: TracebackType | None,
        ) -> None:
            try:
                event = self._new_event("fatal")
                event["exception"] = exception_from(exc_value)
                self.capture_event(event)
            finally:
                prev(exc_type, exc_value, exc_tb)

        sys.excepthook = hook

        prev_thread = threading.excepthook

        def thread_hook(args: threading.ExceptHookArgs) -> None:
            try:
                if args.exc_value is not None:
                    event = self._new_event("fatal")
                    event["exception"] = exception_from(args.exc_value)
                    self.capture_event(event)
            finally:
                prev_thread(args)

        threading.excepthook = thread_hook
