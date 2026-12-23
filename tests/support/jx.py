"""jx fixtures: the components in tests/fixtures/jx/, and one-line component renders."""

from __future__ import annotations

from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "jx"


COMPONENTS = Path(__file__).resolve().parents[2] / "templates" / "components"


def imports(*names: str) -> str:
    """`{#import #}` lines for shared components, found in any layer by their snake-case file:
    `imports("Button")` → `{#import "components/base/button.jx" as Button #}`."""
    lines = []
    for name in names:
        file = "".join(f"_{c.lower()}" if c.isupper() else c for c in name).lstrip("_") + ".jx"
        (path,) = COMPONENTS.rglob(file)
        lines.append(f'{{#import "components/{path.relative_to(COMPONENTS).as_posix()}" as {name} #}}')
    return "".join(lines)


@pytest.fixture(scope="session")
def jx_fixtures(app):
    """The app's catalog, with the components of tests/fixtures/jx/ added by file name (`page.jx`)."""
    catalog = app.extensions["jx"]
    catalog.add_folder(FIXTURES)
    return catalog


@pytest.fixture
def render_component(app, jx_fixtures):
    """`render_component("components/base/button.jx", variant="sky")` → HTML, rendered in a request under
    `app.testing`, so a disallowed prop value raises ValueError (`clay_check`)."""
    from helpers.render import render_template

    def render(component: str, /, **props) -> str:
        with app.test_request_context("/"):
            return render_template(component, **props)

    return render


@pytest.fixture
def render_jx(app, jx_fixtures):
    """`render_jx('{#import "components/base/button.jx" as Button #}<Button variant="sky">Go</Button>')` → HTML.

    A `.jx` source rendered as a page (context-processor values as globals, `props` as props) in a
    request to `path` under `app.testing`, so a disallowed prop value raises. `user` is signed in
    and `lang` is the session's UI language for the render."""
    from flask import session
    from flask_login import login_user

    from helpers.render import template_globals

    def render(source: str, /, path: str = "/", user=None, lang=None, **props) -> str:
        with app.test_request_context(path):
            if user is not None:
                login_user(user)
            if lang is not None:
                session["ui_lang"] = lang
            return str(jx_fixtures.render_string(source, globals=template_globals(), **props))

    return render

