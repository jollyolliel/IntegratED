"""helpers/render.py: `.jx` pages render through the jx catalog with the app's context."""

from __future__ import annotations

from datetime import date

import pytest
from flask import session

from helpers.render import render_template

pytestmark = pytest.mark.web


def test_a_jx_page_renders_its_props_escaped(app, jx_fixtures):
    with app.test_request_context("/"):
        html = render_template("page.jx", title="<script>alert(1)</script>")

    assert "<h1>&lt;script&gt;alert(1)&lt;/script&gt;</h1>" in html
    assert "<script>" not in html


def test_context_processor_values_reach_a_nested_component(app, jx_fixtures):
    with app.test_request_context("/"):
        html = render_template("page.jx", title="x")

    assert '<section data-dir="ltr" data-signed-in="False">Home</section>' in html


def test_a_nested_component_sees_rtl_in_arabic(app, jx_fixtures):
    with app.test_request_context("/"):
        session["ui_lang"] = "ar"
        html = render_template("page.jx", title="x")

    assert 'data-dir="rtl"' in html
    assert ">Home<" not in html


def test_a_route_value_wins_over_a_context_processor_value_of_the_same_name(app, jx_fixtures):
    # Flask's rule for `.html`: the route's context overrides the context processors'.
    with app.test_request_context("/"):
        html = render_template("echo.jx", ui_lang="from-the-route")

    assert "<p>from-the-route</p>" in html


def test_tojson_writes_what_flasks_json_can_and_escapes_markup(render_jx):
    html = render_jx("{#def value #}{{ value | tojson }}", value={"on": date(2026, 1, 2), "tag": "</script>"})

    assert html == '{"on": "Fri, 02 Jan 2026 00:00:00 GMT", "tag": "\\u003c/script\\u003e"}'


def test_the_list_filters(render_jx):
    source = '{#def rows #}{{ ["a", "", none, "b"] | select | join(" ") }}/{{ (rows | first_with("id", 2)).name }}/'
    html = render_jx(source + '{{ rows | first_with("id", 9) }}/{{ "%.1f" | format(2.25) }}', rows=[
        {"id": 1, "name": "x"}, {"id": 2, "name": "<y>"},
    ])

    assert html == "a b/&lt;y&gt;/None/2.2"
