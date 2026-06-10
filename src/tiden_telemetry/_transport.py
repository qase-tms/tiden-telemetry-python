"""Synchronous HTTP transport (stdlib only)."""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from typing import Protocol

from ._envelope import CONTENT_TYPE


class Transport(Protocol):
    """Delivers a serialized envelope to the ingest edge."""

    def send(self, envelope: bytes) -> None: ...


class HttpTransport:
    """Posts envelopes synchronously via urllib.

    Every failure is swallowed — monitoring must never crash the host app.
    Honors HTTP 429 + Retry-After with a process-local gate.
    """

    def __init__(self, url: str, timeout: float = 2.0) -> None:
        self._url = url
        self._timeout = timeout
        self._rate_limited_until = 0.0

    def send(self, envelope: bytes) -> None:
        if time.time() < self._rate_limited_until:
            return

        request = urllib.request.Request(  # noqa: S310 (scheme comes from a trusted DSN)
            self._url,
            data=envelope,
            method="POST",
            headers={"Content-Type": CONTENT_TYPE},
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as resp:  # noqa: S310
                resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                self._rate_limited_until = time.time() + _retry_after(exc)
        except Exception:
            # Monitoring must never crash the app it monitors.
            pass


def _retry_after(exc: urllib.error.HTTPError) -> float:
    if exc.headers is not None:
        value = exc.headers.get("Retry-After")
        if value is not None and value.strip().isdigit():
            return float(value.strip())
    return 60.0
