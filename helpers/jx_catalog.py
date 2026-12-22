"""The jx component catalog, built without importing `main`.

Tests, `jx.tools.check_all()` and the Docker build use it with no secrets and no seeding;
`create_app()` builds the same catalog.

jx compiles each `.jx` to a Python module with the native compiler its wheel ships. The modules go
to `COMPILED`: the Docker build fills it, and in dev a page whose sources changed is compiled again
when it renders. Run `python -m helpers.jx_catalog` to compile everything.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Collection, Iterable
from pathlib import Path
from typing import Any

import jx
from flask import current_app, has_app_context
from flask.json import dumps
from heroicons.jinja import heroicon_outline
from jinja2.utils import htmlsafe_json_dumps
from jx.runtime import getattr_
from markupsafe import Markup

from helpers.clay_primitives import COMPONENTS, ICON_FLIP_RTL, ICON_SIZES

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"

#: Where the compiled modules go (git-ignored).
COMPILED = ROOT / ".jx-compiled"

#: The page-domain stylesheets in static/css/pages/ a `<Page styles="...">` may link.
STYLE_PARTIALS = tuple(sorted(path.stem for path in (ROOT / "static/css/pages").glob("*.css")))


def clay_check(component: str, prop: str, value, allowed: Collection, default):
    """`value` when it's in `allowed`; otherwise `default`, logged — or a ValueError under `app.testing`."""
    if value in allowed:
        return value
    choices = f" (one of: {', '.join(map(str, allowed))})" if len(allowed) <= 10 else ""
    message = f"<{component}> {prop}={value!r} is not allowed{choices}"
    if has_app_context() and current_app.testing:
        raise ValueError(message)
    logger.warning("%s; falling back to %r", message, default)
    return default


def prop(component: str, name: str, value=None):
    """A component's `name` prop: its declared default when unset, else `value` via `clay_check`."""
    spec = COMPONENTS[component].props[name]
    if value is None:
        return spec.default
    return clay_check(component, name, value, spec.allowed, spec.default)


def look(component: str, name: str, value, part: str) -> str:
    """What `value` of a component's `name` prop renders in its `part` table (`Prop.looks`): the
    prop's default when unset; a value the table leaves out goes through `clay_check`."""
    spec = COMPONENTS[component].props[name]
    table = spec.looks[part]
    fallback = spec.default if spec.default in table else next(iter(table))
    value = clay_check(component, name, spec.default if value is None else value, tuple(table), fallback)
    return table[value]


#: Checked on every icon render, so a set rather than the registry's ~300-name tuple.
_ICON_NAMES = frozenset(COMPONENTS["Icon"].props["name"].allowed)


def icon(name: str, size: str | None = None, **attrs) -> Markup:
    """A heroicons outline SVG, stroke 2, sized by class; horizontal arrows mirror in RTL. Extra
    `attrs` land on the `<svg>`, a `class` after the size classes."""
    props = COMPONENTS["Icon"].props
    size = props["size"].default if size is None else size
    checked_name = clay_check("Icon", "name", name, _ICON_NAMES, props["name"].default)
    checked_size = clay_check("Icon", "size", size, props["size"].allowed, props["size"].default)
    if checked_name is None:
        return Markup("")
    classes = ICON_SIZES[checked_size] + (" icon-flip-rtl" if checked_name in ICON_FLIP_RTL else "")
    extra = attrs.pop("class", "")
    attrs["class"] = f"{classes} {extra}".strip()
    return Markup(heroicon_outline(checked_name, size=None, stroke_width="2", **attrs))


def _format(value: str, *args: Any) -> str:
    """`"%.2f" | format(x)`: printf-style, as in Jinja."""
    return value % args


def _select(values: Iterable) -> list:
    """The truthy ones of `values`: `[a, b if c] | select | join(" ")`."""
    return [value for value in values if value]


def _first_with(items: Iterable, attribute: str, value: Any) -> Any:
    """The first of `items` whose `attribute` equals `value`, or None."""
    return next((item for item in items if getattr_(item, attribute, None) == value), None)


def _tojson(value: Any) -> Markup:
    """Flask's `tojson`. jx's own cannot write what the app's JSON provider can (dates, decimals)."""
    return htmlsafe_json_dumps(value, dumps=dumps)


# The next two import on first use: compiling the templates needs only a filter's name, and these
# load the models and the markdown stack.
def _announcement_body(value: dict[str, Any] | None) -> Markup:
    from helpers.announcements import announcement_body

    return announcement_body(value)


def _markdown(value: str | None) -> str:
    from helpers.utils import render_markdown

    return render_markdown(value)


#: What a `.jx` file can use besides jx's own filters.
FILTERS: dict[str, Callable] = {
    "announcement_body": _announcement_body,
    "first_with": _first_with,
    "format": _format,
    "markdown": _markdown,
    "select": _select,
    "tojson": _tojson,
}


def build_catalog(*, auto_reload: bool = True) -> jx.Catalog:
    """Every `.jx` is named by its path under templates/, in imports and in render calls."""
    return jx.Catalog(
        TEMPLATES, auto_reload=auto_reload, output=COMPILED, filters=FILTERS,
        clay_check=clay_check, icon=icon, look=look, prop=prop, style_partials=STYLE_PARTIALS,
    )


if __name__ == "__main__":
    build_catalog().compile()
