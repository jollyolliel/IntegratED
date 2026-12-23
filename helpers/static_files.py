"""Long caching for `static/`: every `url_for('static', …)` gains `?v=<content hash>`, and a request
carrying a file's current hash is cached for a year, so a repeat page view asks for nothing. An edited
file gets a new URL. Anything else (no hash, a stale one, a CSS `url()`) revalidates each time."""

from __future__ import annotations

import hashlib
import os
import stat
from functools import lru_cache

from flask import Flask, Response, current_app, request
from flask.sessions import SecureCookieSessionInterface, SessionMixin
from werkzeug.security import safe_join

#: Cached for good under their bare path, with no hash: the @font-face rules ask for that path, so a
#: hashed preload would download each font twice. A changed font needs a new file name.
_FONTS = "fonts/"


@lru_cache(maxsize=1024)
def _digest(path: str, mtime_ns: int, size: int) -> str:
    """The file's content hash; `mtime_ns` and `size` are only there to re-read an edited file."""
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()[:8]


def _content_hash(filename: str) -> str | None:
    """The current hash of `static/<filename>`, or None if that is not a file."""
    path = safe_join(current_app.static_folder or "", filename)
    if path is None:
        return None
    try:
        info = os.stat(path)
    except (OSError, ValueError):
        return None
    return _digest(path, info.st_mtime_ns, info.st_size) if stat.S_ISREG(info.st_mode) else None


class _NoSessionOnStatic(SecureCookieSessionInterface):
    """Flask-Login peeks at the session after every request, which would put `Vary: Cookie` on static
    files: a browser then drops its cached copy whenever any cookie changes, analytics' included."""

    def save_session(self, app: Flask, session: SessionMixin, response: Response) -> None:
        if request.endpoint != "static":
            super().save_session(app, session, response)


def cache_static_response(response: Response) -> None:
    """Mark a static file cacheable for good if it was asked for by its current hash, or is a font."""
    filename = (request.view_args or {}).get("filename", "")
    version = request.args.get("v")
    if response.status_code in (200, 304) and (
        filename.startswith(_FONTS) or (version and version == _content_hash(filename))
    ):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"


def init_static_files(app: Flask) -> None:
    """Hash static URLs, and keep the session off static responses."""
    app.session_interface = _NoSessionOnStatic()

    @app.url_defaults
    def add_content_hash(endpoint: str, values: dict) -> None:
        filename = values.get("filename")
        if endpoint == "static" and filename and not filename.startswith(_FONTS):
            version = _content_hash(filename)
            if version:
                values.setdefault("v", version)
