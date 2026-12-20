"""POST /api/skills-check/step: who may call it, what an item reveals, the engine switch, scripted learners."""

from __future__ import annotations

from dataclasses import replace

import pytest
from sqlalchemy import select

from helpers.learning._skill_profile import validate_profile
from models import Learner, LearningSession
from tests.support.app import use_environment
from tests.support.auth import login_as
from tests.support.factories import make_learner, make_teacher
from tests.support.skills_bank import play, seed_bank

pytestmark = pytest.mark.web

STEP = "/api/skills-check/step"


def set_mode(app, monkeypatch, mode):
    monkeypatch.setitem(app.config, "SETTINGS", replace(app.config["SETTINGS"], skills_check_mode=mode))


@pytest.fixture
def opted_in(app, monkeypatch, db_session, school):
    """A learner a teacher switched to the skills check, past the survey but not the placement, with a bank."""
    set_mode(app, monkeypatch, "opt_in")
    seed_bank(db_session)
    learner = make_learner(db_session, school, completed_map_test=False, placement_engine="skills_check",
                           subject_levels={})
    db_session.commit()
    return learner


@pytest.fixture
def events(monkeypatch):
    sent = []
    from routes.api import skills_check

    monkeypatch.setattr(skills_check, "capture_event", lambda user_id, name, properties=None: sent.append((name, properties)))
    return sent


def test_gated_learner_can_call_skills_check_step(client, opted_in):
    login_as(client, opted_in)

    response = client.post(STEP, json={"action": "start"})

    assert response.status_code == 200
    assert response.get_json()["kind"] == "intake"


def test_other_roles_denied(client, app, monkeypatch, db_session, school):
    set_mode(app, monkeypatch, "opt_in")
    login_as(client, make_teacher(db_session, school))

    assert client.post(STEP, json={"action": "start"}).status_code == 403


def test_a_learner_who_has_not_done_the_survey_is_turned_away(client, app, monkeypatch, db_session, school):
    set_mode(app, monkeypatch, "opt_in")
    learner = make_learner(db_session, school, completed_survey=False, completed_map_test=False,
                           placement_engine="skills_check")
    login_as(client, learner)

    assert client.post(STEP, json={"action": "start"}).status_code == 403


def test_unknown_action_is_refused(client, opted_in):
    login_as(client, opted_in)

    assert client.post(STEP, json={"action": "nope"}).status_code == 400


def test_map_engine_stays_legacy_when_mode_off_even_if_learner_opted_in(client, app, monkeypatch, opted_in):
    set_mode(app, monkeypatch, "off")
    login_as(client, opted_in)

    response = client.post(STEP, json={"action": "start"})

    assert response.status_code == 409
    assert response.get_json()["error"] == "engine_unavailable"


def test_a_learner_not_switched_takes_the_legacy_test_under_opt_in(client, app, monkeypatch, db_session, school):
    set_mode(app, monkeypatch, "opt_in")
    seed_bank(db_session)
    login_as(client, make_learner(db_session, school, completed_map_test=False))

    assert client.post(STEP, json={"action": "start"}).status_code == 409


def test_mode_on_is_the_default_for_every_learner(client, app, monkeypatch, db_session, school):
    set_mode(app, monkeypatch, "on")
    seed_bank(db_session)
    login_as(client, make_learner(db_session, school, completed_map_test=False))

    assert client.post(STEP, json={"action": "start"}).status_code == 200


def test_mode_on_lets_a_teacher_switch_a_learner_back_to_the_classic_test(client, app, monkeypatch, db_session, school):
    set_mode(app, monkeypatch, "on")
    seed_bank(db_session)
    login_as(client, make_learner(db_session, school, completed_map_test=False, placement_engine="legacy"))

    assert client.post(STEP, json={"action": "start"}).status_code == 409


def test_audio_unready_falls_back_to_legacy_in_production(client, app, monkeypatch, opted_in, events):
    from helpers.learning import _placement_engine
    from tests.support.storage import FakeBucket, use_fake_storage

    use_environment(app, monkeypatch, "production", gcs_bucket_name="bucket", secret_key="x" * 40)
    use_fake_storage(monkeypatch, FakeBucket(), targets=[_placement_engine])
    _placement_engine._cache.clear()
    login_as(client, opted_in)

    response = client.post(STEP, json={"action": "start"})

    assert response.status_code == 409
    assert ("skills_check_audio_unready", {"ready_ratio": 0.0}) in events


def test_item_payload_has_no_answer_or_tutor_text(client, opted_in):
    login_as(client, opted_in)
    *_, item = _walk_to_first_item(client)

    text = str(item)
    assert item["kind"] == "item"
    assert "answer" not in item and "tutor_text" not in item and "alt" not in text
    assert all(set(o) <= {"value", "glyph", "image_url"} for o in item["options"])
    assert len(item["options"]) == item["options_count"]


def _walk_to_first_item(client):
    answers = {"helper_present": "yes", "scripts": [], "name_writing": "cannot",
               "schooling": "none", "english": "none", "keyboard": "no"}
    body = {"action": "start"}
    for _ in range(12):
        payload = client.post(STEP, json=body).get_json()
        yield payload
        if payload["kind"] == "item":
            return
        if payload["kind"] == "demo":
            body = {"action": "demo_done"}
            continue
        body = {"action": "intake", "intake_step": payload["step"], "intake_value": answers[payload["step"]]}


def test_reload_reserves_the_same_item_in_the_same_order(client, opted_in):
    login_as(client, opted_in)
    *_, first = _walk_to_first_item(client)

    again = client.post(STEP, json={"action": "start"}).get_json()

    assert again["item_id"] == first["item_id"]
    assert again["options"] == first["options"]


def test_answer_for_another_item_is_ignored_and_current_reserved(client, opted_in):
    login_as(client, opted_in)
    *_, first = _walk_to_first_item(client)

    reply = client.post(STEP, json={"action": "answer", "item_id": first["item_id"] + 999, "answer": "a"}).get_json()

    assert reply["item_id"] == first["item_id"]


def test_practice_answer_gets_feedback_and_is_not_scored(client, opted_in):
    login_as(client, opted_in)
    *_, first = _walk_to_first_item(client)
    assert first["practice"] is True

    reply = client.post(STEP, json={"action": "answer", "item_id": first["item_id"], "answer": "b"}).get_json()

    assert reply["kind"] == "practice_feedback"
    assert reply["correct"] is False and reply["answer"] == "a"
    assert reply["next"]["kind"] == "item" and reply["next"]["practice"] is False


def test_tutor_text_only_after_audio_failure_for_pending_item(client, opted_in):
    login_as(client, opted_in)
    *_, first = _walk_to_first_item(client)
    ask = {"item_id": first["item_id"]}

    assert client.post("/api/skills-check/tutor-text", json=ask).status_code == 403
    assert client.post(STEP, json={"action": "audio_failed", **ask}).status_code == 200
    unlocked = client.post("/api/skills-check/tutor-text", json=ask)
    other = client.post("/api/skills-check/tutor-text", json={"item_id": first["item_id"] + 1})

    assert unlocked.get_json() == {"tutor_text": "Say: p"}
    assert other.status_code == 403


def test_bad_intake_value_is_a_400(client, opted_in):
    login_as(client, opted_in)
    client.post(STEP, json={"action": "start"})

    reply = client.post(STEP, json={"action": "intake", "intake_step": "helper_present", "intake_value": "maybe"})

    assert reply.status_code == 400


def test_events_captured_for_start_answer_settle_complete(client, opted_in, events):
    login_as(client, opted_in)

    play(client, lambda skill: True)

    names = {name for name, _ in events}
    assert {"skills_check_started", "skills_check_intake_completed", "skills_check_item_answered",
            "skills_check_skill_settled", "skills_check_part_completed", "skills_check_completed"} <= names
    answered = next(props for name, props in events if name == "skills_check_item_answered")
    assert set(answered) >= {"item_key", "skill", "strand", "is_correct", "response_ms", "practice"}


# --- scripted learners ----------------------------------------------------------------------------


def stored(db_session, learner_id) -> Learner:
    db_session.expire_all()
    return db_session.get(Learner, learner_id)


def test_a_learner_who_knows_nothing_finishes_quickly_with_a_valid_profile(client, db_session, opted_in):
    login_as(client, opted_in)

    responses = play(client, lambda skill: False)

    assert responses[-1]["kind"] == "done"
    learner = stored(db_session, opted_in.id)
    validate_profile(learner.skill_profile)
    skills = (learner.skill_profile or {})["skills"]
    assert skills["en.oral.vocab_core"]["status"] == "not_yet"
    assert skills["en.code.decoding_cvc"]["reason"] == "skipped_prerequisite"
    assert skills["en.phon.syllables"]["reason"] == "needs_oral_english"
    assert learner.completed_map_test and not learner.map_test_deferred
    assert learner.subject_levels == {"English": 1}
    assert (learner.skill_profile or {})["administration"]["parts_done"] == ["words_letters", "numbers"]


def test_a_schooled_latin_reader_is_capped_by_the_budget(client, db_session, opted_in):
    login_as(client, opted_in)

    responses = play(client, lambda skill: True, intake={"scripts": ["Latn"], "english": "sentences", "schooling": "6+"})

    assert responses[-1]["kind"] == "done"
    learner = stored(db_session, opted_in.id)
    validate_profile(learner.skill_profile)
    skills = (learner.skill_profile or {})["skills"]
    assert skills["print.concepts"]["reason"] == "inferred_from_intake"
    assert skills["en.code.letter_sounds"]["status"] == "secure"
    assert skills["num.quantity"]["status"] == "secure"
    assert (learner.skill_profile or {})["administration"]["item_count"] <= 45 + 30
    assert learner.subject_levels["English"] >= 4


def test_a_solo_learner_gets_no_tutor_skills(client, db_session, opted_in):
    login_as(client, opted_in)

    play(client, lambda skill: skill.startswith("num."), intake={"helper_present": "no"})

    skills = (stored(db_session, opted_in.id).skill_profile or {})["skills"]
    assert skills["en.oral.speaking"]["reason"] == "no_tutor"
    assert (stored(db_session, opted_in.id).skill_profile or {})["administration"]["mode"] == "solo"


def test_part_one_opens_the_gate_and_part_two_waits(client, db_session, opted_in):
    login_as(client, opted_in)

    responses = play(client, lambda skill: True, part_two=False, intake={"scripts": ["Latn"]})

    assert responses[-1] == {"kind": "part_done", "part": 1, "can_continue": True,
                             "strengths": responses[-1]["strengths"]}
    learner = stored(db_session, opted_in.id)
    assert learner.completed_map_test and (learner.skill_profile or {})["skills"]["num.quantity"]["reason"] == "part_not_taken"
    assert db_session.scalar(select(LearningSession).filter_by(learner_id=opted_in.id, session_type="skills_check"))
    again = client.post(STEP, json={"action": "start"}).get_json()
    assert again["kind"] == "part_done"
    after = play(client, lambda skill: True, part_two=True, intake={"scripts": ["Latn"]})
    assert after[-1]["kind"] == "done"
    assert not db_session.scalar(select(LearningSession).filter_by(learner_id=opted_in.id, session_type="skills_check"))
    assert (stored(db_session, opted_in.id).skill_profile or {})["administration"]["parts_done"] == ["words_letters", "numbers"]


def test_a_finished_check_answers_done_instead_of_starting_over(client, db_session, opted_in):
    login_as(client, opted_in)
    play(client, lambda skill: True)

    again = client.post(STEP, json={"action": "start"}).get_json()

    assert again["kind"] == "done"
    assert not db_session.scalar(select(LearningSession).filter_by(learner_id=opted_in.id, session_type="skills_check"))


def test_defer_keeps_the_session_and_an_earlier_placement(client, db_session, opted_in):
    opted_in.skill_profile = None
    opted_in.subject_levels = {"English": 4}
    db_session.commit()
    login_as(client, opted_in)
    client.post(STEP, json={"action": "start"})

    reply = client.post(STEP, json={"action": "defer"}).get_json()

    learner = stored(db_session, opted_in.id)
    assert reply["kind"] == "deferred"
    assert learner.completed_map_test and learner.map_test_deferred
    assert db_session.scalar(select(LearningSession).filter_by(learner_id=opted_in.id, session_type="skills_check"))


# --- the teacher's switch -------------------------------------------------------------------------


@pytest.fixture
def teacher_with_learner(client, app, monkeypatch, db_session, school):
    set_mode(app, monkeypatch, "opt_in")
    teacher = make_teacher(db_session, school)
    learner = make_learner(db_session, school, teacher, completed_map_test=False, subject_levels={})
    db_session.commit()
    login_as(client, teacher)
    return teacher, learner


def test_teacher_can_opt_in_unassessed_learner(client, db_session, teacher_with_learner, monkeypatch):
    _, learner = teacher_with_learner
    sent = []
    from routes.teacher import dashboard

    monkeypatch.setattr(dashboard, "capture_event", lambda uid, name, properties=None: sent.append((name, properties)))

    response = client.post(f"/teacher/learners/{learner.id}/placement-engine", data={"engine": "skills_check"})

    assert response.status_code == 302
    assert stored(db_session, learner.id).placement_engine == "skills_check"
    assert ("placement_engine_changed", {"learner_id": learner.id, "engine": "skills_check", "by_role": "teacher"}) in sent


def test_teacher_cannot_opt_in_learner_of_another_teacher(client, db_session, school, teacher_with_learner):
    other = make_learner(db_session, school, make_teacher(db_session, school), completed_map_test=False)

    response = client.post(f"/teacher/learners/{other.id}/placement-engine", data={"engine": "skills_check"})

    assert response.status_code == 403
    assert stored(db_session, other.id).placement_engine is None


def test_teacher_cannot_switch_an_assessed_learner(client, db_session, teacher_with_learner):
    _, learner = teacher_with_learner
    learner.completed_map_test = True
    db_session.commit()

    response = client.post(f"/teacher/learners/{learner.id}/placement-engine", data={"engine": "skills_check"},
                           headers={"X-Requested-With": "XMLHttpRequest"})

    assert response.status_code == 400
    assert stored(db_session, learner.id).placement_engine is None


def test_teacher_can_switch_a_deferred_learner(client, db_session, teacher_with_learner):
    _, learner = teacher_with_learner
    learner.completed_map_test, learner.map_test_deferred = True, True
    db_session.commit()

    client.post(f"/teacher/learners/{learner.id}/placement-engine", data={"engine": "skills_check"})

    assert stored(db_session, learner.id).placement_engine == "skills_check"


def test_teacher_cannot_switch_when_the_skills_check_is_off(client, app, monkeypatch, db_session, teacher_with_learner):
    _, learner = teacher_with_learner
    set_mode(app, monkeypatch, "off")

    response = client.post(f"/teacher/learners/{learner.id}/placement-engine", data={"engine": "skills_check"},
                           headers={"X-Requested-With": "XMLHttpRequest"})

    assert response.status_code == 400


def test_unknown_engine_is_refused(client, teacher_with_learner):
    _, learner = teacher_with_learner

    response = client.post(f"/teacher/learners/{learner.id}/placement-engine", data={"engine": "magic"},
                           headers={"X-Requested-With": "XMLHttpRequest"})

    assert response.status_code == 400


def test_learner_detail_shows_the_switch_only_when_the_mode_allows(client, app, monkeypatch, teacher_with_learner):
    _, learner = teacher_with_learner

    page = client.get(f"/teacher/learners/{learner.id}").get_data(as_text=True)
    assert "Skills check (new)" in page and "Classic map test" in page

    set_mode(app, monkeypatch, "off")
    assert "Skills check (new)" not in client.get(f"/teacher/learners/{learner.id}").get_data(as_text=True)


# --- settings -------------------------------------------------------------------------------------


@pytest.mark.parametrize(("raw", "expected"), [(None, "off"), ("opt_in", "opt_in"), ("ON", "on")])
def test_skills_check_mode_reads_the_environment(raw, expected):
    import os

    from settings import Settings

    environ = {**os.environ, "APP_ENV": "development"}
    environ.pop("SKILLS_CHECK_MODE", None)
    if raw:
        environ["SKILLS_CHECK_MODE"] = raw

    assert Settings.from_env(environ).skills_check_mode == expected


def test_an_unknown_skills_check_mode_stops_the_app():
    import os

    from settings import Settings, SettingsError

    with pytest.raises(SettingsError, match="SKILLS_CHECK_MODE"):
        Settings.from_env({**os.environ, "APP_ENV": "development", "SKILLS_CHECK_MODE": "maybe"})


def test_the_end_screen_names_where_each_strand_starts(client, db_session, app, opted_in, events):
    from tests.support.factories import make_subject, make_topic

    subject = make_subject(db_session)
    make_topic(db_session, subject, title="Sounds start", skills=["en.code.letter_sounds"], strand="code")
    db_session.commit()
    login_as(client, opted_in)

    done = play(client, lambda skill: False)[-1]

    assert done["kind"] == "done"
    assert [s["topic_title"] for s in done["starts"]] == ["Sounds start"]
    assert done["starts"][0]["topic_url"].endswith(f"/learn/topics/{done['starts'][0]['topic_id']}/lessons")
    completed = dict(events)["skills_check_completed"]
    assert completed["start_topic_ids"] == [done["starts"][0]["topic_id"]]
