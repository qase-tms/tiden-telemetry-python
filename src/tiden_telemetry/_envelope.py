"""Envelope serialization."""

from __future__ import annotations

import json
import time
from typing import Any

# Envelope media type the ingest backend accepts. Part of the wire contract.
CONTENT_TYPE = "application/x-tiden-envelope"


def serialize_envelope(event: dict[str, Any]) -> bytes:
    """Produce the bytes the edge parses.

    Framing: ``{envelope header}\\n{item header (with byte length)}\\n{event body}\\n``
    """
    body = json.dumps(event, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")

    header = json.dumps(
        {
            "event_id": event.get("event_id"),
            "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        },
        separators=(",", ":"),
    ).encode("utf-8")

    item = json.dumps(
        {
            "type": "event",
            "length": len(body),  # byte length used by the edge for framing
            "content_type": "application/json",
        },
        separators=(",", ":"),
    ).encode("utf-8")

    return header + b"\n" + item + b"\n" + body + b"\n"
