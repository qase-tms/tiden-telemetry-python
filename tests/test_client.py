from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from tiden_telemetry import Client
from tiden_telemetry.logging import TidenLoggingHandler
from tiden_telemetry.wsgi import TidenWsgiMiddleware


class CaptureTransport:
    def __init__(self) -> None:
        self.last: bytes | None = None

    def send(self, envelope: bytes) -> None:
        self.last = envelope


def decode_event(envelope: bytes | None) -> dict[str, Any]:
    assert envelope is not None
    lines = envelope.decode("utf-8").rstrip("\n").split("\n")
    assert len(lines) == 3
    return json.loads(lines[2])


def make_client(**opts: Any) -> tuple[Client, CaptureTransport]:
    tr = CaptureTransport()
    client = Client("http://k@host/p", transport=tr, **opts)
    return client, tr


def test_capture_message() -> None:
    client, tr = make_client()
    event_id = client.capture_message("checkout completed", "info")
    assert event_id
    event = decode_event(tr.last)
    assert event["message"] == "checkout completed"
    assert event["level"] == "info"


def test_before_send_drop() -> None:
    client, tr = make_client(before_send=lambda _event: None)
    assert client.capture_exception(ValueError("x")) == ""
    assert tr.last is None


def test_before_send_mutate() -> None:
    def mutate(event: dict[str, Any]) -> dict[str, Any]:
        event["level"] = "warning"
        return event

    client, tr = make_client(before_send=mutate)
    client.capture_exception(ValueError("x"))
    assert decode_event(tr.last)["level"] == "warning"


def test_scrub_extra() -> None:
    client, tr = make_client()
    event = client._new_event("error")
    event["extra"] = {"password": "hunter2", "ok": "keep"}
    client.capture_event(event)
    extra = decode_event(tr.last)["extra"]
    assert extra["password"] == "[Filtered]"
    assert extra["ok"] == "keep"


def test_send_default_pii_disables_scrub() -> None:
    client, tr = make_client(send_default_pii=True)
    event = client._new_event("error")
    event["extra"] = {"password": "hunter2"}
    client.capture_event(event)
    assert decode_event(tr.last)["extra"]["password"] == "hunter2"


def test_set_tag_and_user() -> None:
    client, tr = make_client()
    client.set_tag("plan", "pro")
    client.set_user({"id": "u_1"})
    client.capture_message("hi", "info")
    event = decode_event(tr.last)
    assert event["tags"]["plan"] == "pro"
    assert event["user"]["id"] == "u_1"


def test_capture_no_active_exception() -> None:
    client, tr = make_client()
    assert client.capture_exception() == ""
    assert tr.last is None


def test_exception_chain_root_first() -> None:
    client, tr = make_client()
    try:
        try:
            raise ValueError("root")
        except ValueError as root:
            raise RuntimeError("wrapper") from root
    except RuntimeError:
        client.capture_exception()
    values = decode_event(tr.last)["exception"]["values"]
    assert [v["type"] for v in values] == ["ValueError", "RuntimeError"]


def test_wsgi_middleware_captures_and_reraises() -> None:
    tr = CaptureTransport()
    client = Client("http://k@host/p", transport=tr)

    def app(environ: dict[str, Any], start_response: Any) -> list[bytes]:
        raise RuntimeError("handler boom")

    wrapped = TidenWsgiMiddleware(app, client=client)
    environ = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": "/x",
        "HTTP_HOST": "example",
        "wsgi.url_scheme": "http",
        "HTTP_AUTHORIZATION": "secret",
    }

    with pytest.raises(RuntimeError):
        wrapped(environ, lambda *_: None)

    event = decode_event(tr.last)
    ex = event["exception"]["values"][0]
    assert ex["value"] == "handler boom"
    assert event["request"]["method"] == "GET"
    assert event["request"]["headers"]["Authorization"] == "[Filtered]"


def test_logging_handler() -> None:
    tr = CaptureTransport()
    client = Client("http://k@host/p", transport=tr)
    logger = logging.getLogger("tiden-test")
    logger.setLevel(logging.ERROR)
    handler = TidenLoggingHandler(client=client)
    logger.addHandler(handler)
    try:
        try:
            raise ValueError("logged boom")
        except ValueError:
            logger.exception("something failed")
    finally:
        logger.removeHandler(handler)

    event = decode_event(tr.last)
    assert event["exception"]["values"][0]["value"] == "logged boom"
