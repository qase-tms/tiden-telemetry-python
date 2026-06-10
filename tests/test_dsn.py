from __future__ import annotations

import pytest

from tiden_telemetry._dsn import parse_dsn


def test_with_port() -> None:
    dsn = parse_dsn("http://pub@host:1140/proj-1")
    assert dsn.ingest_url == "http://host:1140/api/proj-1/envelope/?tiden_key=pub"
    assert dsn.public_key == "pub"
    assert dsn.project_id == "proj-1"


def test_no_port_https() -> None:
    dsn = parse_dsn("https://k@ingest.tiden.ai/42")
    assert dsn.ingest_url == "https://ingest.tiden.ai/api/42/envelope/?tiden_key=k"


@pytest.mark.parametrize(
    "bad",
    [
        "http://host/proj",  # missing key
        "http://pub@host/",  # missing project
        "not-a-url",
        "",
    ],
)
def test_invalid(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_dsn(bad)
