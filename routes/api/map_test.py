"""Placement test (map test) over HTTP. The test itself is `helpers.learning._placement_test`."""

from flask import jsonify, request, url_for

from extensions import db
from helpers.analytics import capture_event
from helpers.audio_cache import audio_url, has_audio, read_text
from helpers.current_user import current_learner as current_user
from helpers.learning import _placement_test as placement
from helpers.learning import get_recommended_start
from routes.api import learner_api


@learner_api.route("/map/question", methods=["POST"])
def api_map_question():
    """Grade the previous placement question (if any) then serve the next one.

    Combined "grade + pick next" so the frontend always POSTs the same shape: the answer to
    the question it was just shown, or nothing on the very first call, which starts the test.
    Finishes the test once every scale has settled or the question cap is hit. One commit
    per call.
    """
    user_id = str(current_user.id)
    data = request.get_json() or {}

    try:
        session, started = placement.start(current_user)
    except LookupError:
        return jsonify({
            "error": "Configuration error",
            "message": "No subjects with placement questions found in database.",
        }), 500
    if started:
        capture_event(user_id, "map_started")

    graded = None
    if "id" in data and "selected_answer" in data:
        graded = placement.grade(session, data["id"], data["selected_answer"])

    question, finish_reason = placement.next_question(session)
    if question is None:
        question_count = session.count or 0
        levels = placement.finish(current_user, session)
        recommendation = get_recommended_start(current_user)
        db.session.commit()
        _capture_answer(user_id, graded)
        return _finished(levels, recommendation, finish_reason, question_count)

    db.session.commit()
    _capture_answer(user_id, graded)
    sound_on = question.question_sound is not False
    text = read_text(question)
    sound_url = audio_url(text) if sound_on and has_audio(text) else None
    if sound_on and not sound_url:
        capture_event(user_id, "question_audio_missing", {
            "question_ids": [question.id], "listening": bool(question.audio_only),
        })
    # A listening question's words are hidden on the page, which keeps them to show if the audio
    # cannot play. It is only one when there is a clip to listen to: without it, it is asked in writing.
    return jsonify({
        "id": question.id,
        "content_type": question.content_type,
        "audio_only": bool(question.audio_only and sound_url),
        "question_prompt": question.question_prompt,
        "question_text": question.question_text,
        "options": question.options if question.content_type == "multiple_choice" else [],
        "question_sound": sound_on,
        "question_sound_url": sound_url,
        "count": session.count,
    })


def _capture_answer(user_id: str, graded: placement.GradedAnswer | None) -> None:
    if graded is None:
        return
    capture_event(user_id, "map_answer_submitted", {
        "question_id": graded["question"].id,
        "subject": graded["subject"],
        "is_correct": graded["correct"],
        "level": graded["level"],
        "audio_only": bool(graded["question"].audio_only),
    })


def _finished(levels, recommendation, reason, question_count):
    """The finished test's answer: the levels and the recommended course and topic.

    `reason` ("converged" | "limit_reached") is analytics-only.
    """
    completed_props = {"subject_levels": levels, "reason": reason, "question_count": question_count}
    if recommendation:
        completed_props["recommended_course_id"] = recommendation["subject_id"]
        completed_props["recommended_course"] = recommendation["subject"]
        completed_props["placement_scale"] = recommendation["placement_scale"]
        completed_props["recommended_topic_id"] = recommendation["topic_id"]
        completed_props["recommended_topic_level"] = recommendation["topic_level"]
        completed_props["assessed_level"] = recommendation["assessed_level"]
    capture_event(str(current_user.id), "map_completed", completed_props)

    payload = {"completed": True, "subject_levels": levels}
    if recommendation:
        recommendation = dict(recommendation)
        recommendation["topic_url"] = url_for("learner.learner_topic_lessons", topic_id=recommendation["topic_id"])
        payload["recommended_start"] = recommendation
    return jsonify(payload)


@learner_api.route("/skip-map-test", methods=["POST"])
def skip_map_test():
    """Defer the placement test (`placement.defer`): past the gate, no level, still reminded."""
    placement.defer(current_user)
    db.session.commit()
    capture_event(str(current_user.id), "map_skipped", properties={"mode": "user_choice"})
    return jsonify({"status": "success"})
