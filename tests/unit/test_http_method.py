"""The typed request-method helper in `helpers/http_method.py`."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.unit


# ── HttpMethod ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def test_each_member_round_trips_through_its_string(name):
    from helpers.http_method import HttpMethod

    member = HttpMethod(name)
    assert member == name
    assert str(member) == name
    assert HttpMethod[name] is member


def test_the_write_methods_are_exactly_the_ones_the_csrf_guard_refused_before():
    from helpers.http_method import HttpMethod

    assert {m.value for m in HttpMethod if m.is_write} == {"POST", "PUT", "PATCH", "DELETE"}
    assert {m.value for m in HttpMethod if m.is_safe} == {"GET", "HEAD", "OPTIONS"}
    assert all(m.is_safe != m.is_write for m in HttpMethod)


# ── current_method ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("GET", "GET"),
        ("POST", "POST"),
        ("post", "POST"),
        ("Delete", "DELETE"),
        ("PROPFIND", None),
        ("TRACE", None),
        ("", None),
        ("GET\r\nX: y", None),
        (" GET", None),
    ],
)
def test_the_request_method_maps_to_its_member_or_none(app, raw, expected):
    from helpers.http_method import HttpMethod, current_method

    with app.test_request_context("/"):
        from flask import request

        request.method = raw  # noqa: TID251 - forging the raw value the helper reads
        result = current_method()
        if expected is None:
            assert result is None
        else:
            assert result is HttpMethod(expected)


def test_the_method_is_read_once_per_request(app):
    from helpers.http_method import HttpMethod, current_method

    with app.test_request_context("/", method="POST"):
        from flask import request

        assert current_method() is HttpMethod.POST
        request.method = "DELETE"  # noqa: TID251 - a later change must not be seen
        assert current_method() is HttpMethod.POST

    with app.test_request_context("/", method="GET"):
        assert current_method() is HttpMethod.GET


# ── request_label ────────────────────────────────────────────────────────────


def test_the_label_is_the_method_and_the_path(app):
    from helpers.http_method import request_label

    with app.test_request_context("/teacher/roster", method="POST"):
        assert request_label() == "POST /teacher/roster"


def test_an_unknown_method_is_labelled_other(app):
    from helpers.http_method import request_label

    with app.test_request_context("/x", method="PROPFIND"):
        assert request_label() == "OTHER /x"


@pytest.mark.parametrize(
    "path",
    [
        "/a%0D%0AFAKE%20LOG%20LINE",
        "/a%0Ab",
        "/tab%09here",
        "/esc%1B[31mred",
        "/nul%00byte",
        "/del%7F",
    ],
)
def test_the_label_never_carries_a_control_character(app, path):
    from helpers.http_method import request_label

    with app.test_request_context(path, method="GET"):
        label = request_label()
    assert not any(ord(c) < 0x20 or ord(c) == 0x7F for c in label)
    assert label.startswith("GET /")


def test_a_forged_line_break_is_written_out_not_dropped(app):
    from helpers.http_method import request_label

    with app.test_request_context("/a%0D%0Ab", method="GET"):
        assert request_label() == "GET /a\\r\\nb"


def test_a_second_request_under_the_same_app_context_reads_its_own_method(app):
    from helpers.http_method import HttpMethod, current_method

    with app.app_context():
        with app.test_request_context("/", method="POST"):
            assert current_method() is HttpMethod.POST
        with app.test_request_context("/", method="GET"):
            assert current_method() is HttpMethod.GET
