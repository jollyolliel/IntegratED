"""Finishing a lesson feeds its first-try results into the learner's skills profile."""

from __future__ import annotations

from datetime import datetime

import pytest

from helpers.learning._skills import LETTERS
from tests.support.assertions import assert_success
from tests.support.factories import make_lesson, make_question, make_subject, make_topic

pytestmark = pytest.mark.web

LS = "en.code.letter_sounds"


def _profile(**letters):
    items = {letter: letters.get(letter, "untested") for letter in LETTERS}
    return {
        "schema_version": 2, "taxonomy_version": "2027.1", "language": "en", "updated_at": "2027-02-01T09:00:00",
        "administration": {"mode": "tutor", "source": "skills_check", "parts_done": ["words_letters", "numbers"]},
        "intake": {}, "skills": {LS: {"status": "emerging", "confidence": "medium", "basis": "tested", "items": items}},
    }


@pytest.fixture
def letter_lesson(db_session):
    subject = make_subject(db_session)
    topic = make_topic(db_session, subject, skills=[LS], targets=["s", "a"], strand="code")
    lesson = make_lesson(db_session, topic)
    s = make_question(db_session, subject, topic, lesson, question_text="Which says s?", skill=LS, target="s")
    a = make_question(db_session, subject, topic, lesson, question_text="Which says a?", skill=LS, target="a")
    return lesson, s, a


def _answer(client, lesson, question, user_answer):
    return client.post("/api/quiz/validate-answer",
                       json={"question_id": question.id, "user_answer": user_answer, "lesson_id": lesson.id})


def _complete(client, lesson):
    return assert_success(client.post(f"/api/lesson/{lesson.id}/completion", json={"correct_count": 2}))


def test_completing_a_lesson_stamps_first_try_results_on_the_profile(client, db_session, authenticated_learner, letter_lesson):
    lesson, s, a = letter_lesson
    authenticated_learner.skill_profile = _profile(s="not_yet", a="likely")
    db_session.commit()

    _answer(client, lesson, s, "yes")  # first try right
    _answer(client, lesson, a, "no")   # first try wrong
    _answer(client, lesson, a, "yes")
    _complete(client, lesson)

    db_session.expire_all()
    entry = authenticated_learner.skill_profile["skills"][LS]
    assert entry["items"]["s"] == "likely"  # not yet, then right first try
    today = datetime.now().date().isoformat()
    assert entry["days"]["s"]["ok"] == [today] or len(entry["days"]["s"]["ok"]) == 1
    assert len(entry["days"]["a"]["miss"]) == 1 and not entry["days"]["a"]["ok"]
    assert entry["lesson_days"][next(iter(entry["lesson_days"]))] == [1, 2]


def test_a_learner_with_no_stored_profile_is_left_alone(client, db_session, authenticated_learner, letter_lesson):
    lesson, s, a = letter_lesson
    authenticated_learner.skill_profile = None
    db_session.commit()

    _answer(client, lesson, s, "yes")
    _answer(client, lesson, a, "yes")
    _complete(client, lesson)

    db_session.expire_all()
    assert authenticated_learner.skill_profile is None


def test_untagged_questions_change_nothing(client, db_session, authenticated_learner):
    subject = make_subject(db_session)
    topic = make_topic(db_session, subject)
    lesson = make_lesson(db_session, topic)
    question = make_question(db_session, subject, topic, lesson)
    profile = _profile(s="likely")
    authenticated_learner.skill_profile = profile
    db_session.commit()

    _answer(client, lesson, question, "yes")
    _complete(client, lesson)

    db_session.expire_all()
    assert authenticated_learner.skill_profile == profile


def test_a_repeat_completion_with_the_log_gone_does_not_count_twice(client, db_session, authenticated_learner, letter_lesson):
    lesson, s, a = letter_lesson
    authenticated_learner.skill_profile = _profile(s="not_yet")
    db_session.commit()
    _answer(client, lesson, s, "yes")
    _answer(client, lesson, a, "yes")
    _complete(client, lesson)
    db_session.expire_all()
    first = authenticated_learner.skill_profile

    _complete(client, lesson)  # a double submit: the log is cleared, so nothing is scored again

    db_session.expire_all()
    assert authenticated_learner.skill_profile == first


def test_update_profile_from_lesson_on_two_days_makes_a_likely_letter_known(db_session):
    from helpers.learning._lesson_evidence import update_profile_from_lesson
    from tests.support.factories import make_learner

    learner = make_learner(db_session, skill_profile=_profile(s="likely"))

    update_profile_from_lesson(learner, [(LS, "s", True)], now=datetime(2027, 2, 3, 10))
    assert learner.skill_profile["skills"][LS]["items"]["s"] == "likely"
    update_profile_from_lesson(learner, [(LS, "s", True)], now=datetime(2027, 2, 4, 10))

    assert learner.skill_profile["skills"][LS]["items"]["s"] == "known"
