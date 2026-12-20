"""The skills check over HTTP. The check itself is `helpers.learning._skills_check_test`.

One endpoint, `POST /api/skills-check/step`, takes an `action` and always answers with what to show
next, so the page never has to track where it is: the answer to the item it was just shown, an intake
answer, or nothing on the first call (which starts or resumes the check). Answers and tutor text are
never in a scored item's payload: the answer key stays on the server, and the helper's text is released
only once an item's audio has been reported as failed (a learner who can read must not find the
answer in the page). The one exception is a `demo`: the first practice item of each look (photo or
glyph tiles, by option count) is sent with its answer so the page can show a hand choosing it; it
scores nothing. One commit per call; analytics events are sent after it.
"""

import random
from typing import Any

from flask import jsonify, request, url_for

from extensions import db
from helpers.analytics import capture_event
from helpers.audio_cache import audio_url, ipa_url
from helpers.current_user import current_learner as current_user
from helpers.learning import _skills_check as engine
from helpers.learning import _skills_check_test as check
from helpers.learning import _skills_recheck as recheck
from helpers.learning import get_recommended_starts
from helpers.learning._placement_engine import engine_decision
from helpers.learning._skills import SCRIPTS
from models import LearningSession, SkillsCheckItem
from routes.api import learner_api

_ACTIONS = {
    "start", "intake", "answer", "demo_done", "pause", "continue", "no_tutor", "audio_failed",
    "audio_failed_skip", "defer",
}
_PREFIX = "learner.skills_check.intake."
#: One card per script on the helper's "which can they read" screen: a common word in that script.
_SCRIPT_SAMPLES = {"Arab": "سلام", "Latn": "bus", "Cyrl": "дом", "Ethi": "ሰላም", "Beng": "বাড়ি", "Deva": "घर"}
_ENUM_STEPS = {
    "name_writing": ("fluent", "slow", "cannot"),
    "schooling": ("none", "1-2", "3-5", "6+"),
    "english": ("none", "words", "sentences", "conversation"),
    "keyboard": ("yes", "a_bit", "no"),
}


def _session() -> LearningSession | None:
    return db.session.scalar(
        db.select(LearningSession).filter_by(learner_id=current_user.id, session_type="skills_check")
    )


def _content_url(key: str) -> str:
    return url_for("learner.content_file", key=key)


def _option(option: dict[str, Any]) -> dict[str, Any]:
    """An option as the page needs it: no alt text (it would announce the answer), no answer flag."""
    shown: dict[str, Any] = {"value": option["value"]}
    if option.get("glyph"):
        shown["glyph"] = option["glyph"]
    if option.get("image"):
        shown["image_url"] = _content_url(option["image"])
    return shown


def _progress(state: dict[str, Any]) -> dict[str, int]:
    part = state["part"]
    names = engine.PART1_QUEUE if part == 1 else engine.PART2_QUEUE
    return {"part": part, "skills_done": sum(1 for s in names if s in state["results"]), "skills_total": len(names)}


def _item_payload(session: LearningSession, row: SkillsCheckItem, practice: bool, state: dict[str, Any]) -> dict[str, Any]:
    options = [_option(o) for o in (row.options or [])]
    # The order is shuffled per learner and item, so a reload shows the same grid.
    random.Random(f"{session.id}:{row.id}").shuffle(options)
    tiles = list(row.tiles or [])
    random.Random(f"{session.id}:{row.id}:t").shuffle(tiles)
    if row.prompt_audio:
        prompt_audio_url: str | None = _content_url("content/audio/" + row.prompt_audio)
    elif row.prompt_ipa:
        prompt_audio_url = ipa_url(row.prompt_ipa)
    else:
        prompt_audio_url = audio_url(row.prompt)
    stimulus = None
    if row.stimulus:
        stimulus = {"glyph": row.stimulus["glyph"]} if row.stimulus.get("glyph") else {
            "image_url": _content_url(row.stimulus["image"])}
    return {
        "kind": "item", "item_id": row.id, "content_type": row.content_type, "practice": practice,
        "skill": row.skill, "prompt_audio_url": prompt_audio_url, "options": options,
        "options_count": len(options), "stimulus": stimulus,
        "criterion": row.criterion if row.content_type == "tutor_check" else None,
        "tiles": tiles or None, "slots": len(row.answer or "") if row.content_type == "word_build" else None,
        "progress": _progress(state),
    }


def _intake_payload(step: str, state: dict[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {"kind": "intake", "step": step, "helper_text_key": _PREFIX + step, "multi": False}
    if step == "helper_present":
        payload["choices"] = [{"value": "yes", "label_key": _PREFIX + "yes"}, {"value": "no", "label_key": _PREFIX + "no"}]
    elif step == "scripts":
        payload.update(multi=True, max=len(SCRIPTS), choices=[
            {"value": code, "sample": sample} for code, sample in _SCRIPT_SAMPLES.items()
        ], none_label_key=_PREFIX + "scripts_none")
    else:
        payload["choices"] = [{"value": v, "label_key": _label_key(step, v)} for v in _ENUM_STEPS[step]]
    done, total = engine.intake_progress(state)
    payload["progress"] = {"done": done, "total": total}
    return payload


def _label_key(step: str, value: str) -> str:
    suffix = {"name_writing": f"skills.intake.writing_{value}", "schooling": "skills.intake.schooling_" + value.replace("-", "_").replace("+", "_plus")}
    return suffix.get(step, f"{_PREFIX}{step}_{value}" if step == "english" else f"{_PREFIX}{value}")


def _starts() -> list[dict[str, Any]]:
    """Where each strand starts for this learner, as links the end screen can show (up to three)."""
    return [
        {"topic_id": s["topic_id"], "topic_title": s["topic_title"], "strand": s["strand"],
         "topic_url": url_for("learner.learner_topic_lessons", topic_id=s["topic_id"])}
        for s in get_recommended_starts(current_user)[:3]
    ]


def _strengths(profile: Any) -> list[str]:
    return check.strengths(profile)


def _respond(session: LearningSession, adv: check.Advance, events: check.Events) -> tuple[dict[str, Any], check.Events]:
    """The payload for what `adv` says to show; finishes a part that has just ended (writing the profile)."""
    state = check.load_state(session)
    step = adv.step
    events = [*events, *adv.events]
    if step["kind"] == "intake":
        return _intake_payload(step["step"], state), events
    if step["kind"] == "item" and adv.row is not None:
        payload = _item_payload(session, adv.row, step["practice"], state)
        payload["nudge"] = adv.nudge
        if check.needs_demo(session, adv.row):
            # The one place an answer leaves the server before it is given: a demonstration shows it.
            payload.update(kind="demo", format=check.demo_format(adv.row), answer=adv.row.answer)
        return payload, events
    part = 1 if step["kind"] == "part_done" else 2
    profile, more = check.finish_part(current_user, session, part)
    events += more
    strengths = _strengths(profile)
    if part == 1:
        return {"kind": "part_done", "part": 1, "can_continue": True, "strengths": strengths}, events
    return {"kind": "done", "starts": _starts(), "strengths": strengths}, events


def _already_done() -> dict[str, Any] | None:
    """A learner whose check has ended (the session is gone) is told so instead of starting over."""
    profile = current_user.skill_profile
    if current_user.completed_map_test and not current_user.map_test_deferred and profile \
            and profile.get("administration", {}).get("source") == "skills_check":
        return {"kind": "done", "starts": _starts(), "strengths": _strengths(profile)}
    return None


@learner_api.route("/skills-check/step", methods=["POST"])
def skills_check_step():
    """Do one action of the skills check and answer with what to show next (see the module docstring)."""
    data = request.get_json(silent=True) or {}
    action = data.get("action", "start")
    if action not in _ACTIONS:
        return jsonify({"error": "unknown_action"}), 400
    user_id = str(current_user.id)
    decision = engine_decision(current_user)
    if decision.engine != "skills_check":
        if decision.wanted:
            capture_event(user_id, "skills_check_audio_unready", {"ready_ratio": decision.audio_ratio})
        return jsonify({"error": "engine_unavailable"}), 409

    session = _session()
    events: check.Events = []
    if session is None:
        if done := _already_done():
            return jsonify(done)
        if action not in ("start", "defer"):
            return jsonify({"error": "no_check"}), 409
        if action == "defer":
            events += check.defer(current_user, None)
            db.session.commit()
            _send(user_id, events)
            return jsonify({"kind": "deferred"})
    created = False
    if session is None:
        session, created = check.start(current_user)
    state = check.load_state(session)

    if action == "start":
        events.append(("skills_check_started", {
            "engine_version": engine.ENGINE_VERSION, "mode": state["mode"],
            "entry": "onboarding" if current_user.onboarding_step else "dashboard", "resumed": not created,
        }))
    elif action == "intake":
        try:
            events += check.record_intake(session, data.get("intake_step", ""), data.get("intake_value"))
        except ValueError as error:
            return jsonify({"error": "invalid_intake", "message": str(error)}), 400
    elif action == "answer":
        answered = check.answer(session, data)
        events += answered.events
        if answered.practice and not answered.ignored:
            nxt, events = _respond(session, check.advance(session), events)
            db.session.commit()
            _send(user_id, events)
            return jsonify({"kind": "practice_feedback", "correct": answered.correct, "answer": answered.answer, "next": nxt})
    elif action == "demo_done":
        check.demo_done(session)
    elif action == "continue":
        check.continue_to_part_two(session)
    elif action == "no_tutor":
        check.no_helper(session)
    elif action == "audio_failed":
        check.record_audio_failure(session, data.get("item_id"))
        db.session.commit()
        return jsonify({"status": "recorded"})
    elif action == "audio_failed_skip":
        check.skip_after_audio_failure(session, data.get("item_id"))
    elif action == "pause":
        events.append(("skills_check_paused", {
            "part": state["part"], "skill": (state["current"] or {}).get("skill"), "item_count": state["budget"]["items"]}))
        db.session.commit()
        _send(user_id, events)
        return jsonify({"kind": "paused"})
    elif action == "defer":
        events += check.defer(current_user, session)
        db.session.commit()
        _send(user_id, events)
        return jsonify({"kind": "deferred"})

    payload, events = _respond(session, check.advance(session), events)
    db.session.commit()
    _send(user_id, events)
    return jsonify(payload)


@learner_api.route("/skills-check/tutor-text", methods=["POST"])
def skills_check_tutor_text():
    """The helper's text for the pending item, released only after its audio was reported as failed."""
    if engine_decision(current_user).engine != "skills_check":
        return jsonify({"error": "engine_unavailable"}), 409
    session = _session()
    data = request.get_json(silent=True) or {}
    text = check.tutor_text(session, data.get("item_id")) if session else None
    if text is None:
        return jsonify({"error": "not_available"}), 403
    return jsonify({"tutor_text": text})


_RECHECK_ACTIONS = {"start", "answer", "audio_failed", "audio_failed_skip", "defer"}


def _recheck_item(session: LearningSession) -> dict[str, Any]:
    """The pending re-check item as the page draws it, or the end of the re-check (which it finishes)."""
    row = recheck.pending_item(session)
    if row is None:
        result = recheck.finish(current_user, session)
        return {"kind": "done", "starts": [], "strengths": _strengths(result.profile), "events": result.events}
    done = recheck.progress(session)
    payload = _item_payload(session, row, False, {"part": 1, "results": {}})
    payload["progress"] = {"part": 1, "skills_done": done["done"], "skills_total": done["total"]}
    payload["nudge"] = False
    return payload


@learner_api.route("/skills-check/recheck", methods=["POST"])
def skills_recheck_step():
    """One action of the light re-check (`helpers.learning._skills_recheck`); the answer is what to show next."""
    data = request.get_json(silent=True) or {}
    action = data.get("action", "start")
    if action not in _RECHECK_ACTIONS:
        return jsonify({"error": "unknown_action"}), 400
    user_id = str(current_user.id)
    trigger = recheck.pending(current_user)
    if trigger is None:
        return jsonify({"error": "no_recheck"}), 409
    events: check.Events = []
    if action == "defer":
        recheck.defer_today(current_user)
        db.session.commit()
        return jsonify({"kind": "deferred"})
    session = recheck.session_for(current_user)
    created = session is None
    if session is None:
        session = recheck.start(current_user, trigger=trigger)
        if session is None:
            # Nothing to ask (no usable items): the re-check is not owed again today.
            recheck.defer_today(current_user)
            db.session.commit()
            return jsonify({"kind": "deferred"})
    if action == "start" and created:
        events.append(("skills_recheck_started", {"trigger": trigger, "item_count": len(session.subject_state["recheck"]["items"])}))
    elif action == "answer":
        correct = recheck.answer(session, data)
        if correct is not None:
            events.append(("skills_check_item_answered", {
                "skill": (session.subject_state["recheck"]["answers"] or [{}])[-1].get("skill"),
                "is_correct": correct, "dont_know": bool(data.get("dont_know")), "recheck": True,
                "response_ms": check._int(data.get("response_ms")),
            }))
    elif action == "audio_failed":
        return jsonify({"status": "recorded"})
    elif action == "audio_failed_skip":
        recheck.skip(session, data.get("item_id"))
    payload = _recheck_item(session)
    events += payload.pop("events", [])
    db.session.commit()
    _send(user_id, events)
    return jsonify(payload)


def _send(user_id: str, events: check.Events) -> None:
    for name, properties in events:
        capture_event(user_id, name, properties)


__all__ = ["skills_check_step", "skills_check_tutor_text", "skills_recheck_step"]
