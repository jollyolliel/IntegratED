"""The light re-check over HTTP: the learner's page and API, the lesson gate, and who may ask for one."""

from __future__ import annotations

from datetime import timedelta

import pytest

from helpers.utils import utcnow_naive
from models import Learner
from tests.support.assertions import assert_denied, assert_success
from tests.support.auth import login_as
from tests.support.factories import (
    make_learner,
    make_lesson,
    make_subject,
    make_teacher,
    make_topic,
)
from tests.support.skills_bank import seed_bank

pytestmark = pytest.mark.web

RECHECK = "/api/skills-check/recheck"


def _profile(days_ago=20):
    checked = (utcnow_naive() - timedelta(days=days_ago)).isoformat(timespec="seconds")
    return {
        "schema_version": 2, "taxonomy_version": "2027.1", "language": "en", "updated_at": checked,
        "administration": {"mode": "tutor", "source": "skills_check", "completed_at": checked},
        "intake": {},
        "skills": {
            "en.code.letter_sounds": {"status": "emerging", "confidence": "medium", "basis": "tested", "reason": "emerging_band"},
            "en.num.number_words": {"status": "emerging", "confidence": "medium", "basis": "tested", "reason": "emerging_band"},
        },
    }


@pytest.fixture
def away(db_session, school):
    """A learner whose check is 20 days old and who has done nothing since."""
    seed_bank(db_session)
    learner = make_learner(db_session, school, skill_profile=_profile(), placement_engine="skills_check")
    db_session.commit()
    return learner


@pytest.fixture
def events(monkeypatch):
    sent = []
    from routes.api import skills_check

    monkeypatch.setattr(skills_check, "capture_event", lambda user_id, name, properties=None: sent.append((name, properties)))
    return sent


def test_learner_away_for_two_weeks_gets_a_short_check_and_the_card_date_moves(client, db_session, away, events):
    login_as(client, away)
    response = client.post(RECHECK, json={"action": "start"})
    payload = response.get_json()
    assert response.status_code == 200, payload
    asked = 0
    while payload["kind"] == "item":
        assert payload["practice"] is False and payload["content_type"] != "tutor_check"
        assert "answer" not in payload
        asked += 1
        payload = client.post(RECHECK, json={"action": "answer", "item_id": payload["item_id"], "answer": "a"}).get_json()
        assert "kind" in payload, (asked, payload)

    assert payload["kind"] == "done"
    assert 0 < asked <= 8
    db_session.expire_all()
    learner = db_session.get(Learner, away.id)
    stamp = learner.skill_profile["administration"]["rechecked_at"]
    assert stamp.startswith(utcnow_naive().date().isoformat())
    names = [name for name, _ in events]
    assert names[0] == "skills_recheck_started" and names[-1] == "skills_recheck_completed"
    # Done: nothing is owed any more.
    assert client.post(RECHECK, json={"action": "start"}).status_code == 409


def test_a_learner_with_a_fresh_check_owes_no_recheck(client, db_session, school):
    seed_bank(db_session)
    learner = make_learner(db_session, school, skill_profile=_profile(days_ago=1))
    login_as(client, learner)
    assert client.post(RECHECK, json={"action": "start"}).status_code == 409


def test_map_page_serves_the_quick_check_and_a_lesson_waits_for_it(client, db_session, away):
    topic = make_topic(db_session, make_subject(db_session))
    make_lesson(db_session, topic)
    login_as(client, away)

    page = assert_success(client.get("/learner/map")).get_data(as_text=True)
    lessons = client.get(f"/learner/learn/topics/{topic.id}/lessons")

    assert "Quick check" in page
    assert lessons.status_code == 302 and lessons.headers["Location"].endswith("/learner/map")


def test_later_lets_the_learner_into_the_lesson_for_today(client, db_session, away):
    topic = make_topic(db_session, make_subject(db_session))
    make_lesson(db_session, topic)
    login_as(client, away)

    assert client.post(RECHECK, json={"action": "defer"}).get_json() == {"kind": "deferred"}

    assert client.get(f"/learner/learn/topics/{topic.id}/lessons").status_code == 200


def test_teacher_can_request_a_recheck_for_own_learner_only(client, db_session, pair):
    learner = pair["learner"]
    learner.skill_profile = _profile(days_ago=1)
    other = make_learner(db_session, pair["school"], make_teacher(db_session, pair["school"]), skill_profile=_profile(days_ago=1))
    db_session.commit()

    assert client.post(f"/teacher/learners/{learner.id}/recheck").status_code == 302
    assert_denied(client.post(f"/teacher/learners/{other.id}/recheck"))

    db_session.expire_all()
    assert "recheck_requested_at" in db_session.get(Learner, learner.id).skill_profile["administration"]
    assert "recheck_requested_at" not in db_session.get(Learner, other.id).skill_profile["administration"]


def test_volunteer_can_request_recheck_only_for_own_learner(client, db_session, pair):
    learner, volunteer = pair["learner"], pair["volunteer"]
    learner.skill_profile = _profile(days_ago=1)
    stranger = make_learner(db_session, pair["school"], pair["teacher"], skill_profile=_profile(days_ago=1))
    db_session.commit()
    login_as(client, volunteer)

    assert client.post("/volunteer/my-partner/recheck", data={"learner": learner.id}).status_code == 302
    assert_denied(client.post("/volunteer/my-partner/recheck", data={"learner": stranger.id}))

    db_session.expire_all()
    assert "recheck_requested_at" in db_session.get(Learner, learner.id).skill_profile["administration"]
    assert "recheck_requested_at" not in db_session.get(Learner, stranger.id).skill_profile["administration"]


def test_volunteer_is_asked_whether_the_start_was_right_after_two_lessons(client, db_session, pair, monkeypatch):
    learner, volunteer = pair["learner"], pair["volunteer"]
    learner.skill_profile = _profile(days_ago=1)
    db_session.commit()
    login_as(client, volunteer)
    assert "Was the starting point right?" not in client.get("/volunteer/my-partner").get_data(as_text=True)

    learner.completed_lesson_ids = [1, 2]
    db_session.commit()
    assert "Was the starting point right?" in client.get("/volunteer/my-partner").get_data(as_text=True)

    sent = []
    from routes import volunteer as volunteer_routes

    monkeypatch.setattr(volunteer_routes, "capture_event", lambda user_id, name, properties=None: sent.append((name, properties)))
    assert client.post("/volunteer/my-partner/start-feedback", data={"learner": learner.id, "fit": "hard"}).status_code == 302
    assert client.post("/volunteer/my-partner/start-feedback", data={"learner": learner.id, "fit": "nope"}).status_code == 400
    assert sent[0][0] == "skills_start_feedback_given" and sent[0][1]["fit"] == "hard"
