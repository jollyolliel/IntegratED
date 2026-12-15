"""Gaps found by auditing pages against checklist.design: footer, 404, login, settings, empty states.

Each test names the checklist item it covers, so a later change that drops one says which promise broke.
"""

from __future__ import annotations

import dataclasses
from datetime import UTC, datetime

import pytest

from tests.support.auth import login_as
from tests.support.factories import make_school, make_teacher
from tests.support.html import parse

pytestmark = pytest.mark.web


@pytest.fixture
def configure(app, monkeypatch):
    def apply(**changes):
        monkeypatch.setitem(app.config, "SETTINGS", dataclasses.replace(app.config["SETTINGS"], **changes))

    return apply


def _footer(client, path="/about"):
    return parse(client.get(path).get_data(as_text=True)).find("footer")


def _having(root, tag=None, **attrs):
    """Every `tag` under `root` carrying each attr (`True` = present, anything else = that value)."""
    return [
        element for element in root.find_all(tag)
        if all(name in element.attrs if want is True else element.attrs.get(name) == want for name, want in attrs.items())
    ]


def _hrefs(root):
    return [a.attrs.get("href") for a in root.find_all("a")]


# ── Website › Footer ─────────────────────────────────────────────────────────


def test_the_footer_logo_links_back_to_the_homepage(client, db_session):
    [logo] = _having(_footer(client), "a", **{"data-footer-home": True})

    assert logo.attrs["href"] == "/"
    assert "IntegratED" in logo.all_text


def test_the_footer_copyright_shows_the_current_year(client, db_session):
    text = _footer(client).all_text

    assert f"© {datetime.now(UTC).year} IntegratED" in text


def test_the_footer_offers_a_contact_link_when_an_email_is_configured(client, db_session, configure):
    configure(contact_email="hello@example.test")

    assert "mailto:hello@example.test" in _hrefs(_footer(client))


def test_the_footer_has_no_contact_link_without_a_configured_email(client, db_session, configure):
    configure(contact_email="")

    assert not any((href or "").startswith("mailto:") for href in _hrefs(_footer(client)))


# ── Website › 404 ────────────────────────────────────────────────────────────


def test_the_404_page_suggests_other_pages_to_visit(client, db_session):
    response = client.get("/no-such-page")
    hrefs = _hrefs(parse(response.get_data(as_text=True)).find("main"))

    assert response.status_code == 404
    for path in ["/", "/about", "/schools", "/news"]:
        assert path in hrefs


def test_the_404_help_line_links_to_the_contact_email_when_configured(client, db_session, configure):
    configure(contact_email="hello@example.test")

    main = parse(client.get("/no-such-page").get_data(as_text=True)).find("main")

    assert "mailto:hello@example.test" in _hrefs(main)


# ── Web app › Login ──────────────────────────────────────────────────────────


def test_the_login_page_says_what_to_do_about_a_forgotten_password(client, db_session):
    page = parse(client.get("/login").get_data(as_text=True))
    [hint] = _having(page, id="password-forgot-hint")
    [password] = _having(page, "input", id="password")

    assert "teacher" in hint.all_text.lower()
    assert "password-forgot-hint" in password.attrs["aria-describedby"]


def test_a_failed_sign_in_keeps_the_username_so_only_the_password_is_retyped(client, db_session, learner):
    client.post("/login", data={"username": f"  {learner.username} ", "password": "wrong"})

    [field] = _having(parse(client.get("/login").get_data(as_text=True)), "input", id="username")

    assert field.attrs.get("value") == learner.username


def test_the_kept_username_is_shown_once_and_then_forgotten(client, db_session, learner):
    client.post("/login", data={"username": learner.username, "password": "wrong"})
    client.get("/login")

    [field] = _having(parse(client.get("/login").get_data(as_text=True)), "input", id="username")

    assert not field.attrs.get("value")


def test_the_kept_username_is_escaped(client, db_session):
    client.post("/login", data={"username": '"><script>x</script>', "password": "wrong"})

    body = client.get("/login").get_data(as_text=True)

    assert "<script>x</script>" not in body


# ── Web app › Settings / Flows › Saving changes ─────────────────────────────


def test_settings_says_google_manages_the_email_only_once(client, db_session, authenticated_teacher):
    body = client.get("/settings").get_data(as_text=True)

    assert body.count("Managed by Google") == 1


def test_the_settings_save_buttons_wait_for_a_change(client, db_session, authenticated_teacher):
    page = parse(client.get("/settings").get_data(as_text=True))
    [form] = [f for f in _having(page, "form", **{"data-save-on-change": True}) if _having(f, "input", value="update_profile")]
    [submit] = _having(form, "button", type="submit")

    assert "disabled" in submit.attrs


# ── Web app › Empty State ────────────────────────────────────────────────────


def test_an_empty_roster_shows_an_icon_a_heading_and_a_way_to_invite_people(client, db_session):
    teacher = make_teacher(db_session, make_school(db_session))
    login_as(client, teacher)

    page = parse(client.get("/teacher/people").get_data(as_text=True))
    empties = page.find_all("div", "empty-state")

    assert len(empties) == 2
    for empty in empties:
        assert empty.find_all("svg")
        assert empty.find_all("h3")
        assert _hrefs(empty) == ["/teacher/#invite-code"]


def test_a_search_with_no_results_offers_a_way_to_clear_it(client, db_session, authenticated_teacher):
    page = parse(client.get("/teacher/people").get_data(as_text=True))

    for marker in ["data-empty-learners", "data-empty-volunteers"]:
        [no_match] = _having(page, **{marker: True})
        assert _having(no_match, "button", **{"data-clear-search": True})


def test_the_dashboard_invite_code_section_is_a_link_target(client, db_session, authenticated_teacher):
    page = parse(client.get("/teacher/").get_data(as_text=True))

    assert _having(page, id="invite-code")


def test_a_successful_sign_in_forgets_the_kept_username(client, db_session, learner):
    client.post("/login", data={"username": learner.username, "password": "wrong"})
    client.post("/login", data={"username": learner.username, "password": "Password1!"})
    client.get("/logout")

    [field] = _having(parse(client.get("/login").get_data(as_text=True)), "input", id="username")

    assert not field.attrs.get("value")
