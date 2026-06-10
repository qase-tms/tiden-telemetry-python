"""Event construction: ids, base fields, exception normalization, stack frames."""

from __future__ import annotations

import os
import time
import traceback
import uuid
from types import TracebackType
from typing import Any

VERSION = "0.1.0"

_SDK = {"name": "tiden.python", "version": VERSION}


def new_event_id() -> str:
    """Return a 32-char hex UUIDv4 (no dashes) — the event_id shape the edge stores."""
    return uuid.uuid4().hex


def base_event(level: str, release: str | None, environment: str | None) -> dict[str, Any]:
    """Build the common event fields."""
    event: dict[str, Any] = {
        "event_id": new_event_id(),
        "timestamp": time.time(),
        "platform": "python",
        "level": level,
        "sdk": dict(_SDK),
    }
    if release:
        event["release"] = release
    if environment:
        event["environment"] = environment
    return event


def exception_from(exc: BaseException) -> dict[str, Any]:
    """Normalize an exception (and its cause/context chain) into exception.values.

    Values are ordered with the root cause first — the order the UI expects.
    """
    chain: list[BaseException] = []
    seen: set[int] = set()
    cur: BaseException | None = exc
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        chain.append(cur)
        nxt = cur.__cause__
        if nxt is None and not cur.__suppress_context__:
            nxt = cur.__context__
        cur = nxt

    values: list[dict[str, Any]] = []
    for e in reversed(chain):
        values.append(
            {
                "type": type(e).__name__,
                "value": str(e),
                "stacktrace": {"frames": _frames_from(e.__traceback__)},
            }
        )
    return {"values": values}


def _frames_from(tb: TracebackType | None) -> list[dict[str, Any]]:
    # extract_tb yields outermost first with the raise site last — the order
    # the UI expects (crash frame last).
    frames: list[dict[str, Any]] = []
    for fs in traceback.extract_tb(tb):
        frames.append(_frame(fs.filename, fs.lineno, fs.name))
    return frames


def _frame(filename: str | None, lineno: int | None, function: str | None) -> dict[str, Any]:
    frame: dict[str, Any] = {}
    if function:
        frame["function"] = function
    if filename:
        frame["filename"] = _relpath(filename)
        frame["abs_path"] = filename
    if lineno:
        frame["lineno"] = lineno
    frame["in_app"] = _in_app(filename)
    return frame


def _in_app(filename: str | None) -> bool:
    if not filename:
        return False
    # Heuristic: third-party + standard library are not "in app".
    return "site-packages" not in filename and "lib/python" not in filename.replace("\\", "/")


def _relpath(filename: str) -> str:
    try:
        cwd = os.getcwd()
    except OSError:
        return filename
    prefix = cwd + os.sep
    if filename.startswith(prefix):
        return filename[len(prefix) :]
    return filename
