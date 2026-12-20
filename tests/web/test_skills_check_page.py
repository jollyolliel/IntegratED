"""The learner's skills-check page: which engine /learner/map serves, the helper briefing, the Numbers card.

The page is a thin renderer of what POST /api/skills-check/step answers; what it needs from the server
is the shell, the strings of the keys the API names, and the right gate.
"""

from __future__ import annotations

import html
from dataclasses import replace

import pytest

from tests.support.assertions import assert_redirects_to, assert_success
from tests.support.auth import login_as
from tests.support.factories import make_learner
from tests.support.skills_bank import play, seed_bank

pytestmark = pytest.mark.web


def _mode(app, monkeypatch, mode):
    monkeypatch.setitem(app.config, "SETTINGS", replace(app.config["SETTINGS"], skills_check_mode=mode))


@pytest.fixture
def new_learner(app, monkeypatch, db_session, school):
    """A learner a teacher switched to the skills check, who has not taken a placement yet."""
    _mode(app, monkeypatch, "opt_in")
    seed_bank(db_session)
    learner = make_learner(db_session, school, completed_map_test=False, placement_engine="skills_check", subject_levels={})
    db_session.commit()
    return learner


@pytest.fixture
def part_one_done(client, new_learner):
    """The same learner after Part 1, standing behind the open gate with Numbers waiting."""
    login_as(client, new_learner)
    play(client, lambda skill: True, part_two=False)
    return new_learner


def test_map_page_renders_skills_check_shell_for_opted_in_learner(client, new_learner):
    login_as(client, new_learner)

    body = assert_success(client.get("/learner/map")).get_data(as_text=True)

    for marker in ['id="skills-check"', "/api/skills-check/step", "/api/skills-check/tutor-text",
                   'id="sc-intake"', 'id="sc-item"', 'id="tutor-sheet"', 'id="skill-option-template"',
                   "window.SkillOptions", "window.WordBuild", "window.ReadAloud", "skills_check"]:
        assert marker in body
    assert "/api/map/question" not in body
    assert "Assessment in Progress" not in body


def test_map_page_stays_classic_for_a_learner_who_was_not_switched(client, app, monkeypatch, db_session, school):
    _mode(app, monkeypatch, "opt_in")
    seed_bank(db_session)
    login_as(client, make_learner(db_session, school, completed_map_test=False))

    body = assert_success(client.get("/learner/map")).get_data(as_text=True)

    assert "/api/map/question" in body
    assert 'id="skills-check"' not in body


def test_the_kill_switch_serves_the_classic_page_even_to_a_switched_learner(client, app, monkeypatch, new_learner):
    _mode(app, monkeypatch, "off")
    login_as(client, new_learner)

    body = assert_success(client.get("/learner/map")).get_data(as_text=True)

    assert "/api/map/question" in body


def test_the_page_carries_the_words_for_every_key_the_api_names(client, new_learner):
    login_as(client, new_learner)

    body = assert_success(client.get("/learner/map")).get_data(as_text=True)
    body = html.unescape(body).replace("\\u0027", "'")  # the strings travel as JSON in a script

    for text in ["Are you sitting with your learner now?", "Which of these can your learner read?",
                 "I don't know", "Said it", "Take a break", "You know lots of English words!", "No school"]:
        assert text in body


def test_the_page_speaks_in_the_learners_ui_language_not_in_english(client, new_learner):
    login_as(client, new_learner)
    with client.session_transaction() as session:
        session["ui_lang"] = "ar"

    body = assert_success(client.get("/learner/map")).get_data(as_text=True)

    assert 'dir="rtl"' in body
    assert "learner.skills_check.intake.helper_present" in body  # the key the API names is in the page's strings


def test_a_finished_learner_is_sent_to_the_dashboard(client, db_session, school, app, monkeypatch):
    _mode(app, monkeypatch, "opt_in")
    seed_bank(db_session)
    done = make_learner(db_session, school, completed_map_test=True, placement_engine="skills_check")
    login_as(client, done)

    assert_redirects_to(client.get("/learner/map"), "/learner/")


def test_a_learner_with_numbers_waiting_can_open_the_page_again(client, part_one_done):
    body = assert_success(client.get("/learner/map")).get_data(as_text=True)

    assert 'id="skills-check"' in body


def test_map_intro_shows_helper_briefing_for_skills_check(client, new_learner):
    login_as(client, new_learner)

    body = assert_success(client.get("/learner/map-intro")).get_data(as_text=True)

    for text in ["Helper, before you start", "Don&#39;t say or mouth the answer.", "One try per question. Mark it straight away.",
                 "&#39;Not sure&#39; is fine.", "&#39;I don&#39;t know&#39; is OK to tap."]:
        assert text in body or text.replace("&#39;", "'") in body
    assert 'href="/learner/map"' in body


def test_map_intro_has_no_helper_briefing_for_the_classic_test(client, db_session, school, app, monkeypatch):
    _mode(app, monkeypatch, "opt_in")
    login_as(client, make_learner(db_session, school, completed_map_test=False))

    body = assert_success(client.get("/learner/map-intro")).get_data(as_text=True)

    assert "Helper, before you start" not in body


def test_dashboard_shows_numbers_check_card_when_part_two_pending(client, part_one_done):
    body = assert_success(client.get("/learner/")).get_data(as_text=True)

    assert "Numbers check" in body
    assert "5 minutes with your helper." in body
    assert 'href="/learner/map"' in body


def test_dashboard_has_no_numbers_check_card_without_a_pending_part_two(client, app, monkeypatch, db_session, school):
    _mode(app, monkeypatch, "opt_in")
    seed_bank(db_session)
    login_as(client, make_learner(db_session, school, completed_map_test=True, placement_engine="skills_check"))

    body = assert_success(client.get("/learner/")).get_data(as_text=True)

    assert "Numbers check" not in body


def test_the_numbers_card_goes_once_numbers_are_done(client, new_learner):
    login_as(client, new_learner)
    play(client, lambda skill: True)

    body = assert_success(client.get("/learner/")).get_data(as_text=True)

    assert "Numbers check" not in body


def test_sound_check_and_interface_lines_are_in_the_audio_manifest():
    from helpers.audio_cache import SPOKEN_UI_KEYS

    for key in ["sound_check", "dont_know", "practice_good", "practice_try", "part_done_title", "done_title",
                "strength_words", "strength_letters", "strength_reading", "strength_numbers", "slow_down"]:
        assert f"learner.skills_check.{key}" in SPOKEN_UI_KEYS
