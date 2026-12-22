"""`render_template` for both template kinds: `.jx` through the jx catalog, the rest through Flask."""

from __future__ import annotations

from typing import Any

import flask
from flask import current_app


def template_globals() -> dict[str, Any]:
    """What every component sees undeclared: Flask's template globals, then the context processors'."""
    values: dict[str, Any] = {}
    current_app.update_template_context(values)
    return {**current_app.jinja_env.globals, **values}


def render_template(template_name: str, /, **context: Any) -> str:
    """`context` is a `.jx` page's props; any other name goes to Flask unchanged."""
    if not template_name.endswith(".jx"):
        return flask.render_template(template_name, **context)
    return current_app.extensions["jx"].render(template_name, globals=template_globals(), **context)
