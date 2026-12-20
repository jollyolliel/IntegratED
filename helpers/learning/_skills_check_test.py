"""The skills check around the database: start, intake, answer, next step, finish a part, defer.

`_skills_check.py` decides; this module keeps one `LearningSession(session_type="skills_check")` per
learner holding the check's state in `subject_state["skills_check"]`, loads items from
`skills_check_items`, grades an answer against its key, and writes the result to the learner when a
part finishes (`skill_profile`, and the legacy level `subject_levels` still reads, ADR 0018).

Nothing here commits or touches the request: the route commits once per call, like the legacy
placement test, so a request that fails halfway leaves the check as it was. Calls that fire
analytics return the events instead of sending them (`Events`), and the route sends them after the
commit.
"""

import copy
import random
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, cast

from extensions import db
from helpers.learning import _skills_check as engine
from helpers.learning._skill_path import get_recommended_starts
from helpers.learning._skill_profile import (
    Profile,
    SkillEntry,
    merge_profiles,
    project_level,
    validate_profile,
)
from helpers.learning._skills import (
    LEGACY_SCALE,
    SCHEMA_VERSION,
    SKILLS,
    STRANDS,
    TAXONOMY_VERSION,
)
from models import Learner, LearningSession, SkillsCheckItem

__all__ = [
    "Advance",
    "Answered",
    "advance",
    "answer",
    "build_profile",
    "continue_to_part_two",
    "defer",
    "demo_done",
    "demo_format",
    "finish_part",
    "grade",
    "load_state",
    "needs_demo",
    "part_two_pending",
    "record_intake",
    "start",
    "tutor_text",
]

Events = list[tuple[str, dict[str, Any]]]
_SESSION_TYPE = "skills_check"


@dataclass
class Advance:
    """What to show next, the row behind an item, and the analytics events to send after the commit."""

    step: engine.Step
    row: SkillsCheckItem | None = None
    events: Events = field(default_factory=list)
    nudge: bool = False


@dataclass
class Answered:
    """The outcome of one answer: ignored (not the pending item), or graded."""

    ignored: bool = False
    practice: bool = False
    correct: bool | None = None
    answer: str | None = None
    events: Events = field(default_factory=list)


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def load_state(session: LearningSession) -> dict[str, Any]:
    """A copy of the check's state: change it, then `_save` it (a changed original would not be noticed)."""
    return copy.deepcopy(session.subject_state["skills_check"])


def _save(session: LearningSession, state: dict[str, Any]) -> None:
    """Reassign the column: JSON columns are not mutation-tracked."""
    session.subject_state = {**session.subject_state, "skills_check": state}
    session.count = state["budget"]["items"]


def start(learner: Learner, now: datetime | None = None) -> tuple[LearningSession, bool]:
    """The learner's skills-check session, created fresh if they have none.

    Returns:
        tuple[LearningSession, bool]: The session, and whether it was just created.
    """
    now = now or _now()
    session = db.session.scalar(
        db.select(LearningSession).filter_by(learner_id=learner.id, session_type=_SESSION_TYPE).with_for_update()
    )
    if session is not None:
        return session, False
    session = LearningSession(
        learner_id=learner.id, session_type=_SESSION_TYPE, asked_ids=[], history=[], count=0,
        subject_state={"skills_check": engine.new_check_state(now)},
    )
    db.session.add(session)
    db.session.flush()
    return session, True


# --- items --------------------------------------------------------------------------------------


def _item_dict(row: SkillsCheckItem) -> engine.Item:
    return {
        "id": row.id, "skill": row.skill, "difficulty": row.difficulty, "practice": row.practice,
        "target": row.target, "domain": row.domain, "content_type": row.content_type,
    }


class _Pool:
    """Items by skill, loaded once per call, as engine dicts; `row` finds the row behind an id."""

    def __init__(self) -> None:
        self.rows = {r.id: r for r in db.session.scalars(db.select(SkillsCheckItem).order_by(SkillsCheckItem.id))}
        self.by_skill: dict[str, list[engine.Item]] = {}
        for row in self.rows.values():
            self.by_skill.setdefault(row.skill, []).append(_item_dict(row))

    def __call__(self, skill_id: str) -> list[engine.Item]:
        return self.by_skill.get(skill_id, [])


def grade(row: SkillsCheckItem, payload: dict[str, Any]) -> bool:
    """Whether `payload` answers `row` correctly; a missing answer is wrong."""
    if row.content_type == "tutor_check":
        return payload.get("tutor_mark") == "yes"
    if row.content_type == "word_build":
        tiles = payload.get("tiles")
        return isinstance(tiles, list) and "".join(str(t) for t in tiles) == (row.answer or "")
    given = payload.get("answer")
    if not isinstance(given, str):
        return False
    if row.content_type == "open_answer":
        return " ".join(given.lower().split()) == " ".join((row.answer or "").lower().split())
    return given == row.answer


# --- events -------------------------------------------------------------------------------------


def _settled_events(state: dict[str, Any], before: set[str]) -> Events:
    events: Events = []
    for skill_id, entry in state["results"].items():
        if skill_id in before:
            continue
        events.append(("skills_check_skill_settled", {
            "skill": skill_id, "status": entry["status"], "confidence": entry.get("confidence"),
            "basis": entry["basis"], "reason": entry.get("reason"),
            "asked": entry.get("asked", 0), "correct": entry.get("correct", 0),
        }))
    return events


def _duration_s(state: dict[str, Any], now: datetime) -> int:
    return max(int((now - datetime.fromisoformat(state["started_at"])).total_seconds()), 0)


# --- stepping -----------------------------------------------------------------------------------


def advance(session: LearningSession, now: datetime | None = None, rng: random.Random | None = None) -> Advance:
    """Settle whatever is settled and say what to show: an intake question, an item, or a part end.

    Calling it again before an answer re-serves the same pending item (a reload never re-rolls).
    """
    now = now or _now()
    state = load_state(session)
    before = set(state["results"])
    pool = _Pool()
    engine.refresh_if_stale(state, now)
    step = engine.next_step(state, pool, now, rng)
    row = pool.rows.get(step["item"]["id"]) if step["kind"] == "item" else None
    _save(session, state)
    return Advance(step=step, row=row, events=_settled_events(state, before), nudge=engine.rapid_nudge(state))


def record_intake(session: LearningSession, step: str, value: Any, now: datetime | None = None) -> Events:
    """Store an intake answer. Raises `ValueError` for a wrong step or value."""
    now = now or _now()
    state = load_state(session)
    engine.record_intake(state, step, value)
    state["active_at"] = now.isoformat(timespec="seconds")
    events: Events = []
    if state["phase"] != "intake":
        intake = state["intake"]
        events.append(("skills_check_intake_completed", {
            "mode": state["mode"], "scripts_read": intake.get("scripts_read", []),
            "schooling": intake.get("schooling"), "english_speaking": intake.get("english_speaking"),
            "keyboard": intake.get("keyboard"),
        }))
    _save(session, state)
    return events


def answer(session: LearningSession, payload: dict[str, Any], now: datetime | None = None) -> Answered:
    """Grade the answer to the pending item and record it; any other item is ignored (double submit)."""
    now = now or _now()
    state = load_state(session)
    item_id = payload.get("item_id")
    if not engine.answer_is_pending(state, item_id):
        return Answered(ignored=True)
    row = db.session.get(SkillsCheckItem, item_id)
    if row is None:
        state["pending_item_id"] = None
        _save(session, state)
        return Answered(ignored=True)
    dont_know = bool(payload.get("dont_know"))
    marked_by = "tutor" if row.content_type == "tutor_check" else "auto"
    mark = payload.get("tutor_mark") if marked_by == "tutor" else None
    correct = grade(row, payload) and not dont_know
    rapid = bool(payload.get("rapid"))
    before = set(state["results"])
    settled = engine.apply_answer(
        state, _item_dict(row), correct=correct, now=now, dont_know=dont_know, rapid=rapid,
        unsure=mark == "unsure",
    )
    audio: dict[str, Any] = payload["audio"] if isinstance(payload.get("audio"), dict) else {}
    events: Events = [("skills_check_item_answered", {
        "item_key": row.item_key, "skill": row.skill, "strand": SKILLS[row.skill].strand,
        "content_type": row.content_type, "difficulty": row.difficulty, "is_correct": correct,
        "dont_know": dont_know, "rapid": rapid, "response_ms": _int(payload.get("response_ms")),
        "audio_plays": _int(audio.get("plays")), "audio_failed": bool(audio.get("failed")),
        "marked_by": marked_by, "tutor_mark": mark, "practice": row.practice,
    })]
    if settled or before != set(state["results"]):
        events += _settled_events(state, before)
    _save(session, state)
    return Answered(practice=row.practice, correct=correct, answer=row.answer if row.practice else None, events=events)


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def record_audio_failure(session: LearningSession, item_id: Any) -> bool:
    """Remember that the pending item's audio would not play (it unlocks the helper's text)."""
    state = load_state(session)
    if not engine.answer_is_pending(state, item_id):
        return False
    if item_id not in state["audio_failed_ids"]:
        state["audio_failed_ids"].append(item_id)
    _save(session, state)
    return True


def tutor_text(session: LearningSession, item_id: Any) -> str | None:
    """The helper's text for the pending item, only once its audio is known to have failed."""
    state = load_state(session)
    if not engine.answer_is_pending(state, item_id) or item_id not in state["audio_failed_ids"]:
        return None
    row = db.session.get(SkillsCheckItem, item_id)
    return row.tutor_text if row else None


def part_two_pending(learner: Learner) -> bool:
    """Whether `learner` has finished Part 1 and still has the Numbers check to do (the dashboard card)."""
    session = db.session.scalar(db.select(LearningSession).filter_by(learner_id=learner.id, session_type=_SESSION_TYPE))
    return bool(session and session.subject_state["skills_check"]["phase"] == "part1_done")


def demo_format(row: SkillsCheckItem) -> str | None:
    """The look of a multiple-choice item (`photo4`, `glyph2`...), which demos are shared across; None
    for a type with no demo (the helper's turn, spelling, a typed answer)."""
    if row.content_type != "multiple_choice":
        return None
    photos = any(isinstance(o, dict) and o.get("image") for o in row.options or [])
    return f"{'photo' if photos else 'glyph'}{len(row.options or [])}"


def needs_demo(session: LearningSession, row: SkillsCheckItem) -> bool:
    """Whether `row`, a practice item about to be shown, opens with a demonstration: its format has
    not been demonstrated in this check yet."""
    fmt = demo_format(row)
    return bool(row.practice and fmt and fmt not in session.subject_state["skills_check"].get("demos_seen", []))


def demo_done(session: LearningSession) -> None:
    """The demonstration of the pending practice item has played: its format is not shown again."""
    state = load_state(session)
    row = db.session.get(SkillsCheckItem, state["pending_item_id"]) if state["pending_item_id"] else None
    fmt = demo_format(row) if row is not None and row.practice else None
    if fmt and fmt not in state.setdefault("demos_seen", []):
        state["demos_seen"].append(fmt)
        _save(session, state)


def skip_after_audio_failure(session: LearningSession, item_id: Any) -> None:
    state = load_state(session)
    engine.audio_failed_skip(state, item_id)
    _save(session, state)


def no_helper(session: LearningSession) -> list[str]:
    state = load_state(session)
    settled = engine.no_tutor(state)
    _save(session, state)
    return settled


def continue_to_part_two(session: LearningSession) -> None:
    """"Keep going": Part 2 starts once Part 1 has ended."""
    state = load_state(session)
    if state["phase"] == "part1_done":
        engine.begin_part(state, 2)
        _save(session, state)


# --- the profile --------------------------------------------------------------------------------


def _part_skills(part: int) -> tuple[str, ...]:
    return engine.PART1_QUEUE if part == 1 else engine.PART2_QUEUE


def build_profile(state: dict[str, Any], now: datetime, *, part: int) -> Profile:
    """The profile one finished part of the check contributes (Part 2's skills, when it was not taken,
    are `not_assessed` with reason `part_not_taken`)."""
    stamp = now.isoformat(timespec="seconds")
    skills: dict[str, SkillEntry] = {}
    for skill_id in _part_skills(part):
        skills[skill_id] = state["results"].get(skill_id) or {
            "status": "not_assessed", "basis": "none", "confidence": None, "reason": "not_reached"}
    if part == 1:
        for skill_id in engine.PART2_QUEUE:
            skills.setdefault(skill_id, {
                "status": "not_assessed", "basis": "none", "confidence": None, "reason": "part_not_taken"})
    intake = state["intake"] if part == 1 else {}
    profile: Profile = {
        "schema_version": SCHEMA_VERSION, "taxonomy_version": TAXONOMY_VERSION, "language": "en",
        "updated_at": stamp,
        "administration": {
            "mode": state["mode"], "source": "skills_check",
            "parts_done": ["words_letters"] if part == 1 else ["numbers"],
            "item_count": state["budget"]["part_items"], "started_at": state["started_at"],
            "completed_at": stamp, "engine_version": engine.ENGINE_VERSION,
            "seen_item_ids": sorted(set(state["seen_item_ids"])),
        },
        "intake": cast("Any", dict(intake)),
        "skills": skills,
    }
    domains = {d: {"asked": t["asked"], "correct": t["correct"]} for d, t in state["domains"].items()} if part == 1 else {}
    if domains:
        profile["domains"] = cast("Any", domains)
    return profile


def finish_part(learner: Learner, session: LearningSession, part: int, now: datetime | None = None) -> tuple[Profile, Events]:
    """Write a finished part to the learner: the merged profile, the projected legacy level, the gate.

    Part 1 keeps the session (Part 2 may follow); Part 2 deletes it (ADR 0002). Finishing a part twice
    writes it once.

    Raises:
        ValueError: The part has not ended yet.
    """
    now = now or _now()
    state = load_state(session)
    wanted = "part1_done" if part == 1 else "done"
    if state["phase"] != wanted:
        raise ValueError(f"part {part} has not ended")
    flag = f"part{part}_written"
    if state.get(flag) and learner.skill_profile:
        return cast("Profile", learner.skill_profile), []
    new = build_profile(state, now, part=part)
    merged = merge_profiles(cast("Profile | None", learner.skill_profile), new)
    validate_profile(merged)
    learner.skill_profile = cast("dict[str, Any]", merged)
    level = project_level(merged)
    learner.subject_levels = {**(learner.subject_levels or {}), LEGACY_SCALE: level}
    learner.completed_map_test = True
    learner.map_test_deferred = False
    duration = _duration_s(state, now)
    events: Events = [("skills_check_part_completed", {
        "part": part, "item_count": state["budget"]["part_items"], "duration_s": duration, "mode": state["mode"]})]
    if part == 2:
        statuses = {k: v["status"] for k, v in merged["skills"].items()}
        events.append(("skills_check_completed", {
            "item_count": merged["administration"].get("item_count", 0), "duration_s": duration,
            "statuses": statuses, "legacy_level": level,
            "start_topic_ids": [s["topic_id"] for s in get_recommended_starts(learner)[:3]]}))
        db.session.delete(session)
    else:
        state[flag] = True
        _save(session, state)
    return merged, events


def defer(learner: Learner, session: LearningSession | None) -> Events:
    """"I'll do this later": past the gate, evidence kept, an earlier placement left alone (ADR 0004)."""
    learner.completed_map_test = True
    learner.map_test_deferred = True
    if not learner.skill_profile:
        learner.subject_levels = {}
    if session is None:
        return []
    state = load_state(session)
    return [("skills_check_deferred", {"part": state["part"], "item_count": state["budget"]["items"]})]


def strengths(profile: Profile) -> list[str]:
    """The strand stickers the end screen shows: a strand with any secure skill (words, numbers, reading)."""
    names = {"oral": "words", "print": "letters", "code": "reading", "num": "numbers"}
    secure = {SKILLS[s].strand for s, e in profile["skills"].items() if e["status"] == "secure" and s in SKILLS}
    return [names[strand] for strand in STRANDS if strand in secure][:3]
