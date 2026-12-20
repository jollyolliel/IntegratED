"""The skills profile card on the teacher's learner page and the volunteer's partner page."""

from __future__ import annotations

import pytest

from helpers.learning._skill_sample import sample_profile
from helpers.utils import utcnow_naive
from routes import volunteer as volunteer_routes
from routes.teacher import dashboard as teacher_routes
from tests.support.assertions import assert_denied, assert_success
from tests.support.auth import login_as
from tests.support.factories import make_learner, make_teacher

pytestmark = pytest.mark.web

LEGACY_BANNER = "From the old map test. Low confidence"


def _detail(client, learner):
    return assert_success(client.get(f"/teacher/learners/{learner.id}")).get_data(as_text=True)


def test_teacher_learner_detail_shows_profile_card_for_profiled_learner(client, db_session, pair):
    learner = pair["learner"]
    learner.skill_profile = sample_profile(utcnow_naive())
    learner.subject_levels = {"English": 2}
    db_session.commit()

    body = _detail(client, learner)

    assert "Skills profile" in body
    assert "Letter sounds" in body
    assert "Strengths outside the path" in body
    assert "دری" not in body  # home languages are for matching, not the profile card
    assert LEGACY_BANNER not in body
    assert "Total Hours Learned" in body


def test_teacher_learner_detail_shows_legacy_banner_for_old_placement(client, db_session, pair):
    learner = pair["learner"]
    learner.subject_levels = {"English": 3}
    db_session.commit()

    body = _detail(client, learner)

    assert "Skills profile" in body
    assert LEGACY_BANNER in body
    assert "Letter sounds: Secure, low confidence" in body
    assert "Reading short words: Emerging, low confidence" in body
    assert "Money and prices: not checked" in body


def test_teacher_learner_detail_keeps_levels_block_when_no_profile(client, db_session, pair):
    learner = pair["learner"]
    learner.subject_levels = {"English Grammar": 4}
    db_session.commit()

    body = _detail(client, learner)

    assert "Skills profile" not in body
    assert "English Grammar" in body


def test_card_marks_low_confidence_with_a_shape_not_only_colour(client, db_session, pair):
    learner = pair["learner"]
    learner.subject_levels = {"English": 3}
    db_session.commit()

    assert "border-dashed" in _detail(client, learner)


def test_volunteer_partner_page_shows_profile_card(client, db_session, pair):
    learner, volunteer = pair["learner"], pair["volunteer"]
    learner.skill_profile = sample_profile(utcnow_naive())
    db_session.commit()
    login_as(client, volunteer)

    body = assert_success(client.get("/volunteer/my-partner")).get_data(as_text=True)

    assert "Skills profile" in body
    assert "Letter sounds" in body


def test_volunteer_cannot_see_another_volunteers_learner_profile(client, db_session, pair):
    other = make_learner(db_session, pair["school"], pair["teacher"], name="Zed")
    other.skill_profile = sample_profile(utcnow_naive())
    db_session.commit()
    login_as(client, pair["volunteer"])

    body = assert_success(client.get(f"/volunteer/my-partner?learner={other.id}")).get_data(as_text=True)

    assert "Skills profile" not in body
    assert "Zed" not in body


def test_another_teacher_cannot_open_the_learner_page(client, db_session, pair):
    stranger = make_teacher(db_session, pair["school"])
    login_as(client, stranger)

    assert_denied(client.get(f"/teacher/learners/{pair['learner'].id}"))


def _record_events(monkeypatch, module):
    events = []
    monkeypatch.setattr(module, "capture_event", lambda uid, name, properties=None: events.append((name, properties)))
    return events


def test_profile_viewed_event_captured_for_a_teacher(client, db_session, pair, monkeypatch):
    events = _record_events(monkeypatch, teacher_routes)
    learner = pair["learner"]
    learner.subject_levels = {"English": 3}
    db_session.commit()

    _detail(client, learner)

    viewed = [props for name, props in events if name == "skills_profile_viewed"]
    assert viewed == [
        {"viewer_role": "teacher", "learner_id": learner.id, "source": "teacher_detail", "profile_source": "legacy"}
    ]


def test_profile_viewed_event_captured_for_a_volunteer(client, db_session, pair, monkeypatch):
    events = _record_events(monkeypatch, volunteer_routes)
    learner = pair["learner"]
    learner.skill_profile = sample_profile(utcnow_naive())
    db_session.commit()
    login_as(client, pair["volunteer"])

    client.get("/volunteer/my-partner")

    viewed = [props for name, props in events if name == "skills_profile_viewed"]
    assert viewed == [
        {
            "viewer_role": "volunteer",
            "learner_id": learner.id,
            "source": "volunteer_partner",
            "profile_source": "skills_check",
        }
    ]


def test_no_profile_event_when_the_learner_has_no_profile(client, db_session, pair, monkeypatch):
    events = _record_events(monkeypatch, teacher_routes)
    learner = pair["learner"]
    learner.subject_levels = {}
    learner.completed_map_test = False
    db_session.commit()

    _detail(client, learner)

    assert "skills_profile_viewed" not in [name for name, _ in events]


# ── next steps from the profile read against the path (M5) ───────────────────


def _stored(learner, db_session):
    learner.skill_profile = sample_profile(utcnow_naive())
    db_session.commit()


def test_card_lists_next_steps_with_the_topic_that_teaches_them(client, db_session, pair):
    from tests.support.factories import make_lesson, make_subject, make_topic

    course = make_subject(db_session, name="English: First Steps")
    topic = make_topic(db_session, course, title="Sounds s,a,t,p,i,n", level=1,
                       skills=["en.code.letter_sounds"], targets=list("satpin"), strand="code")
    make_lesson(db_session, topic, title="Sounds lesson")
    _stored(pair["learner"], db_session)

    body = _detail(client, pair["learner"])

    assert "Next steps" in body
    assert "Start letter sounds at set 1: p." in body
    assert "Sounds s,a,t,p,i,n" in body


def test_card_says_no_lesson_yet_for_letters_the_path_does_not_teach(client, db_session, pair):
    _stored(pair["learner"], db_session)  # no topic is tagged, so no letter has a lesson

    body = _detail(client, pair["learner"])

    assert "No lesson yet: practise with your helper" in body


def test_volunteer_sees_the_same_next_steps(client, db_session, pair):
    _stored(pair["learner"], db_session)
    login_as(client, pair["volunteer"])

    body = assert_success(client.get("/volunteer/my-partner")).get_data(as_text=True)

    assert "Next steps" in body and "Start letter sounds at set 1: p." in body


def test_a_learner_placed_by_the_old_test_gets_no_next_steps(client, db_session, pair):
    pair["learner"].subject_levels = {"English": 3}
    db_session.commit()

    assert "Next steps" not in _detail(client, pair["learner"])
