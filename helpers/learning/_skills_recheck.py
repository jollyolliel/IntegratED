"""The light re-check: a two-minute look at a few skills before a learner's next lesson.

A profile is a photograph, so it is looked at again when it may have gone stale: after 14 days away
from the platform, six weeks after the last check, or when a teacher or volunteer asks. The re-check
asks up to eight auto-graded items (never a helper's tutor items, so it works for a learner on their
own): two each for up to four skills, mostly the ones still `emerging` or never reached plus one
secure skill, using items the learner has not seen where the pool has them. A skill moves at most
one level: up when every answer was right, down when two or more were all wrong, otherwise it stays.

The state is one `LearningSession(session_type="skills_recheck")` per learner, deleted when the
re-check ends, like the check (ADR 0002). Nothing here commits; the route does, once per call, and
sends the returned events afterwards.
"""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from extensions import db
from helpers.learning._skill_profile import (
    Profile,
    SkillEntry,
    project_level,
    validate_profile,
)
from helpers.learning._skills import LEGACY_SCALE, SKILLS
from helpers.learning._skills_check_test import grade
from models import Learner, LearningSession, SkillsCheckItem

__all__ = [
    "INACTIVE_DAYS",
    "MAX_ITEMS",
    "RECHECK_TYPE",
    "STALE_DAYS",
    "Finished",
    "answer",
    "can_request",
    "defer_today",
    "finish",
    "last_check_at",
    "pending",
    "pending_item",
    "request",
    "session_for",
    "skip",
    "start",
]

RECHECK_TYPE = "skills_recheck"
INACTIVE_DAYS = 14
STALE_DAYS = 42
MAX_ITEMS = 8
_PER_SKILL = 2
_SKILLS_PER_CHECK = MAX_ITEMS // _PER_SKILL
_UP = {"not_assessed": "emerging", "not_yet": "emerging", "emerging": "secure", "secure": "secure"}
_DOWN = {"secure": "emerging", "emerging": "not_yet", "not_yet": "not_yet", "not_assessed": "not_assessed"}
_NOT_RECHECKED_TYPES = (RECHECK_TYPE, "skills_check")

Events = list[tuple[str, dict[str, Any]]]


@dataclass
class Finished:
    """What a finished re-check changed, and the analytics events to send after the commit."""

    profile: Profile
    raised: list[str] = field(default_factory=list)
    lowered: list[str] = field(default_factory=list)
    events: Events = field(default_factory=list)


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _parse(stamp: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(stamp).replace(tzinfo=None) if isinstance(stamp, str) else None
    except ValueError:
        return None


def last_check_at(profile: Profile | None) -> datetime | None:
    """When the profile was last checked: the latest re-check, else the check, else its last update."""
    if not profile:
        return None
    administration = profile.get("administration", {})
    for stamp in (administration.get("rechecked_at"), administration.get("completed_at"), profile.get("updated_at")):
        if (found := _parse(stamp)) is not None:
            return found
    return None


def session_for(learner: Learner) -> LearningSession | None:
    """The learner's re-check in progress, if any."""
    return db.session.scalar(db.select(LearningSession).filter_by(learner_id=learner.id, session_type=RECHECK_TYPE))


def _last_activity(learner: Learner) -> datetime | None:
    latest = db.session.scalar(
        db.select(db.func.max(LearningSession.updated_at)).where(
            LearningSession.learner_id == learner.id, LearningSession.session_type.not_in(_NOT_RECHECKED_TYPES)
        )
    )
    return latest.replace(tzinfo=None) if latest else None


def _is_checked_profile(profile: Any) -> bool:
    return isinstance(profile, dict) and profile.get("administration", {}).get("source") == "skills_check"


def _check_in_progress(learner: Learner) -> bool:
    return db.session.scalar(
        db.select(LearningSession.id).filter_by(learner_id=learner.id, session_type="skills_check")
    ) is not None


def pending(learner: Learner, now: datetime | None = None) -> str | None:
    """Why the learner owes a re-check right now (`resume`, `requested`, `inactive`, `stale`), or None.

    Nothing is owed to a learner without a skills-check profile (the legacy staircase has none), to
    one whose check is still in progress, or on a day they chose "later".
    """
    now = now or _now()
    profile = cast("Profile | None", learner.skill_profile)
    if not _is_checked_profile(profile) or _check_in_progress(learner):
        return None
    assert profile is not None
    session = session_for(learner)
    if session is not None:
        return None if session.subject_state.get("deferred_on") == now.date().isoformat() else "resume"
    checked = last_check_at(profile)
    if checked is None:
        return None
    requested = _parse(profile.get("administration", {}).get("recheck_requested_at"))
    if _deferred_today(profile, now):
        return None
    if requested is not None and requested >= checked:
        return "requested"
    activity = _last_activity(learner)
    if now - max(checked, activity or checked) > timedelta(days=INACTIVE_DAYS):
        return "inactive"
    if now - checked > timedelta(days=STALE_DAYS):
        return "stale"
    return None


def _deferred_today(profile: Profile, now: datetime) -> bool:
    return profile.get("administration", {}).get("recheck_deferred_on") == now.date().isoformat()


def can_request(learner: Learner) -> bool:
    """Whether the learner has a finished skills check a re-check could repeat."""
    return _is_checked_profile(learner.skill_profile) and not _check_in_progress(learner)


def request(learner: Learner, now: datetime | None = None) -> bool:
    """Ask for a re-check before the learner's next lesson. False when the learner has no check to repeat."""
    now = now or _now()
    if not can_request(learner):
        return False
    profile = cast("Profile", learner.skill_profile)
    updated = copy.deepcopy(profile)
    updated["administration"]["recheck_requested_at"] = now.isoformat(timespec="seconds")
    learner.skill_profile = cast("dict[str, Any]", updated)
    return True


# --- choosing items -----------------------------------------------------------------------------


def _usable(row: SkillsCheckItem) -> bool:
    return not row.practice and row.content_type != "tutor_check"


def pick_items(profile: Profile, rows: list[SkillsCheckItem], rng: random.Random) -> list[SkillsCheckItem]:
    """Up to eight auto-graded items for the skills that most need a second look."""
    seen = set(profile.get("administration", {}).get("seen_item_ids", []))
    by_skill: dict[str, list[SkillsCheckItem]] = {}
    for row in rows:
        if row.skill in SKILLS and _usable(row):
            by_skill.setdefault(row.skill, []).append(row)
    entries = profile.get("skills", {})

    def need(skill_id: str) -> int:
        entry = entries.get(skill_id)
        if entry is None or entry.get("status") == "not_assessed":
            return 1 if entry and entry.get("reason") == "not_reached" else 3
        return {"emerging": 0, "not_yet": 2, "secure": 4}[entry["status"]] + (1 if entry.get("confidence") == "low" else 0)

    skill_ids = sorted(by_skill, key=lambda s: (need(s), s))
    weak = [s for s in skill_ids if need(s) < 3][: _SKILLS_PER_CHECK - 1]
    secure = [s for s in skill_ids if need(s) >= 4 and s not in weak][:1]
    chosen = weak + secure
    chosen += [s for s in skill_ids if s not in chosen][: _SKILLS_PER_CHECK - len(chosen)]
    items: list[SkillsCheckItem] = []
    for skill_id in chosen:
        pool = sorted(by_skill[skill_id], key=lambda r: (r.id in seen, r.difficulty, r.id))
        unseen = [r for r in pool if r.id not in seen] or pool
        middle = len(unseen) // 2
        ordered = unseen[middle:] + unseen[:middle]  # start at the middle difficulty
        picked = ordered[:_PER_SKILL]
        rng.shuffle(picked)
        items += picked
    return items[:MAX_ITEMS]


def start(learner: Learner, now: datetime | None = None, trigger: str = "inactive") -> LearningSession | None:
    """The learner's re-check, created with its items if there is none; None when no item can be asked."""
    now = now or _now()
    if (existing := session_for(learner)) is not None:
        return existing
    profile = cast("Profile", learner.skill_profile)
    rows = list(db.session.scalars(db.select(SkillsCheckItem).order_by(SkillsCheckItem.id)))
    items = pick_items(profile, rows, random.Random(f"{learner.id}:{now.date().isoformat()}"))
    if not items:
        return None
    session = LearningSession(
        learner_id=learner.id, session_type=RECHECK_TYPE, asked_ids=[], history=[], count=0,
        subject_state={"recheck": {
            "items": [r.id for r in items], "answers": [], "trigger": trigger,
            "started_at": now.isoformat(timespec="seconds"), "deferred_on": None,
        }},
    )
    db.session.add(session)
    db.session.flush()
    return session


def _state(session: LearningSession) -> dict[str, Any]:
    return copy.deepcopy(session.subject_state["recheck"])


def _save(session: LearningSession, state: dict[str, Any]) -> None:
    session.subject_state = {**session.subject_state, "recheck": state}
    session.count = len(state["answers"])


def pending_item(session: LearningSession) -> SkillsCheckItem | None:
    """The next item to show, or None when every item has an answer."""
    state = session.subject_state["recheck"]
    index = len(state["answers"])
    return db.session.get(SkillsCheckItem, state["items"][index]) if index < len(state["items"]) else None


def progress(session: LearningSession) -> dict[str, int]:
    state = session.subject_state["recheck"]
    return {"done": len(state["answers"]), "total": len(state["items"])}


def answer(session: LearningSession, payload: dict[str, Any]) -> bool | None:
    """Grade the answer to the pending item and record it; None when it is not the pending item (a double submit)."""
    row = pending_item(session)
    if row is None or payload.get("item_id") != row.id:
        return None
    state = _state(session)
    correct = grade(row, payload) and not payload.get("dont_know")
    state["answers"].append({"item_id": row.id, "skill": row.skill, "correct": correct})
    _save(session, state)
    return correct


def skip(session: LearningSession, item_id: Any) -> None:
    """Drop the pending item (its audio would not play) so the re-check carries on without it."""
    row = pending_item(session)
    if row is None or item_id != row.id:
        return
    state = _state(session)
    state["items"].remove(row.id)
    _save(session, state)


def defer_today(learner: Learner, now: datetime | None = None) -> None:
    """"Later": the re-check waits until tomorrow; the learner goes on to their lesson."""
    now = now or _now()
    session = session_for(learner)
    if session is not None:
        state = _state(session)
        state["deferred_on"] = now.date().isoformat()
        _save(session, state)
        return
    profile = copy.deepcopy(cast("Profile", learner.skill_profile))
    if profile:
        profile["administration"]["recheck_deferred_on"] = now.date().isoformat()
        learner.skill_profile = cast("dict[str, Any]", profile)


# --- finishing ----------------------------------------------------------------------------------


def finish(learner: Learner, session: LearningSession, now: datetime | None = None) -> Finished:
    """Fold the answers into the profile, stamp the re-check, re-project the legacy level, end the session.

    Raises:
        ValueError: Some items are still unanswered.
    """
    now = now or _now()
    state = _state(session)
    if len(state["answers"]) < len(state["items"]):
        raise ValueError("the re-check has unanswered items")
    stamp = now.isoformat(timespec="seconds")
    profile = copy.deepcopy(cast("Profile", learner.skill_profile))
    skills = profile.setdefault("skills", {})
    per_skill: dict[str, list[bool]] = {}
    for given in state["answers"]:
        per_skill.setdefault(given["skill"], []).append(given["correct"])
    raised: list[str] = []
    lowered: list[str] = []
    for skill_id, results in per_skill.items():
        entry: SkillEntry = skills.get(skill_id) or {"status": "not_assessed", "basis": "none", "confidence": None}
        before = entry.get("status", "not_assessed")
        after = before
        if all(results):
            after = _UP[before]
        elif not any(results) and len(results) >= _PER_SKILL:
            after = _DOWN[before]
        if after != before:
            (raised if _order(after) > _order(before) else lowered).append(skill_id)
        entry.update({
            "status": cast("Any", after), "basis": "tested", "confidence": "medium",
            "reason": "pass" if all(results) else "fail", "assessed_at": stamp,
        })
        entry["asked"], entry["correct"] = len(results), sum(results)
        skills[skill_id] = entry
    administration = profile["administration"]
    administration["rechecked_at"] = stamp
    administration["seen_item_ids"] = sorted(set(administration.get("seen_item_ids", [])) | set(state["items"]))
    administration.pop("recheck_requested_at", None)
    administration.pop("recheck_deferred_on", None)
    profile["updated_at"] = stamp
    validate_profile(profile)
    learner.skill_profile = cast("dict[str, Any]", profile)
    learner.subject_levels = {**(learner.subject_levels or {}), LEGACY_SCALE: project_level(profile)}
    db.session.delete(session)
    changed = len(raised) + len(lowered)
    events: Events = [("skills_recheck_completed", {
        "skills_changed": changed, "raised": len(raised), "lowered": len(lowered),
        "trigger": state["trigger"], "item_count": len(state["items"]),
    })]
    return Finished(profile=profile, raised=raised, lowered=lowered, events=events)


def _order(status: str) -> int:
    return {"not_assessed": 0, "not_yet": 1, "emerging": 2, "secure": 3}[status]
