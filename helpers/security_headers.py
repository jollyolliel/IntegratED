"""Browser security headers on every response, and the cookie flags production needs.

No full Content-Security-Policy yet: pages carry inline scripts and load two CDN libraries, so a
script policy needs its own pass. `frame-ancestors` is the part that is safe now: it stops another
site framing an admin page under a click (worksheet PDFs are framed by this site's own pages).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flask import Response

    from settings import Settings

__all__ = ["add_security_headers", "cookie_config"]

#: One year; Cloud Run serves only HTTPS, so production never needs plain HTTP again.
HSTS_MAX_AGE = 31_536_000

_ALWAYS = {
    "X-Frame-Options": "SAMEORIGIN",
    "Content-Security-Policy": "frame-ancestors 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


def cookie_config(settings: Settings) -> dict[str, bool]:
    """Flask config making the session and remember-me cookies HTTPS-only in production.

    Development and previews keep them sendable over plain http://localhost.

    Args:
        settings (Settings): The app's settings.

    Returns:
        dict[str, bool]: Config keys to apply.
    """
    secure = settings.is_production
    return {"SESSION_COOKIE_SECURE": secure, "REMEMBER_COOKIE_SECURE": secure}


def add_security_headers(response: Response) -> Response:
    """`after_request` hook: set the headers above, never overriding one a route already set.

    Args:
        response (Response): The outgoing response.

    Returns:
        Response: The same response, with the headers added.
    """
    from settings import get_settings

    for name, value in _ALWAYS.items():
        response.headers.setdefault(name, value)
    if get_settings().is_production:
        response.headers.setdefault("Strict-Transport-Security", f"max-age={HSTS_MAX_AGE}")
    return response
