"""Which placement test a learner takes, and asking for a light re-check of their skills profile (ADR 0018)."""

from typing import Any

from extensions import db
from helpers.learning import _skills_recheck as skills_recheck
from helpers.refusal import Refusal
from helpers.teacher_ops._shared import _owned
from models import Learner, Teacher
from settings import get_settings

ENGINES = ("legacy", "skills_check")


def validate_set_placement_engine(teacher: Teacher, learner_id: int, engine: str) -> dict[str, Any]:
    """Check a `set_placement_engine` call without writing; returns `{"learner", "engine"}`.

    Raises:
        LookupError: No such learner. PermissionError: The learner is another teacher's.
        Refusal: `engine` is unknown, the skills check is switched off for the whole app, or the learner
            has already taken the test (a re-check is a separate request).
    """
    learner = _owned(Learner, learner_id, teacher, "learner")
    if engine not in ENGINES:
        raise Refusal("Choose the classic map test or the skills check.")
    if get_settings().skills_check_mode == "off":
        raise Refusal("The skills check is not available yet.")
    if learner.completed_map_test and not learner.map_test_deferred:
        raise Refusal("This learner has already taken the map test.")
    return {"learner": learner, "engine": engine}


def set_placement_engine(teacher: Teacher, learner_id: int, engine: str) -> Learner:
    """Switch a learner who has not taken the map test (or deferred it) to `engine`; commits.

    Returns:
        Learner: The updated learner.
    """
    checked = validate_set_placement_engine(teacher, learner_id, engine)
    learner: Learner = checked["learner"]
    learner.placement_engine = checked["engine"]
    db.session.commit()
    return learner


def validate_request_skills_recheck(teacher: Teacher, learner_id: int) -> dict[str, Any]:
    """Check a `request_skills_recheck` call without writing; returns `{"learner"}`.

    Raises:
        LookupError: No such learner. PermissionError: The learner is another teacher's.
        Refusal: The learner has no finished skills check to repeat.
    """
    learner = _owned(Learner, learner_id, teacher, "learner")
    if not skills_recheck.can_request(learner):
        raise Refusal("This learner has no skills check to repeat yet.")
    return {"learner": learner}


def request_skills_recheck(teacher: Teacher, learner_id: int) -> Learner:
    """Ask for a light re-check before the learner's next lesson; commits.

    Returns:
        Learner: The learner.
    """
    learner: Learner = validate_request_skills_recheck(teacher, learner_id)["learner"]
    skills_recheck.request(learner)
    db.session.commit()
    return learner
