"""WSGI middleware that reports unhandled exceptions to Tiden."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, Callable

from . import get_client
from ._client import Client

if TYPE_CHECKING:
    StartResponse = Callable[..., Any]
    WSGIEnvironment = dict[str, Any]
    WSGIApplication = Callable[[WSGIEnvironment, StartResponse], Iterable[bytes]]


class TidenWsgiMiddleware:
    """Wrap a WSGI app so unhandled exceptions are captured, then re-raised.

    Re-raising preserves the server's own error handling; Tiden just observes::

        app = TidenWsgiMiddleware(app)
    """

    def __init__(self, app: WSGIApplication, client: Client | None = None) -> None:
        self._app = app
        self._client = client

    def __call__(self, environ: WSGIEnvironment, start_response: StartResponse) -> Iterable[bytes]:
        try:
            return self._app(environ, start_response)
        except Exception as exc:
            client = self._client or get_client()
            if client is not None:
                client.capture_exception(exc, level="fatal", request=_request_from_environ(environ))
            raise


def _request_from_environ(environ: WSGIEnvironment) -> dict[str, Any]:
    headers: dict[str, str] = {}
    for key, value in environ.items():
        if key.startswith("HTTP_") and isinstance(value, str):
            name = key[5:].replace("_", "-").title()
            headers[name] = value

    scheme = environ.get("wsgi.url_scheme", "http")
    host = environ.get("HTTP_HOST") or environ.get("SERVER_NAME", "")
    path = environ.get("PATH_INFO", "")
    return {
        "url": f"{scheme}://{host}{path}",
        "method": environ.get("REQUEST_METHOD", ""),
        "headers": headers,
    }
