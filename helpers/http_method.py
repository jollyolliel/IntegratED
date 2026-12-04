"""The request's HTTP method as a typed, validated value — the one place that reads `request.method`.

Routes, guards and log lines use `current_method()` / `request_label()` instead of the raw string, so
a typo like `"Post"` is a type error rather than a silently-false comparison, "which methods are
writes" is defined once (`HttpMethod.is_write`), and nothing untrusted reaches a log line.
"""

import re
from enum import StrEnum

from flask import request

__all__ = ["HttpMethod", "current_method", "request_label"]


class HttpMethod(StrEnum):
    """The methods this app answers. A `StrEnum`, so `HttpMethod.POST == "POST"` still holds."""

    GET = "GET"
    HEAD = "HEAD"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"
    OPTIONS = "OPTIONS"

    @property
    def is_write(self) -> bool:
        """Whether this method changes state — the ones the CSRF guard checks."""
        return self in _WRITES

    @property
    def is_safe(self) -> bool:
        """Whether this method only reads (GET, HEAD, OPTIONS)."""
        return not self.is_write


_WRITES = frozenset({HttpMethod.POST, HttpMethod.PUT, HttpMethod.PATCH, HttpMethod.DELETE})

# Kept in the WSGI environ, which is this request's alone (`g` can outlive one request in tests).
_ENVIRON_KEY = "integrated.http_method"


def current_method() -> HttpMethod | None:
    """This request's method, or None for one outside `HttpMethod` (Flask's per-route
    `methods=[...]` already answers those with a 405). Read once per request."""
    if _ENVIRON_KEY in request.environ:
        return request.environ[_ENVIRON_KEY]
    raw = request.method.upper()
    # The member handed back is picked from the enum, never built from the raw string.
    method = next((member for member in HttpMethod if member.value == raw), None)
    request.environ[_ENVIRON_KEY] = method
    return method


_OTHER_CONTROLS = re.compile(r"[\x00-\x1f\x7f]")


def request_label() -> str:
    """`"POST /teacher/roster"`, safe for one log line: an unknown method reads `OTHER`, and a
    control character in the path is written out (`\\r`, `\\n`, `\\x1b`) instead of forging a line."""
    method = current_method()
    path = request.path.replace("\r", "\\r").replace("\n", "\\n")
    path = _OTHER_CONTROLS.sub(lambda match: f"\\x{ord(match.group()):02x}", path)
    return f"{method.value if method else 'OTHER'} {path}"
