"""The skills check around the database: one session per learner, resume, gate, finish, defer."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select

from extensions import db
from helpers.learning import _skills_check as engine
from helpers.learning import _skills_check_test as check
from helpers.learning._skill_profile import validate_profile
from models import LearningSession
from tests.support.skills_bank import seed_bank

pytestmark = pytest.mark.unit

NOW = datetime(2027, 2, 3, 10, 0)


@pytest.fixture
def bank(db_session):
    seed_bank(db_session)


@pytest.fixture
def untested(learner, db_session):
    learner.completed_map_test = False
    learner.subject_levels = {}
    db_session.commit()
    return learner


def through_intake(session, **overrides):
    values = {"helper_present": "yes", "home_languages": ["prs"], "scripts": ["Latn"], "name_writing": "slow",
              "schooling": "3-5", "english": "words", "keyboard": "a_bit", **overrides}
    state = check.load_state(session)
    while state["phase"] == "intake":
        check.record_intake(session, state["intake_step"], values[state["intake_step"]], NOW)
        state = check.load_state(session)


def current(session, seed=1):
    """The next step, with the item row it serves (the check is past intake)."""
    adv = check.advance(session, NOW, random.Random(seed))
    assert adv.row is not None
    return adv


def answer_current(session, *, right=True):
    row = current(session).row
    payload = {"item_id": row.id}
    if row.content_type == "tutor_check":
        payload["tutor_mark"] = "yes" if right else "no"
    elif row.content_type == "word_build":
        payload["tiles"] = ["c", "a", "t"] if right else ["t"]
    else:
        payload["answer"] = "a" if right else "b"
    return check.answer(session, payload, NOW)


def finish(session, *, right=True):
    for _ in range(300):
        adv = check.advance(session, NOW, random.Random(1))
        if adv.step["kind"] in ("part_done", "done"):
            return adv
        answer_current(session, right=right)
    raise AssertionError("no end")


def count_sessions(learner):
    return db.session.scalar(select(func.count(LearningSession.id)).filter_by(learner_id=learner.id, session_type="skills_check"))


def test_start_creates_one_session_per_learner(bank, untested):
    first, created = check.start(untested, NOW)
    again, created_again = check.start(untested, NOW)

    assert created and not created_again and first.id == again.id
    assert count_sessions(untested) == 1


def test_reload_reserves_pending_item(bank, untested):
    session, _ = check.start(untested, NOW)
    through_intake(session)

    first = current(session, 1)
    again = current(session, 99)

    assert first.row.id == again.row.id


def test_answer_for_non_pending_item_is_ignored(bank, untested):
    session, _ = check.start(untested, NOW)
    through_intake(session)
    adv = current(session, 1)

    ignored = check.answer(session, {"item_id": adv.row.id + 1, "answer": "a"}, NOW)
    twice = (check.answer(session, {"item_id": adv.row.id, "answer": "a"}, NOW),
             check.answer(session, {"item_id": adv.row.id, "answer": "a"}, NOW))

    assert ignored.ignored
    assert not twice[0].ignored and twice[1].ignored


def test_state_survives_a_reload_of_the_session_row(bank, untested, db_session):
    session, _ = check.start(untested, NOW)
    through_intake(session)
    answer_current(session)
    db_session.commit()
    db_session.expire_all()

    state = check.load_state(db_session.get(LearningSession, session.id))

    assert state["phase"] == "part1" and state["seen_item_ids"]


def test_finish_part_one_opens_gate_and_writes_partial_profile(bank, untested):
    session, _ = check.start(untested, NOW)
    through_intake(session)

    assert finish(session).step["kind"] == "part_done"
    profile, events = check.finish_part(untested, session, 1, NOW)

    validate_profile(profile)
    assert untested.completed_map_test and not untested.map_test_deferred
    assert profile["skills"]["num.quantity"]["reason"] == "part_not_taken"
    assert profile["administration"]["parts_done"] == ["words_letters"]
    assert [name for name, _ in events] == ["skills_check_part_completed"]
    assert count_sessions(untested) == 1


def test_finish_part_twice_writes_once(bank, untested):
    session, _ = check.start(untested, NOW)
    through_intake(session)
    finish(session)
    first, _ = check.finish_part(untested, session, 1, NOW)

    second, events = check.finish_part(untested, session, 1, NOW)

    assert events == [] and second["administration"]["item_count"] == first["administration"]["item_count"]


def test_finish_part_before_it_ended_is_refused(bank, untested):
    session, _ = check.start(untested, NOW)
    through_intake(session)

    with pytest.raises(ValueError):
        check.finish_part(untested, session, 1, NOW)


def test_finish_part_two_merges_and_deletes_session(bank, untested):
    session, _ = check.start(untested, NOW)
    through_intake(session)
    finish(session)
    check.finish_part(untested, session, 1, NOW)
    part_one_items = untested.skill_profile["administration"]["item_count"]
    check.continue_to_part_two(session)

    assert finish(session).step["kind"] == "done"
    profile, events = check.finish_part(untested, session, 2, NOW)

    assert profile["skills"]["num.quantity"]["status"] == "secure"
    assert profile["administration"]["parts_done"] == ["words_letters", "numbers"]
    assert profile["administration"]["item_count"] > part_one_items
    assert profile["intake"]["home_languages"] == ["prs"]
    assert {name for name, _ in events} == {"skills_check_part_completed", "skills_check_completed"}
    assert count_sessions(untested) == 0


def test_finish_writes_projected_subject_levels(bank, untested):
    untested.subject_levels = {"English Grammar": 3}
    session, _ = check.start(untested, NOW)
    through_intake(session)
    finish(session)

    profile, _ = check.finish_part(untested, session, 1, NOW)

    from helpers.learning._skill_profile import project_level

    assert untested.subject_levels == {"English Grammar": 3, "English": project_level(profile)}


def test_defer_keeps_session_and_existing_levels(bank, untested):
    untested.subject_levels = {"English": 4}
    untested.skill_profile = {"keep": "me"}
    session, _ = check.start(untested, NOW)
    through_intake(session)

    events = check.defer(untested, session)

    assert untested.completed_map_test and untested.map_test_deferred
    assert untested.subject_levels == {"English": 4}
    assert events[0][0] == "skills_check_deferred"
    assert count_sessions(untested) == 1


def test_defer_without_a_profile_clears_levels_like_the_legacy_test(bank, untested):
    untested.subject_levels = {"English": 4}

    check.defer(untested, None)

    assert untested.subject_levels == {}


def test_stale_session_restarts_current_skill_only(bank, untested):
    session, _ = check.start(untested, NOW)
    through_intake(session)
    for _ in range(6):
        answer_current(session)
    before = check.load_state(session)
    current = before["current"]["skill"]

    adv = check.advance(session, NOW + timedelta(days=30), random.Random(1))

    after = check.load_state(session)
    assert set(before["results"]) <= set(after["results"])
    assert adv.step["kind"] == "item"
    assert after["current"]["skill"] == current
    assert after["current"]["n"] == 0


def test_tutor_text_is_released_only_after_a_failure_is_recorded(bank, untested):
    session, _ = check.start(untested, NOW)
    through_intake(session)
    adv = current(session, 1)

    assert check.tutor_text(session, adv.row.id) is None
    assert check.record_audio_failure(session, adv.row.id)
    assert check.tutor_text(session, adv.row.id) == adv.row.tutor_text
    assert check.tutor_text(session, adv.row.id + 1) is None


def test_a_pruned_pending_item_is_replaced_not_stuck(bank, untested, db_session):
    session, _ = check.start(untested, NOW)
    through_intake(session)
    adv = current(session, 1)
    db_session.delete(adv.row)
    db_session.commit()

    again = current(session, 1)

    assert again.step["kind"] == "item" and again.row.id != adv.row.id


def test_grading_each_content_type(bank):
    from models import SkillsCheckItem

    mc = SkillsCheckItem(content_type="multiple_choice", answer="a")
    build = SkillsCheckItem(content_type="word_build", answer="cat")
    tutor = SkillsCheckItem(content_type="tutor_check")
    grammar = SkillsCheckItem(content_type="open_answer", answer="She is")

    assert check.grade(mc, {"answer": "a"}) and not check.grade(mc, {"answer": "b"}) and not check.grade(mc, {})
    assert check.grade(build, {"tiles": ["c", "a", "t"]}) and not check.grade(build, {"tiles": ["t", "a", "c"]})
    assert check.grade(tutor, {"tutor_mark": "yes"}) and not check.grade(tutor, {"tutor_mark": "unsure"})
    assert check.grade(grammar, {"answer": "  she   IS "})
    assert engine.PART1_QUEUE
