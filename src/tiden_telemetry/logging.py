"""A logging.Handler that forwards records to Tiden.

Records with exception info become captured exceptions; others become messages::

    import logging
    from tiden_telemetry.logging import TidenLoggingHandler

    logging.getLogger().addHandler(TidenLoggingHandler())
"""

from __future__ import annotations

import logging

from . import get_client
from ._client import Client

_LEVEL_MAP = {
    logging.CRITICAL: "fatal",
    logging.ERROR: "error",
    logging.WARNING: "warning",
    logging.INFO: "info",
    logging.DEBUG: "debug",
}


class TidenLoggingHandler(logging.Handler):
    """Forwards log records at or above ``level`` (default ERROR) to Tiden."""

    def __init__(self, level: int = logging.ERROR, client: Client | None = None) -> None:
        super().__init__(level)
        self._client = client

    def emit(self, record: logging.LogRecord) -> None:
        client = self._client or get_client()
        if client is None:
            return
        try:
            level = _LEVEL_MAP.get(record.levelno, "error")
            if record.exc_info is not None and record.exc_info[1] is not None:
                client.capture_exception(record.exc_info[1], level=level)
            else:
                client.capture_message(record.getMessage(), level)
        except Exception:
            self.handleError(record)
