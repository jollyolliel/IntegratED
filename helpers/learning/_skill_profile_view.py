"""The skills profile as the staff card shows it: plain rows, cells and translation keys.

`skill_profile_card` turns a `Profile` into what `components/skill_profile_card.jx` renders, so the
template holds no rules. Every user-facing word is a translation key; the only literal text is data
that must look the same in every UI language (letters, sight words, language endonyms).
"""

from datetime import datetime
from typing import Literal, TypedDict

from helpers.learning._skill_path import PathReading
from helpers.learning._skill_profile import (
    Profile,
    SkillEntry,
    displayed_confidence,
    profile_strengths,
)
from helpers.learning._skills import (
    DOMAINS,
    LETTERS,
    SCRIPTS,
    SIGHT_WORDS,
    SKILLS,
    STRAND_LABEL_KEYS,
    STRANDS,
)

__all__ = ["CardView", "profile_source", "skill_profile_card"]

#: Shape first, colour second: an empty ring, a half disc, a full disc, a dash.
_GLYPHS = {"not_yet": "○", "emerging": "◐", "secure": "●", "not_assessed": "–"}
_SCHOOLING_KEYS = {
    "none": "skills.intake.schooling_none",
    "1-2": "skills.intake.schooling_1_2",
    "3-5": "skills.intake.schooling_3_5",
    "6+": "skills.intake.schooling_6_plus",
}
_WRITING_KEYS = {
    "fluent": "skills.intake.writing_fluent",
    "slow": "skills.intake.writing_slow",
    "cannot": "skills.intake.writing_cannot",
}


class SkillRow(TypedDict):
    id: str
    label_key: str
    status: str
    glyph: str
    confidence: str | None
    unsure: bool
    correct: int | None
    asked: int | None


class StrandView(TypedDict):
    strand: str
    label_key: str
    skills: list[SkillRow]


class TargetCell(TypedDict):
    value: str
    state: str


class DomainRow(TypedDict):
    label_key: str
    known: list[str]
    not_yet: list[str]


class StrengthView(TypedDict, total=False):
    kind: str
    strand_key: str
    skill_keys: list[str]
    script_key: str
    level: str


class IntakeView(TypedDict):
    scripts: list[str]
    no_script: bool
    schooling_key: str | None
    age: int | None
    name_writing_key: str | None
    any: bool


class NextStepView(TypedDict):
    """A next step as the card prints it: the key, its values, the script's name key if it has one."""

    key: str
    params: dict[str, str]
    script_key: str | None
    topic_title: str | None


class CardView(TypedDict):
    legacy: bool
    checked_at: datetime | None
    mode_key: str | None
    strengths: list[StrengthView]
    strands: list[StrandView]
    letters: list[TargetCell] | None
    sight_words: list[TargetCell] | None
    domains: list[DomainRow]
    intake: IntakeView
    next_steps: list[NextStepView]
    no_lesson: list[str]


def profile_source(profile: Profile) -> Literal["skills_check", "legacy"]:
    """Where a profile came from, as the analytics event names it."""
    return "legacy" if profile.get("administration", {}).get("source") == "legacy_placement" else "skills_check"


def _row(skill_id: str, entry: SkillEntry | None, now: datetime) -> SkillRow:
    entry = entry or {"status": "not_assessed"}
    status = entry.get("status", "not_assessed")
    confidence = displayed_confidence(entry, now) if status != "not_assessed" else None
    has_counts = status != "not_assessed" and entry.get("asked")
    return {
        "id": skill_id,
        "label_key": SKILLS[skill_id].label_key,
        "status": status,
        "glyph": _GLYPHS[status],
        "confidence": confidence,
        "unsure": confidence == "low",
        "correct": entry.get("correct") if has_counts else None,
        "asked": entry.get("asked") if has_counts else None,
    }


def _cells(entry: SkillEntry | None, targets: tuple[str, ...]) -> list[TargetCell] | None:
    """One cell per target, or None when the skill has no item-level detail to show."""
    items = (entry or {}).get("items")
    if not items:
        return None
    return [{"value": target, "state": items.get(target, "untested")} for target in targets]


def _intake(profile: Profile) -> IntakeView:
    intake = profile.get("intake", {})
    scripts = [SCRIPTS[code] for code in intake.get("scripts_read", []) if code in SCRIPTS]
    schooling = intake.get("schooling")
    writing = intake.get("l1_name_writing")
    view: IntakeView = {
        "scripts": scripts,
        "no_script": "scripts_read" in intake and not scripts,
        "schooling_key": _SCHOOLING_KEYS.get(schooling) if schooling else None,
        "age": intake.get("age"),
        "name_writing_key": _WRITING_KEYS.get(writing) if writing else None,
        "any": False,
    }
    view["any"] = bool(
        scripts or view["no_script"] or view["schooling_key"] or view["age"] or view["name_writing_key"]
    )
    return view


def _strengths(profile: Profile) -> list[StrengthView]:
    views: list[StrengthView] = []
    for strength in profile_strengths(profile):
        kind = strength["kind"]
        if kind == "skills":
            views.append(
                {
                    "kind": kind,
                    "strand_key": STRAND_LABEL_KEYS[strength["strand"]],
                    "skill_keys": [SKILLS[skill_id].label_key for skill_id in strength["skills"]],
                }
            )
        elif kind == "script":
            views.append({"kind": kind, "script_key": SCRIPTS[strength["script"]]})
        else:
            views.append({"kind": kind, "level": strength["level"]})
    return views


def _next_steps(path: PathReading | None) -> list[NextStepView]:
    views: list[NextStepView] = []
    for step in (path or {}).get("steps", []):
        params = dict(step["params"])
        script = params.pop("script", None)
        views.append(
            {
                "key": step["key"],
                "params": params,
                "script_key": SCRIPTS.get(script) if script else None,
                "topic_title": step["topic_title"],
            }
        )
    return views


def skill_profile_card(profile: Profile, now: datetime, path: PathReading | None = None) -> CardView:
    """Everything the profile card renders for `profile` as read at `now` (naive UTC). `path` adds the
    next steps and the letters with no lesson (`read_path`); without it the card has neither."""
    skills = profile.get("skills", {})
    administration = profile.get("administration", {})
    legacy = profile_source(profile) == "legacy"
    checked = administration.get("rechecked_at") or administration.get("completed_at") or profile.get("updated_at")
    try:
        checked_at = datetime.fromisoformat(checked).replace(tzinfo=None) if checked else None
    except ValueError:
        checked_at = None
    domains = profile.get("domains", {})
    return {
        "legacy": legacy,
        "checked_at": checked_at,
        "mode_key": None if legacy else f"teacher.skills_profile.mode_{administration.get('mode', 'tutor')}",
        "strengths": [] if legacy else _strengths(profile),
        "strands": [
            {
                "strand": strand,
                "label_key": STRAND_LABEL_KEYS[strand],
                "skills": [_row(s.id, skills.get(s.id), now) for s in SKILLS.values() if s.strand == strand],
            }
            for strand in STRANDS
        ],
        "letters": _cells(skills.get("en.code.letter_sounds"), LETTERS),
        "sight_words": _cells(skills.get("en.code.sight_words"), SIGHT_WORDS),
        "domains": [
            {
                "label_key": f"skills.domain.{domain}",
                "known": list(domains[domain].get("known", [])),
                "not_yet": list(domains[domain].get("not_yet", [])),
            }
            for domain in DOMAINS
            if domain in domains
        ],
        "intake": _intake(profile),
        "next_steps": [] if legacy else _next_steps(path),
        "no_lesson": [] if legacy or not path else list(path["no_lesson"]),
    }
