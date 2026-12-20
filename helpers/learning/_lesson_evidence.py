"""What finished lessons tell the skills profile.

A lesson question can carry a `skill` and, for a letter or sight word, a `target` (`Question`). When
a lesson is completed, each tagged unit's first-try result is folded into the learner's stored
profile. Evidence must come from different days: in-session accuracy overstates learning (spaced
practice 72% against massed 38% at the post-test), so a single good day never moves a status.

Targets (`items`): untested or not yet, answered right first try, becomes `likely`; `likely` becomes
`known` after first-try right on two different days; `known` becomes `not_yet` after two first-try
misses on days after the last right answer, and the right answers are forgotten with it.

Skills (`lesson_days`, [right, asked] per day): a skill becomes `secure` (basis `lessons`) when it
has first-try results on at least two days, five or more in all, at 80% or more; a `secure` skill
drops to `emerging` when its latest day has three or more results and under half are right. A set
skill whose targets changed is re-scored from its known and likely count instead.

Pure: the caller hands the profile in and gets a changed copy and the list of changes out.
"""

import copy
from collections.abc import Iterable
from datetime import date, datetime
from typing import Any, TypedDict

from sqlalchemy.orm.attributes import flag_modified

from helpers.analytics import capture_event
from helpers.learning._skill_profile import (
    InvalidProfile,
    Profile,
    SkillEntry,
    set_status,
    validate_profile,
)
from helpers.learning._skills import SKILLS
from helpers.utils import utcnow_naive

__all__ = ["Change", "Result", "apply_lesson_evidence", "update_profile_from_lesson"]

#: A first-try result: the skill, the target (None for a whole-skill question), and whether it was right.
Result = tuple[str, str | None, bool]

_RANK = {"not_assessed": 0, "not_yet": 1, "emerging": 2, "secure": 3}
KEEP_DAYS = 14
KEEP_STAMPS = 10
SECURE_RATIO = 0.8
SECURE_MIN_ASKED = 5
SECURE_MIN_DAYS = 2
DROP_RATIO = 0.5
DROP_MIN_ASKED = 3


Change = TypedDict("Change", {"skill": str, "target": str | None, "from": str, "to": str})


def _trim(days: list[str]) -> list[str]:
    return sorted(days)[-KEEP_STAMPS:]


def _fold_target(entry: SkillEntry, target: str, ok: bool, today: str) -> tuple[str, str]:
    """Record one first-try result for `target`; returns its state before and after."""
    items = entry.setdefault("items", {})
    before = items.get(target, "untested")
    record = entry.setdefault("days", {}).setdefault(target, {"ok": [], "miss": []})
    record.setdefault("ok", [])
    record.setdefault("miss", [])
    state = before
    if ok:
        if today not in record["ok"]:
            record["ok"] = _trim([*record["ok"], today])
        if state in ("untested", "not_yet"):
            state = "likely"
        if state == "likely" and len(set(record["ok"])) >= 2:
            state = "known"
    else:
        record["miss"] = _trim([*record["miss"], today])
        last_ok = max(record["ok"], default="")
        later = [day for day in record["miss"] if day > last_ok]
        if state == "known" and len(later) >= 2:
            state = "not_yet"
            record["ok"] = []
    items[target] = state
    return before, state


def _rescore_set(entry: SkillEntry, skill_id: str) -> str:
    known = sum(1 for state in (entry.get("items") or {}).values() if state in ("known", "likely"))
    return set_status(skill_id, known)


def _fold_day(entry: SkillEntry, ok: int, asked: int, today: str) -> None:
    right, total = entry.setdefault("lesson_days", {}).get(today, [0, 0])
    entry["lesson_days"][today] = [right + ok, total + asked]
    for day in sorted(entry["lesson_days"])[:-KEEP_DAYS]:
        del entry["lesson_days"][day]


def _skill_status(entry: SkillEntry, today: str) -> str | None:
    """The status the lesson days argue for, or None when they argue for no change."""
    days = entry.get("lesson_days") or {}
    right = sum(r for r, _ in days.values())
    asked = sum(a for _, a in days.values())
    status = entry.get("status")
    if status == "secure":
        latest_right, latest_asked = days.get(max(days), [0, 0]) if days else (0, 0)
        if latest_asked >= DROP_MIN_ASKED and latest_right / latest_asked < DROP_RATIO:
            return "emerging"
        return None
    worked_days = sum(1 for _, a in days.values() if a)
    if worked_days >= SECURE_MIN_DAYS and asked >= SECURE_MIN_ASKED and right / asked >= SECURE_RATIO:
        return "secure"
    return None


def _set_status_from_lessons(entry: SkillEntry, status: str, now_iso: str) -> None:
    entry["status"] = status  # ty: ignore[invalid-assignment]
    entry["basis"] = "lessons"
    entry["confidence"] = "medium"
    entry["reason"] = "pass"
    entry["assessed_at"] = now_iso
    entry.pop("ceiling", None)
    days = entry.get("lesson_days") or {}
    entry["asked"] = sum(a for _, a in days.values())
    entry["correct"] = sum(r for r, _ in days.values())


def apply_lesson_evidence(
    profile: Profile, results: Iterable[Result], today: date, now: datetime
) -> tuple[Profile, list[Change]]:
    """`profile` with the first-try `results` of one finished lesson folded in, and what changed.

    Results for a skill the registry does not know, or a target the skill does not list, are ignored.
    The input is not changed.
    """
    updated: Profile = copy.deepcopy(profile)
    skills = updated.setdefault("skills", {})
    day, now_iso = today.isoformat(), now.isoformat(timespec="seconds")
    changes: list[Change] = []
    per_skill: dict[str, list[tuple[str | None, bool]]] = {}
    for skill_id, target, ok in results:
        skill = SKILLS.get(skill_id)
        if skill is None or (target is not None and target not in (skill.targets or ())):
            continue
        per_skill.setdefault(skill_id, []).append((target, ok))

    for skill_id, answers in per_skill.items():
        skill = SKILLS[skill_id]
        status: str | None
        entry: SkillEntry = skills.get(skill_id) or {"status": "not_assessed", "basis": "none", "confidence": None, "reason": "not_reached"}
        before_status = entry.get("status", "not_assessed")
        target_changed = dropped = False
        for target, ok in answers:
            if target is None or skill.kind != "set":
                continue
            was, now_state = _fold_target(entry, target, ok, day)
            if was != now_state:
                target_changed = True
                dropped = dropped or now_state == "not_yet"
                changes.append({"skill": skill_id, "target": target, "from": was, "to": now_state})
        _fold_day(entry, sum(1 for _, ok in answers if ok), len(answers), day)
        if skill.kind == "set" and target_changed:
            rescored = _rescore_set(entry, skill_id)
            # A letter that got better never lowers the skill.
            status = None if not dropped and _RANK[rescored] < _RANK.get(before_status, 0) else rescored
        else:
            status = _skill_status(entry, day) if skill.kind != "set" else None
        if status is not None and status != before_status:
            _set_status_from_lessons(entry, status, now_iso)
            changes.append({"skill": skill_id, "target": None, "from": before_status, "to": status})
        skills[skill_id] = entry
    if changes or per_skill:
        updated["updated_at"] = now_iso
    return updated, changes


def update_profile_from_lesson(learner: Any, results: Iterable[Result], now: datetime | None = None) -> list[Change]:
    """Fold a finished lesson's first-try `results` into the learner's stored profile.

    Does nothing for a learner with no stored profile (the legacy staircase has none) and keeps the
    old profile if the folded one would not validate. The caller commits.

    Returns:
        list[Change]: The target changes the lesson caused.
    """
    profile = learner.skill_profile
    results = list(results)
    if not isinstance(profile, dict) or not profile.get("skills") or not results:
        return []
    now = now or utcnow_naive()
    updated, changes = apply_lesson_evidence(profile, results, now.date(), now)
    if updated == profile:
        return []
    try:
        validate_profile(updated)
    except InvalidProfile:
        return []
    learner.skill_profile = updated  # a new object: JSON columns are not mutation-tracked
    flag_modified(learner, "skill_profile")
    if changes:
        capture_event(str(learner.id), "skills_lesson_evidence_applied", {
            "targets_changed": len(changes),
            "became_known": sum(1 for c in changes if c["to"] == "known"),
            "dropped": sum(1 for c in changes if c["to"] == "not_yet"),
        })
    return changes
