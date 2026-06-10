"""Wire contract test: pins the exact bytes the SDK puts on the wire.

If the backend changes the ingest interface (auth param, media type, envelope
framing, or event field names), update the SDK + these assertions together — a
drift makes this test fail loudly.
"""

from __future__ import annotations

import json

from tiden_telemetry import Client
from tiden_telemetry._dsn import parse_dsn
from tiden_telemetry._envelope import CONTENT_TYPE


class CaptureTransport:
    def __init__(self) -> None:
        self.last: bytes | None = None

    def send(self, envelope: bytes) -> None:
        self.last = envelope


def test_dsn_ingest_url_and_auth_param() -> None:
    dsn = parse_dsn("http://pub@host:1140/proj-1")
    assert dsn.ingest_url == "http://host:1140/api/proj-1/envelope/?tiden_key=pub"


def test_envelope_media_type() -> None:
    assert CONTENT_TYPE == "application/x-tiden-envelope"


def test_envelope_framing_and_event_shape() -> None:
    tr = CaptureTransport()
    client = Client(
        "http://pub@host:1140/proj-1",
        release="app@1.2.3",
        environment="production",
        transport=tr,
    )

    try:
        raise ValueError("boom")
    except ValueError:
        client.capture_exception()

    assert tr.last is not None
    lines = tr.last.decode("utf-8").rstrip("\n").split("\n")
    assert len(lines) == 3

    header = json.loads(lines[0])
    item = json.loads(lines[1])
    event = json.loads(lines[2])

    # framing
    assert item["type"] == "event"
    assert item["content_type"] == "application/json"
    assert item["length"] == len(lines[2].encode("utf-8"))  # byte length
    assert header["event_id"] == event["event_id"]

    # event schema the backend normalizer reads
    assert event["platform"] == "python"
    assert event["level"] == "error"
    assert event["release"] == "app@1.2.3"
    assert event["environment"] == "production"
    assert event["sdk"]["name"] == "tiden.python"

    ex = event["exception"]["values"][0]
    assert ex["type"] == "ValueError"
    assert ex["value"] == "boom"
    assert ex["stacktrace"]["frames"]
    last = ex["stacktrace"]["frames"][-1]
    assert "function" in last
    assert "in_app" in last

    # event_id shape: 32 hex chars
    assert len(event["event_id"]) == 32
