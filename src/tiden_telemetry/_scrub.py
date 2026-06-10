"""PII scrubbing (applied unless send_default_pii is set)."""

from __future__ import annotations

from typing import Any

REDACTED = "[Filtered]"

_HEADER_DENYLIST = frozenset(
    {"authorization", "cookie", "set-cookie", "x-api-key", "x-auth-token", "proxy-authorization"}
)

_KEY_DENYLIST = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "token",
        "api_key",
        "apikey",
        "authorization",
        "credit_card",
        "card_number",
        "cvv",
    }
)


def scrub(event: dict[str, Any]) -> dict[str, Any]:
    """Redact likely-PII in request headers and extra/user/contexts keys."""
    request = event.get("request")
    if isinstance(request, dict):
        headers = request.get("headers")
        if isinstance(headers, dict):
            for name in list(headers):
                if isinstance(name, str) and name.lower() in _HEADER_DENYLIST:
                    headers[name] = REDACTED

    for section in ("extra", "user", "contexts"):
        value = event.get(section)
        if isinstance(value, dict):
            event[section] = _scrub_keys(value)

    return event


def _scrub_keys(data: dict[str, Any]) -> dict[str, Any]:
    for key, value in list(data.items()):
        if isinstance(key, str) and key.lower() in _KEY_DENYLIST:
            data[key] = REDACTED
        elif isinstance(value, dict):
            data[key] = _scrub_keys(value)
    return data
