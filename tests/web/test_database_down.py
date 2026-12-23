"""A database that cannot be reached is an ordinary 500: the error page for a browser, JSON for
API and AJAX callers, however many times the handler's own render fails to reach it."""

from __future__ import annotations

import sqlite3

import pytest

from extensions import db
from tests.support.auth import login_as
from tests.support.html import parse

pytestmark = pytest.mark.web


@pytest.fixture
def database_down(app, monkeypatch):
    """Call it to make every new connection fail; returns the list of attempts."""

    def take_down() -> list[int]:
        attempts: list[int] = []

        def refuse():
            attempts.append(1)
            raise sqlite3.OperationalError("could not connect to server: timeout expired")

        db.session.remove()
        monkeypatch.setattr(db.engine.pool, "connect", refuse)
        return attempts

    return take_down


@pytest.mark.parametrize("signed_in", [False, True])
def test_a_browser_gets_the_styled_error_page(client, db_session, teacher, database_down, signed_in):
    if signed_in:
        login_as(client, teacher)
    attempts = database_down()

    response = client.get("/teacher/" if signed_in else "/schools")

    assert response.status_code == 500
    page = parse(response.get_data(as_text=True))
    assert page.find(cls="error-card")
    assert "http-equiv=\"refresh\"" not in response.get_data(as_text=True)
    assert 0 < len(attempts) <= 3


@pytest.mark.parametrize(("path", "headers"), [
    ("/api/garden", {}),
    ("/schools", {"X-Requested-With": "XMLHttpRequest"}),
])
def test_an_api_or_ajax_caller_gets_json(client, db_session, learner, database_down, path, headers):
    login_as(client, learner)
    database_down()

    response = client.get(path, headers=headers)

    assert response.status_code == 500
    assert response.get_json()["error"] == "An unexpected error occurred."
    assert "timeout expired" not in response.get_data(as_text=True)


def test_health_says_503_while_the_database_is_down(client, db_session, database_down):
    database_down()

    assert client.get("/health").status_code == 503
