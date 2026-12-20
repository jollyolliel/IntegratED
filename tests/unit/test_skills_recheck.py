"""The light re-check: when it is owed, which items it asks, and how little it moves a status."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from extensions import db
from helpers.learning import _skills_recheck as recheck
from models import LearningSession, SkillsCheckItem
from tests.support.factories import make_learner

pytestmark = pytest.mark.unit

NOW = datetime(2027, 3, 1, 10, 0)
SOUNDS = "en.code.letter_sounds"
CVC = "en.code.decoding_cvc"


def _profile(checked="2027-02-20T09:00:00", seen=(), **skills):
    entries = {
        skill_id: {"status": status, "confidence": "medium", "basis": "tested", "reason": "pass"}
        for skill_id, status in skills.items()
    }
    return {
        "schema_version": 2, "taxonomy_version": "2027.1", "language": "en", "updated_at": checked,
        "administration": {"mode": "tutor", "source": "skills_check", "completed_at": checked,
                           "seen_item_ids": list(seen)},
        "intake": {}, "skills": entries,
    }


def _items(db_session, skill, count=4, **fields):
    rows = []
    for n in range(count):
        row = SkillsCheckItem(
            item_key=f"{skill}.{n}.{fields.get('content_type', 'mc')}", skill=skill, difficulty=n + 1,
            content_type=fields.get("content_type", "multiple_choice"), prompt="p", tutor_text="t",
            options=[{"value": "a"}, {"value": "b"}], answer="a", practice=fields.get("practice", False),
        )
        db_session.add(row)
        rows.append(row)
    db_session.commit()
    return rows


def _session_at(db_session, learner, when, kind="quiz"):
    row = LearningSession(learner_id=learner.id, session_type=kind, subject_state={}, asked_ids=[], history=[])
    db_session.add(row)
    db_session.commit()
    row.updated_at = when
    db_session.commit()


def test_recheck_triggered_after_14_days_inactivity(db_session):
    learner = make_learner(db_session, skill_profile=_profile(checked="2027-01-25T09:00:00", **{SOUNDS: "emerging"}))
    _session_at(db_session, learner, NOW - timedelta(days=15))
    assert recheck.pending(learner, NOW) == "inactive"


def test_active_learner_with_a_recent_check_owes_nothing(db_session):
    learner = make_learner(db_session, skill_profile=_profile(**{SOUNDS: "emerging"}))
    _session_at(db_session, learner, NOW - timedelta(days=2))
    assert recheck.pending(learner, NOW) is None


def test_a_check_six_weeks_old_is_owed_even_if_active(db_session):
    learner = make_learner(db_session, skill_profile=_profile(checked="2027-01-10T09:00:00", **{SOUNDS: "emerging"}))
    _session_at(db_session, learner, NOW - timedelta(days=1))
    assert recheck.pending(learner, NOW) == "stale"


def test_a_learner_without_a_skills_check_profile_owes_nothing(db_session):
    assert recheck.pending(make_learner(db_session, skill_profile=None), NOW) is None


def test_a_request_is_owed_until_the_recheck_is_done(db_session):
    learner = make_learner(db_session, skill_profile=_profile(**{SOUNDS: "emerging"}))
    assert recheck.request(learner, NOW)
    assert recheck.pending(learner, NOW) == "requested"
    assert recheck.request(make_learner(db_session, skill_profile=None), NOW) is False


def test_later_waits_until_tomorrow(db_session):
    learner = make_learner(db_session, skill_profile=_profile(**{SOUNDS: "emerging"}))
    recheck.request(learner, NOW)
    recheck.defer_today(learner, NOW)
    assert recheck.pending(learner, NOW) is None
    assert recheck.pending(learner, NOW + timedelta(days=1)) == "requested"


def test_recheck_uses_unseen_items(db_session):
    rows = _items(db_session, SOUNDS, 6)
    seen = [r.id for r in rows[:4]]
    learner = make_learner(db_session, skill_profile=_profile(seen=seen, **{SOUNDS: "emerging"}))

    session = recheck.start(learner, NOW)

    assert session is not None

    assert session is not None
    asked = session.subject_state["recheck"]["items"]
    assert set(asked) == {rows[4].id, rows[5].id}


def test_recheck_never_asks_tutor_or_practice_items(db_session):
    _items(db_session, SOUNDS, 3, content_type="tutor_check")
    _items(db_session, CVC, 3, practice=True)
    learner = make_learner(db_session, skill_profile=_profile(**{SOUNDS: "emerging"}))
    assert recheck.start(learner, NOW) is None


def test_recheck_asks_at_most_eight_items_and_includes_a_secure_skill(db_session):
    skills = ["en.code.letter_sounds", "en.code.decoding_cvc", "en.code.decoding_digraphs", "en.code.sight_words", "en.oral.vocab_core"]
    for skill in skills:
        _items(db_session, skill, 3)
    learner = make_learner(db_session, skill_profile=_profile(**{
        "en.code.letter_sounds": "emerging", "en.code.decoding_cvc": "emerging",
        "en.code.decoding_digraphs": "not_yet", "en.code.sight_words": "secure", "en.oral.vocab_core": "secure"}))

    session = recheck.start(learner, NOW)

    assert session is not None

    asked = {db_session.get(SkillsCheckItem, i).skill for i in session.subject_state["recheck"]["items"]}
    assert len(session.subject_state["recheck"]["items"]) <= recheck.MAX_ITEMS
    assert asked & {"en.code.sight_words", "en.oral.vocab_core"}


def _run(db_session, learner, rights):
    session = recheck.start(learner, NOW)
    assert session is not None
    for item_id, right in zip(session.subject_state["recheck"]["items"], rights, strict=True):
        assert recheck.answer(session, {"item_id": item_id, "answer": "a" if right else "b"}) is right
    return recheck.finish(learner, session, NOW + timedelta(minutes=2))


def test_recheck_updates_only_touched_skills(db_session):
    _items(db_session, SOUNDS, 3)
    learner = make_learner(db_session, skill_profile=_profile(**{SOUNDS: "emerging", CVC: "secure"}))
    before = learner.skill_profile["skills"][CVC]

    done = _run(db_session, learner, [True, True])

    skills = learner.skill_profile["skills"]
    assert skills[SOUNDS]["status"] == "secure" and done.raised == [SOUNDS]
    assert skills[CVC] == before
    assert learner.skill_profile["administration"]["rechecked_at"] == "2027-03-01T10:02:00"
    assert recheck.session_for(learner) is None


def test_mixed_answers_leave_the_status_and_two_wrong_lower_it_one_level(db_session):
    _items(db_session, SOUNDS, 3)
    learner = make_learner(db_session, skill_profile=_profile(**{SOUNDS: "emerging"}))
    assert _run(db_session, learner, [True, False]).raised == []
    assert learner.skill_profile["skills"][SOUNDS]["status"] == "emerging"

    learner2 = make_learner(db_session, skill_profile=_profile(**{SOUNDS: "secure"}))
    done = _run(db_session, learner2, [False, False])
    assert done.lowered == [SOUNDS]
    assert learner2.skill_profile["skills"][SOUNDS]["status"] == "emerging"


def test_double_submit_of_an_answer_is_ignored(db_session):
    rows = _items(db_session, SOUNDS, 3)
    learner = make_learner(db_session, skill_profile=_profile(**{SOUNDS: "emerging"}))
    session = recheck.start(learner, NOW)
    assert session is not None
    first = session.subject_state["recheck"]["items"][0]
    assert recheck.answer(session, {"item_id": first, "answer": "a"}) is True
    assert recheck.answer(session, {"item_id": first, "answer": "a"}) is None
    assert len(session.subject_state["recheck"]["answers"]) == 1
    assert rows
    with pytest.raises(ValueError):
        recheck.finish(learner, session, NOW)
    db.session.rollback()
