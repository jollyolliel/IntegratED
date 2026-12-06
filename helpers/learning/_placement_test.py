"""The whole placement test, from first question to result: start, grade, next, finish, defer.

`_placement.py` is one scale's staircase; this module runs the test around it — one
`LearningSession(session_type="placement")` per learner holding a staircase per placement
scale, the question cap, double-submit and settled-scale guards, and the two state changes
ADRs decide: finishing deletes the session (ADR 0002) and clears a deferral (ADR 0004).

Nothing here commits or touches the request: the route commits once per call, so a request
that fails halfway leaves the test as it was.
"""

import math
import random
from typing import Literal, TypedDict

from sqlalchemy.orm.attributes import flag_modified

from extensions import db
from helpers.learning._placement import (
    apply_map_answer,
    get_subject_id,
    new_scale_state,
    next_placement_question_for_subject,
    placement_estimate,
    subject_max_level,
)
from models import Learner, LearningSession, MapQuestion, Subject

# Start mid-low so beginners reach their floor fast while advanced learners only need a few
# rises. CONFIRM and FLOOR_MISSES (_placement.py, the staircase's own tuning) are the corrects
# needed to climb a level and the misses needed to settle at the floor. Every learner answers
# MIN_QUESTIONS to MAX_QUESTIONS questions: no scale settles before its share of MIN_QUESTIONS
# (split evenly across scales), unless its questions run out, and the cap ends the test regardless.
START_LEVEL = 2
MIN_QUESTIONS = 10
MAX_QUESTIONS = 20

FinishReason = Literal["converged", "limit_reached"]


class GradedAnswer(TypedDict):
    question: MapQuestion
    subject: str
    correct: bool
    level: int


def start(learner: Learner) -> tuple[LearningSession, bool]:
    """The learner's placement session, created with one staircase per placement scale if there is none.

    Args:
        learner (Learner): The learner taking the test.

    Returns:
        tuple[LearningSession, bool]: The session, and whether it was just created.

    Raises:
        LookupError: No subject has placement questions, so there is no test to take.
    """
    session = db.session.scalar(
        db.select(LearningSession)
        .filter_by(learner_id=learner.id, session_type="placement")
        # Serialises a learner's own concurrent requests (a double-submitted answer) on
        # Postgres; SQLite ignores it.
        .with_for_update()
    )
    if session is not None:
        return session, False

    subjects = db.session.scalars(db.select(Subject).join(MapQuestion).distinct()).all()
    if not subjects:
        raise LookupError("No subjects with placement questions found in database.")

    min_answers = math.ceil(MIN_QUESTIONS / len(subjects))
    session = LearningSession(
        learner_id=learner.id,
        session_type="placement",
        subject_state={
            s.name: new_scale_state(min(START_LEVEL, subject_max_level(s.id)), min_answers)
            for s in subjects
        },
        asked_ids=[],
        history=[],
        count=0,
    )
    db.session.add(session)
    db.session.flush()
    return session, True


def grade(session: LearningSession, question_id: object, selected_answer: object) -> GradedAnswer | None:
    """Grade an answer to a question the learner was shown, and move its scale's staircase.

    Args:
        session (LearningSession): The placement session.
        question_id (object): The question answered, as the client sent it.
        selected_answer (object): The learner's answer.

    Returns:
        GradedAnswer | None: The grading, or None when there was nothing to grade — no such
            question, or one already answered (a double submit must not count twice).
    """
    try:
        question = db.session.get(MapQuestion, int(question_id))  # ty: ignore[invalid-argument-type]
    except (TypeError, ValueError):
        question = None
    if question is None or question.id in session.asked_ids:
        return None

    correct = str(selected_answer).strip().lower() == str(question.answer).strip().lower()
    subject = question.subject.name
    state = (session.subject_state or {}).get(subject)
    # A scale that already settled keeps its decision; a late answer can't perturb it.
    if state is not None and not state.get("settled"):
        apply_map_answer(state, question.level, correct, subject_max_level(question.subject_id))

    session.history.append({"id": question.id, "subject": subject, "correct": correct, "level_at_time": question.level})
    session.asked_ids.append(question.id)
    session.count = (session.count or 0) + 1
    for column in ("subject_state", "history", "asked_ids"):
        flag_modified(session, column)
    return {"question": question, "subject": subject, "correct": correct, "level": question.level}


def next_question(session: LearningSession) -> tuple[MapQuestion, None] | tuple[None, FinishReason]:
    """The next question from an unsettled scale, or why the test is over.

    Picking may settle a scale whose questions ran out, so the session's state can change.

    Args:
        session (LearningSession): The placement session.

    Returns:
        tuple: `(question, None)`, or `(None, "limit_reached" | "converged")` when it's time to finish.
    """
    if (session.count or 0) >= MAX_QUESTIONS:
        return None, "limit_reached"

    unsettled = [name for name, state in (session.subject_state or {}).items() if not state.get("settled")]
    random.shuffle(unsettled)
    chosen = None
    for subject_name in unsettled:
        subject_id = get_subject_id(subject_name)
        if not subject_id:
            continue
        chosen = next_placement_question_for_subject(session, subject_name, subject_id, subject_max_level(subject_id))
        if chosen:
            break
    flag_modified(session, "subject_state")
    if chosen is None:
        return None, "converged"
    return chosen, None


def finish(learner: Learner, session: LearningSession) -> dict[str, int]:
    """Save one level per scale, mark the test taken, and delete the session.

    The result is fully captured by `completed_map_test` + `subject_levels`, so the session
    has nothing left to keep (ADR 0002). Finishing clears a deferral (ADR 0004).

    Args:
        learner (Learner): The learner who took the test.
        session (LearningSession): Their placement session.

    Returns:
        dict[str, int]: Scale name -> level: the settled level, else (cap reached) the estimate.
    """
    levels = {name: placement_estimate(state) for name, state in (session.subject_state or {}).items()}
    learner.completed_map_test = True
    learner.map_test_deferred = False
    learner.subject_levels = levels
    db.session.delete(session)
    return levels


def defer(learner: Learner) -> None:
    """Let the learner past the placement gate without a result, and keep reminding them.

    A deliberate feature, not a bypass: `completed_map_test` is the dashboard gate, and
    `map_test_deferred` keeps the reminder and /map-intro available (ADR 0004). No level is
    invented — empty `subject_levels` means "not assessed yet".

    Args:
        learner (Learner): The learner deferring the test.
    """
    learner.completed_map_test = True
    learner.map_test_deferred = True
    learner.subject_levels = {}
