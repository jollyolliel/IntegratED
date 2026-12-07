"""The whole placement test (helpers/learning/_placement_test.py): start, answer, next, finish, defer.

The staircase itself is tested in test_placement.py; these are the rules around it that used to be
reachable only over HTTP — the cap, double submits, ADR 0002 (the session is deleted on finish) and
ADR 0004 (finishing clears a deferral).
"""

import pytest
from sqlalchemy import func, select

from models import LearningSession
from tests.support.factories import make_learner, make_map_question, make_subject

pytestmark = pytest.mark.unit


@pytest.fixture
def placement(app):
    from helpers.learning import _placement_test as module

    with app.app_context():
        yield module


@pytest.fixture
def learner(db_session, school, teacher):
    return make_learner(db_session, school, teacher, completed_map_test=False, subject_levels={})


@pytest.fixture
def scale(db_session):
    subject = make_subject(db_session, name="Placement English")
    for level in range(1, 6):
        for n in range(6):
            make_map_question(db_session, subject, level=level, question_text=f"L{level} Q{n}")
    db_session.commit()
    return subject


def _sessions(db_session):
    return db_session.scalar(select(func.count()).select_from(LearningSession).filter_by(session_type="placement"))


def test_starting_twice_reuses_the_one_placement_session(placement, db_session, learner, scale):
    first, created = placement.start(learner)
    again, created_again = placement.start(learner)

    assert (created, created_again) == (True, False)
    assert first.id == again.id
    assert _sessions(db_session) == 1


def test_starting_with_no_placement_questions_is_refused(placement, db_session, learner):
    with pytest.raises(LookupError):
        placement.start(learner)


def test_the_same_answer_submitted_twice_counts_once(placement, db_session, learner, scale):
    session, _ = placement.start(learner)
    question = placement.next_question(session)[0]

    first = placement.grade(session, question.id, "yes")
    second = placement.grade(session, question.id, "yes")

    assert first is not None and first["correct"] is True
    assert second is None
    assert session.count == 1


def test_the_test_stops_at_the_question_cap(placement, db_session, learner, scale):
    session, _ = placement.start(learner)
    session.count = placement.MAX_QUESTIONS

    question, reason = placement.next_question(session)

    assert question is None
    assert reason == "limit_reached"


def test_finishing_saves_levels_clears_a_deferral_and_deletes_the_session(placement, db_session, learner, scale):
    learner.map_test_deferred = True
    session, _ = placement.start(learner)
    db_session.flush()

    levels = placement.finish(learner, session)
    db_session.commit()

    assert learner.completed_map_test is True
    assert learner.map_test_deferred is False
    assert learner.subject_levels == levels and scale.name in levels
    assert _sessions(db_session) == 0


def test_deferring_marks_the_gate_passed_without_inventing_a_level(placement, db_session, learner):
    placement.defer(learner)

    assert learner.completed_map_test is True
    assert learner.map_test_deferred is True
    assert learner.subject_levels == {}


def test_answering_every_question_right_runs_to_a_finish(placement, db_session, learner, scale):
    session, _ = placement.start(learner)
    reason = None
    for _ in range(placement.MAX_QUESTIONS + 1):
        question, reason = placement.next_question(session)
        if question is None:
            break
        placement.grade(session, question.id, question.answer)

    assert reason in {"converged", "limit_reached"}
    assert placement.MIN_QUESTIONS <= session.count <= placement.MAX_QUESTIONS
