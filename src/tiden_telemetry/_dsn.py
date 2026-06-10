"""DSN parsing."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote, urlparse


@dataclass(frozen=True)
class Dsn:
    """A parsed Tiden DSN."""

    ingest_url: str
    public_key: str
    project_id: str


def parse_dsn(dsn: str) -> Dsn:
    """Turn ``http://<publicKey>@host[:port]/<projectId>`` into the ingest URL.

    The Tiden edge expects ``<scheme>://host/api/<projectId>/envelope/?tiden_key=<publicKey>``
    (wire-compatible with the other Tiden SDKs — the edge reads the ``tiden_key``
    query param).
    """
    u = urlparse(dsn)
    public_key = u.username or ""
    project_id = u.path.lstrip("/").split("/", 1)[0] if u.path else ""

    if not u.scheme or not u.hostname or not public_key or not project_id:
        raise ValueError("tiden: invalid DSN (expected http://<publicKey>@host/<projectId>)")

    host = u.hostname
    if u.port is not None:
        host = f"{host}:{u.port}"

    ingest_url = (
        f"{u.scheme}://{host}/api/{quote(project_id, safe='')}"
        f"/envelope/?tiden_key={quote(public_key, safe='')}"
    )
    return Dsn(ingest_url=ingest_url, public_key=public_key, project_id=project_id)
