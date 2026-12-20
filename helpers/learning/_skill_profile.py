"""The skills profile: what a learner can do, skill by skill, with how sure we are.

A profile is a plain dict (`Profile`), stored in `Learner.skill_profile`. `None` there means *no
profile*; it is never defaulted to an empty one. This module holds the pure rules around it:
validating a profile, upgrading an old one on read, turning it into the single legacy level that
course banding still uses, the coarse profile computed for learners placed by the old map test,
confidence, merging two administrations, and strengths. The only database-adjacent function,
`effective_profile`, reads attributes off the learner and runs no query.
"""

import copy
import logging
import re
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal, TypedDict

from helpers.learning._course_placement import assessed_level
from helpers.learning._skills import (
    DOMAINS,
    LEGACY_SCALE,
    SCHEMA_VERSION,
    SKILLS,
    STRANDS,
    TAXONOMY_RENAMES,
    TAXONOMY_VERSION,
    SkillDef,
)

__all__ = [
    "Administration",
    "Confidence",
    "DomainEntry",
    "Intake",
    "InvalidProfile",
    "Profile",
    "SkillEntry",
    "Status",
    "Strength",
    "coarse_profile_from_level",
    "confidence_for",
    "displayed_confidence",
    "effective_profile",
    "merge_profiles",
    "profile_strengths",
    "project_level",
    "set_status",
    "upgrade_profile",
    "validate_profile",
]

logger = logging.getLogger(__name__)

Status = Literal["not_yet", "emerging", "secure", "not_assessed"]
Confidence = Literal["low", "medium", "high"]

#: How long a status is trusted at full confidence. After this it drops one step when read.
STALE_AFTER = timedelta(days=56)

_STATUSES = ("not_yet", "emerging", "secure", "not_assessed")
_CONFIDENCES = ("low", "medium", "high")
_BASES = ("tested", "tutor", "inferred", "lessons", "legacy", "none")
_REASONS = (
    "pass", "fail", "emerging_band", "early_stop", "ceiling", "pool_empty", "skipped_prerequisite",
    "needs_oral_english", "inferred_from_intake", "no_tutor", "not_reached", "part_not_taken",
    "legacy_single_level",
)
_ITEM_STATES = ("known", "likely", "not_yet", "untested")
_MODES = ("tutor", "solo", "legacy")
_SOURCES = ("skills_check", "recheck", "legacy_placement")
_PARTS_DONE = ("words_letters", "numbers")
_INTAKE_ENUMS: dict[str, tuple[Any, ...]] = {
    "l1_name_writing": ("fluent", "slow", "cannot", None),
    "schooling": ("none", "1-2", "3-5", "6+", None),
    "english_speaking": ("none", "words", "sentences", "conversation", None),
    "keyboard": ("yes", "a_bit", "no", None),
    "reported_by": ("tutor", "learner", None),
}
_SCRIPT_CODES = ("Arab", "Latn", "Cyrl", "Ethi", "Beng", "Deva", "other")
_TAXONOMY_PATTERN = re.compile(r"^[0-9]{4}\.[0-9]+$")


class SkillEntry(TypedDict, total=False):
    """One skill's result. `items` is the per-target detail (letters, words)."""

    status: Status
    confidence: Confidence | None
    basis: str
    reason: str | None
    ceiling: bool
    asked: int
    correct: int
    options: int
    rapid_guesses: int
    dont_know: int
    assessed_at: str | None
    items: dict[str, str]
    # Schema v2: the days a letter or word was first-try right (`ok`) or wrong (`miss`) in a lesson,
    # and per day how many of this skill's lesson questions were right and asked: [right, asked].
    days: dict[str, dict[str, list[str]]]
    lesson_days: dict[str, list[int]]
    attempts: list[dict[str, str]]


class DomainEntry(TypedDict, total=False):
    asked: int
    correct: int
    known: list[str]
    not_yet: list[str]


class Intake(TypedDict, total=False):
    scripts_read: list[str]
    l1_name_writing: str | None
    schooling: str | None
    age: int | None
    english_speaking: str | None
    keyboard: str | None
    reported_by: str | None


class Administration(TypedDict, total=False):
    mode: str
    source: str
    parts_done: list[str]
    item_count: int
    started_at: str | None
    completed_at: str | None
    engine_version: str
    # Schema v2: when the last light re-check finished, and the ids of the skills-check items the
    # learner has seen, so a re-check serves new ones.
    rechecked_at: str | None
    recheck_requested_at: str | None
    recheck_deferred_on: str | None
    seen_item_ids: list[int]


class LegacyInfo(TypedDict, total=False):
    subject_levels: dict[str, int]


class Profile(TypedDict, total=False):
    schema_version: int
    taxonomy_version: str
    language: str
    updated_at: str | None
    administration: Administration
    intake: Intake
    skills: dict[str, SkillEntry]
    domains: dict[str, DomainEntry]
    legacy: LegacyInfo


class Strength(TypedDict, total=False):
    """Something a learner is good at that the learning path does not cover."""

    kind: Literal["skills", "script", "english"]
    strand: str
    skills: list[str]
    script: str
    level: str


class InvalidProfile(ValueError):
    """A profile that breaks the schema; `problems` lists each broken rule."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


# --- validation ---------------------------------------------------------------------------------


def _parse_time(value: Any) -> datetime | None:
    """A stored timestamp as naive UTC, or None when it is absent or unreadable."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed.astimezone(UTC).replace(tzinfo=None) if parsed.tzinfo else parsed


def _non_negative_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _check_skill(skill_id: str, entry: Any, problems: list[str]) -> None:
    if skill_id not in SKILLS:
        problems.append(f"unknown skill {skill_id!r}")
        return
    if not isinstance(entry, dict):
        problems.append(f"{skill_id}: entry must be an object")
        return
    skill = SKILLS[skill_id]
    status = entry.get("status")
    if status not in _STATUSES:
        problems.append(f"{skill_id}: status {status!r} is not one of {', '.join(_STATUSES)}")
    if entry.get("basis") not in _BASES:
        problems.append(f"{skill_id}: basis {entry.get('basis')!r} is not one of {', '.join(_BASES)}")
    confidence = entry.get("confidence")
    if confidence is not None and confidence not in _CONFIDENCES:
        problems.append(f"{skill_id}: confidence {confidence!r} is not low, medium or high")
    reason = entry.get("reason")
    if reason is not None and reason not in _REASONS:
        problems.append(f"{skill_id}: reason {reason!r} is not a known reason")
    if status == "not_assessed":
        if confidence is not None:
            problems.append(f"{skill_id}: a not_assessed skill must have no confidence")
        if entry.get("basis") not in ("none", "legacy"):
            problems.append(f"{skill_id}: a not_assessed skill has basis none or legacy")
        if reason is None:
            problems.append(f"{skill_id}: a not_assessed skill needs a reason")
    elif status in _STATUSES and confidence is None:
        problems.append(f"{skill_id}: an assessed skill needs a confidence")
    for field in ("asked", "correct", "rapid_guesses", "dont_know"):
        if field in entry and not _non_negative_int(entry[field]):
            problems.append(f"{skill_id}: {field} must be a non-negative integer")
    asked, correct = entry.get("asked"), entry.get("correct")
    if _non_negative_int(asked) and _non_negative_int(correct) and correct > asked:
        problems.append(f"{skill_id}: correct {correct} is above asked {asked}")
    if "options" in entry and entry["options"] not in (0, 2, 4):
        problems.append(f"{skill_id}: options must be 0, 2 or 4")
    for key, state in (entry.get("items") or {}).items():
        if skill.targets is None or key not in skill.targets:
            problems.append(f"{skill_id}: items key {key!r} is not a target of the skill")
        if state not in _ITEM_STATES:
            problems.append(f"{skill_id}: items state {state!r} is not one of {', '.join(_ITEM_STATES)}")
    _check_evidence_days(skill_id, skill, entry, problems)
    attempts = entry.get("attempts")
    if attempts is not None:
        if not skill_id.startswith("en.spelling."):
            problems.append(f"{skill_id}: attempts are only kept for spelling skills")
        elif len(attempts) > 10 or any(
            not isinstance(a, dict) or set(a) != {"target", "given"} or any(len(str(v)) > 12 for v in a.values())
            for a in attempts
        ):
            problems.append(f"{skill_id}: attempts holds at most 10 target/given pairs of 12 characters")


def _is_day(value: Any) -> bool:
    try:
        date.fromisoformat(str(value))
    except ValueError:
        return False
    return isinstance(value, str)


def _check_evidence_days(skill_id: str, skill: SkillDef, entry: dict[str, Any], problems: list[str]) -> None:
    """The schema v2 day stamps of one skill entry."""
    for target, record in (entry.get("days") or {}).items():
        if skill.targets is None or target not in skill.targets:
            problems.append(f"{skill_id}: days key {target!r} is not a target of the skill")
        if not (isinstance(record, dict) and set(record) <= {"ok", "miss"}
                and all(isinstance(v, list) and all(_is_day(d) for d in v) for v in record.values())):
            problems.append(f"{skill_id}: days for {target!r} must hold lists of dates under ok and miss")
    for day, counts in (entry.get("lesson_days") or {}).items():
        if not (_is_day(day) and isinstance(counts, list) and len(counts) == 2
                and all(_non_negative_int(n) for n in counts) and counts[0] <= counts[1]):
            problems.append(f"{skill_id}: lesson_days {day!r} must map a date to [right, asked]")


def _check_context(profile: dict[str, Any], problems: list[str]) -> None:
    """The envelope of a profile: version, administration, intake, domains, legacy."""
    if profile.get("schema_version") != SCHEMA_VERSION:
        problems.append(f"schema_version must be {SCHEMA_VERSION}")
    if not _TAXONOMY_PATTERN.match(str(profile.get("taxonomy_version", ""))):
        problems.append("taxonomy_version must look like 2027.1")
    if profile.get("language") != "en":
        problems.append("language must be 'en'")
    administration = profile.get("administration")
    if not isinstance(administration, dict):
        problems.append("administration must be an object")
        administration = {}
    else:
        if administration.get("mode") not in _MODES:
            problems.append(f"administration mode must be one of {', '.join(_MODES)}")
        if administration.get("source") not in _SOURCES:
            problems.append(f"administration source must be one of {', '.join(_SOURCES)}")
        if not set(administration.get("parts_done", [])) <= set(_PARTS_DONE):
            problems.append("administration parts_done holds an unknown part")
        if "item_count" in administration and not _non_negative_int(administration["item_count"]):
            problems.append("administration item_count must be a non-negative integer")
        seen = administration.get("seen_item_ids", [])
        if not (isinstance(seen, list) and all(_non_negative_int(n) for n in seen)):
            problems.append("administration seen_item_ids must be a list of item ids")
        for key in ("rechecked_at", "recheck_requested_at"):
            stamp = administration.get(key)
            if stamp is not None and _parse_time(stamp) is None:
                problems.append(f"administration {key} must be a date-time")
    updated_at = profile.get("updated_at")
    if updated_at is None and administration.get("mode") == "legacy":
        pass
    elif _parse_time(updated_at) is None:
        problems.append("updated_at must be a date-time")
    intake = profile.get("intake")
    if not isinstance(intake, dict):
        problems.append("intake must be an object")
    else:
        for field, allowed in _INTAKE_ENUMS.items():
            if field in intake and intake[field] not in allowed:
                problems.append(f"intake {field} {intake[field]!r} is not allowed")
        if not set(intake.get("scripts_read", [])) <= set(_SCRIPT_CODES):
            problems.append("intake scripts_read holds an unknown script")
        age = intake.get("age")
        if age is not None and not (isinstance(age, int) and 5 <= age <= 30):
            problems.append("intake age must be between 5 and 30")
    for domain, entry in (profile.get("domains") or {}).items():
        if domain not in DOMAINS:
            problems.append(f"unknown domain {domain!r}")
        elif not (
            isinstance(entry, dict)
            and _non_negative_int(entry.get("asked"))
            and _non_negative_int(entry.get("correct"))
            and entry["correct"] <= entry["asked"]
        ):
            problems.append(f"domain {domain}: asked and correct must be counts, correct not above asked")
    legacy = profile.get("legacy")
    if legacy is not None and not (
        isinstance(legacy, dict)
        and all(isinstance(level, int) for level in (legacy.get("subject_levels") or {}).values())
    ):
        problems.append("legacy subject_levels must map scales to integer levels")


def validate_profile(profile: Any) -> None:
    """Raise `InvalidProfile`, listing every broken rule, unless `profile` follows the current schema.

    Use it before a profile is written. Readers do not call it: an old profile has to keep rendering,
    so `upgrade_profile` drops what it no longer knows instead of raising.
    """
    if not isinstance(profile, dict):
        raise InvalidProfile(["a profile must be an object"])
    problems: list[str] = []
    missing = [key for key in ("schema_version", "taxonomy_version", "language", "administration", "intake", "skills") if key not in profile]
    problems += [f"{key} is required" for key in missing]
    _check_context(profile, problems)
    skills = profile.get("skills")
    if isinstance(skills, dict):
        for skill_id, entry in skills.items():
            _check_skill(skill_id, entry, problems)
    elif "skills" in profile:
        problems.append("skills must be an object")
    if problems:
        raise InvalidProfile(problems)


# --- upgrading on read --------------------------------------------------------------------------

def _v1_to_v2(profile: Profile) -> Profile:
    """v2 adds per-letter day stamps: every skill that keeps item-level detail starts with none."""
    for entry in profile.get("skills", {}).values():
        if entry.get("items") is not None:
            entry.setdefault("days", {})
    profile["schema_version"] = 2
    return profile


#: Schema upgraders keyed by the version they upgrade *from*.
_UPGRADERS: dict[int, Callable[[Profile], Profile]] = {1: _v1_to_v2}


def upgrade_profile(profile: Profile) -> Profile:
    """A copy of `profile` in the current schema and taxonomy.

    Renamed skills move to their new ID, skills the registry no longer knows are dropped with a
    logged warning, and older schema versions run through their upgraders. Never raises on content,
    and never writes anything back.
    """
    upgraded: Profile = copy.deepcopy(profile)
    version = upgraded.get("schema_version", SCHEMA_VERSION)
    while version < SCHEMA_VERSION and version in _UPGRADERS:
        upgraded = _UPGRADERS[version](upgraded)
        version = upgraded["schema_version"]
    skills = upgraded.get("skills", {})
    for old_id, new_id in TAXONOMY_RENAMES.items():
        if old_id in skills:
            entry = skills.pop(old_id)
            skills.setdefault(new_id, entry)
    for skill_id in [skill_id for skill_id in skills if skill_id not in SKILLS]:
        logger.warning("Dropping unknown skill %s from a skills profile", skill_id)
        del skills[skill_id]
    upgraded["skills"] = skills
    upgraded["taxonomy_version"] = TAXONOMY_VERSION
    return upgraded


# --- statuses and confidence --------------------------------------------------------------------


def set_status(skill_id: str, known: int) -> Status:
    """The status of a set skill (letter sounds, sight words) from how many targets are known or likely."""
    skill = SKILLS[skill_id]
    if known >= skill.secure_at:
        return "secure"
    return "emerging" if known >= skill.emerging_at else "not_yet"


def _evidence_confidence(skill: SkillDef, status: Status, asked: int, correct: int) -> Confidence:
    """How clear the result is on its own: far from the threshold is high, on it is medium."""
    if status == "secure":
        if skill.kind == "set":
            return "high" if correct >= skill.secure_at + 2 else "medium"
        slack = skill.block_size - skill.secure_at
        return "high" if asked - correct < slack else "medium"
    if status == "not_yet":
        clear_at = max(skill.emerging_at - 3, 0) if skill.kind == "set" else 1
        return "high" if correct <= clear_at else "medium"
    return "medium"


def confidence_for(
    skill_id: str,
    status: Status,
    *,
    asked: int,
    correct: int,
    basis: str,
    rapid_guesses: int = 0,
    reason: str | None = None,
) -> Confidence | None:
    """How far to trust a freshly settled status; None when nothing was assessed.

    High needs a clear result from auto-scored items: a pass with a miss to spare, or a fail with at
    most one correct. A result on the threshold is medium. Helper-marked, inferred and lesson
    evidence never rises above medium, nor does a block with 2-3 rapid guesses. Low is for legacy
    evidence, a pool that ran out before a decision, 4 or more rapid guesses, and an emerging status
    on a 2-option block (a pure guesser reaches it 14.5% of the time).
    """
    if status == "not_assessed":
        return None
    skill = SKILLS[skill_id]
    if basis == "legacy" or reason == "pool_empty" or rapid_guesses >= 4:
        return "low"
    if skill.options == 2 and status == "emerging":
        return "low"
    confidence = _evidence_confidence(skill, status, asked, correct)
    if basis in ("tutor", "inferred", "lessons") or rapid_guesses >= 2:
        return "medium" if confidence == "high" else confidence
    return confidence


def displayed_confidence(entry: SkillEntry, now: datetime) -> Confidence | None:
    """The confidence to show for `entry` at `now` (naive UTC): one step lower once it is over 56 days old.

    Applied when a profile is read and never stored, so a profile ages without any job rewriting it.
    """
    confidence = entry.get("confidence")
    assessed = _parse_time(entry.get("assessed_at"))
    if confidence is None or assessed is None or now - assessed <= STALE_AFTER:
        return confidence
    return {"high": "medium", "medium": "low", "low": "low"}[confidence]


# --- the legacy level ---------------------------------------------------------------------------

_RANK: dict[str, int] = {"not_assessed": 0, "not_yet": 0, "emerging": 1, "secure": 2}
_EMERGING, _SECURE = 1, 2
LEGACY_MAX_LEVEL = 10


def _rank(profile: Profile) -> Callable[[str], int]:
    skills = profile.get("skills", {})
    return lambda skill_id: _RANK[skills.get(skill_id, {}).get("status", "not_assessed")]


def project_level(profile: Profile) -> int:
    """The single placement level a profile projects onto, 1 to 10.

    The highest level L for which every condition from level 2 up to L holds, so a gap low down caps
    the level however strong the skills above it are. Course banding and the old readers of
    `subject_levels` use this; the profile itself is the real result.
    """
    rank = _rank(profile)
    conditions: dict[int, bool] = {
        2: rank("en.code.letter_sounds") >= _EMERGING,
        3: rank("en.code.letter_sounds") >= _SECURE,
        4: rank("en.code.decoding_cvc") >= _SECURE,
        5: rank("en.code.decoding_digraphs") >= _SECURE and rank("en.code.sight_words") >= _EMERGING,
        6: rank("en.code.decoding_long_vowels") >= _SECURE and rank("en.read.sentences") >= _SECURE,
        7: rank("en.oral.listening_sentences") >= _SECURE,
        8: rank("en.oral.domains") >= _SECURE and rank("en.read.passage") >= _SECURE,
        9: rank("en.grammar.basic") >= _SECURE,
        10: rank("en.grammar.present") >= _SECURE,
    }
    level = 1
    for candidate in range(2, LEGACY_MAX_LEVEL + 1):
        if not conditions[candidate]:
            break
        level = candidate
    return level


#: Skill → (level where it reads as emerging, level from which it reads as secure or None).
_LEGACY_BANDS: dict[str, tuple[int, int | None]] = {
    "en.oral.vocab_core": (2, 3),
    "en.code.letter_sounds": (2, 3),
    "en.code.decoding_cvc": (3, 4),
    "en.code.decoding_digraphs": (4, 5),
    "en.code.sight_words": (4, 5),
    "en.read.sentences": (4, 5),
    "en.code.decoding_long_vowels": (5, 6),
    "en.read.passage": (6, 7),
    "en.oral.listening_instructions": (6, 7),
    "en.oral.listening_sentences": (6, 7),
    "en.oral.domains": (7, 8),
    "en.grammar.basic": (8, 9),
    "en.grammar.present": (9, 10),
    "en.grammar.past": (10, None),
}


def coarse_profile_from_level(level: int, *, scale: str = LEGACY_SCALE) -> Profile:
    """The profile an old single-level placement implies, with low confidence throughout.

    A skill is secure from its band's level up and emerging at the one level below it. Everything
    else is `not_assessed`, never `not_yet`: the old test was noisy and mixed several abilities, so
    a missing result is no evidence of a gap. `project_level` of the result is `level`.
    """
    level = min(max(int(level), 1), LEGACY_MAX_LEVEL)
    skills: dict[str, SkillEntry] = {}
    for skill_id in SKILLS:
        emerging_at, secure_from = _LEGACY_BANDS.get(skill_id, (None, None))
        if secure_from is not None and level >= secure_from:
            status: Status = "secure"
        elif emerging_at is not None and level == emerging_at:
            status = "emerging"
        else:
            status = "not_assessed"
        skills[skill_id] = {
            "status": status,
            "confidence": None if status == "not_assessed" else "low",
            "basis": "legacy",
            "reason": "legacy_single_level",
            "assessed_at": None,
        }
    return {
        "schema_version": SCHEMA_VERSION,
        "taxonomy_version": TAXONOMY_VERSION,
        "language": "en",
        "updated_at": None,
        "administration": {"mode": "legacy", "source": "legacy_placement"},
        "intake": {},
        "skills": skills,
        "legacy": {"subject_levels": {scale: level}},
    }


def effective_profile(learner: Any) -> Profile | None:
    """The profile to show for `learner`, or None when they have none.

    A stored profile wins. Otherwise a learner placed by the old map test (`completed_map_test` and
    not deferred, with a level on the legacy scale) gets a coarse profile computed on the spot.
    Nothing is written, so no data migration is needed and a later skills check simply replaces it.
    """
    stored = getattr(learner, "skill_profile", None)
    if stored:
        return upgrade_profile(stored)
    assessed = bool(learner.completed_map_test) and not learner.map_test_deferred
    raw = (learner.subject_levels or {}).get(LEGACY_SCALE)
    if assessed and raw is not None:
        return coarse_profile_from_level(assessed_level(raw))
    return None


# --- merging two administrations ----------------------------------------------------------------


def merge_profiles(old: Profile | None, new: Profile) -> Profile:
    """`old` updated with `new`: newer skill and domain entries replace older ones, the rest stay.

    Intake fields replace only when the new value is not None. The administration joins the two
    parts of one check: parts done are combined, item counts add up and the start time is the
    earlier one.
    """
    merged: Profile = copy.deepcopy(new)
    if old is None:
        return merged
    old = copy.deepcopy(old)
    merged["skills"] = {**old.get("skills", {}), **merged.get("skills", {})}
    domains = {**old.get("domains", {}), **merged.get("domains", {})}
    if domains:
        merged["domains"] = domains
    intake: Intake = old.get("intake", {})
    intake.update({k: v for k, v in new.get("intake", {}).items() if v is not None})  # ty: ignore[invalid-argument-type]
    merged["intake"] = intake
    before, after = old.get("administration", {}), merged.get("administration", {})
    parts = list(before.get("parts_done", []))
    parts += [part for part in after.get("parts_done", []) if part not in parts]
    administration: Administration = {**before, **after}
    if parts:
        administration["parts_done"] = parts
    seen = sorted(set(before.get("seen_item_ids", [])) | set(after.get("seen_item_ids", [])))
    if seen:
        administration["seen_item_ids"] = seen
    if "item_count" in before or "item_count" in after:
        administration["item_count"] = before.get("item_count", 0) + after.get("item_count", 0)
    starts = [t for t in (before.get("started_at"), after.get("started_at")) if t]
    if starts:
        administration["started_at"] = min(starts)
    merged["administration"] = administration
    return merged


# --- strengths ----------------------------------------------------------------------------------


def profile_strengths(profile: Profile) -> list[Strength]:
    """What this learner is good at that the learning path does not cover.

    Secure numbers skills always count. Secure oral and print skills, a script other than Latin that
    they read, and spoken English in sentences count while letter sounds are not yet secure, since
    only then does the path start below what they can do. Inferred and legacy evidence is not
    enough to call something a strength.
    """
    skills = profile.get("skills", {})
    intake = profile.get("intake", {})
    reads_code = skills.get("en.code.letter_sounds", {}).get("status") == "secure"
    strengths: list[Strength] = []
    for strand in STRANDS:
        if strand == "code" or (strand != "num" and reads_code):
            continue
        secure = [
            skill_id
            for skill_id, skill in SKILLS.items()
            if skill.strand == strand
            and skills.get(skill_id, {}).get("status") == "secure"
            and skills[skill_id].get("basis") in ("tested", "tutor", "lessons")
        ]
        if secure:
            strengths.append({"kind": "skills", "strand": strand, "skills": secure})
    strengths += [
        {"kind": "script", "script": script}
        for script in intake.get("scripts_read", [])
        if script not in ("Latn", "other")
    ]
    spoken = intake.get("english_speaking")
    if spoken in ("sentences", "conversation") and not reads_code:
        strengths.append({"kind": "english", "level": str(spoken)})
    return strengths
