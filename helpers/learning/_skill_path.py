"""From a skills profile to the learning path: where each strand starts, which letters and words to
teach next, and what to tell the helper.

Topics carry `skills`, `targets` and `strand` tags (`Topic`, set in `questions.json`). A topic is
*covered* when the profile shows what it teaches as known: every target it lists is `known` or
`likely`, and every skill it lists without targets is `secure`. A skill the topic lists targets for is
judged by those targets alone, since a letter set can be secure-by-count while a topic still teaches a
letter the learner lacks. A strand starts at its first topic, in path order, that is not covered; a
skill that was not assessed counts as not secure, so the start errs low. Topics with no tags are not
part of any strand: never a start, never a skip.

The rules take plain topic objects in path order and a profile, so they are checked without a
database; `get_recommended_starts` and `get_gap_queue` add the lookups. Earlier covered topics are
only reported (`skip_topic_ids`): they are never marked complete, so XP and "done" stay work done.
"""

from collections.abc import Sequence
from typing import Any, Literal, TypedDict

from extensions import db
from helpers.learning._skill_profile import Profile, upgrade_profile
from helpers.learning._skills import LETTER_SETS, SKILLS, STRANDS

__all__ = [
    "START_PRIORITY",
    "Gap",
    "NextStep",
    "PathReading",
    "StrandStart",
    "gap_queue",
    "get_gap_queue",
    "get_recommended_starts",
    "next_steps",
    "path_order",
    "path_topics",
    "read_path",
    "stored_profile",
    "strand_starts",
    "topic_strand",
]

#: Which strand's start the dashboard and course list show first; the others are the "Your map" row.
START_PRIORITY = ("code", "oral", "num", "print")
MAX_NEXT_STEPS = 3
_KNOWN = ("known", "likely")
#: Gap order: a letter not yet known comes before one never tested, and before one only likely.
_GAP_RANK = {"not_yet": 0, "untested": 1, "likely": 2}


class StrandStart(TypedDict):
    strand: Literal["oral", "print", "code", "num"]
    topic_id: int
    topic_title: str
    course: str
    subject_id: int
    skills: list[str]
    reason: str
    skip_topic_ids: list[int]


class Gap(TypedDict):
    skill: str
    target: str
    state: str
    topic_id: int | None
    topic_title: str | None


class NextStep(TypedDict):
    """One line for the helper: a translation key, its values, and the topic it links to (if any)."""

    key: str
    params: dict[str, str]
    topic_id: int | None
    topic_title: str | None


class PathReading(TypedDict):
    """A learner's profile read against the path, for the staff card."""

    steps: list[NextStep]
    no_lesson: list[str]


def topic_strand(topic: Any) -> str | None:
    """The strand a topic belongs to: its own tag, else the strand of its first skill, else None."""
    if topic.strand:
        return topic.strand
    for skill_id in topic.skills or []:
        if skill_id in SKILLS:
            return SKILLS[skill_id].strand
    return None


def _status(profile: Profile, skill_id: str) -> str:
    return profile.get("skills", {}).get(skill_id, {}).get("status", "not_assessed")


def _target_state(profile: Profile, skill_id: str, target: str) -> str:
    return profile.get("skills", {}).get(skill_id, {}).get("items", {}).get(target, "untested")


def _owners(topic: Any) -> dict[str, str]:
    """Each target of a topic mapped to the first of its skills that lists it."""
    owners: dict[str, str] = {}
    for target in topic.targets or []:
        for skill_id in topic.skills or []:
            if skill_id in SKILLS and target in (SKILLS[skill_id].targets or ()):
                owners[target] = skill_id
                break
    return owners


def _covered(profile: Profile, topic: Any) -> bool | None:
    """Whether the profile shows `topic` as already known; None for a topic with no tags."""
    if not (topic.skills or topic.targets):
        return None
    owners = _owners(topic)
    if any(_target_state(profile, skill, target) not in _KNOWN for target, skill in owners.items()):
        return False
    judged_by_targets = set(owners.values())
    return all(_status(profile, skill) == "secure" for skill in topic.skills or [] if skill not in judged_by_targets)


def strand_starts(profile: Profile, topics: Sequence[Any]) -> list[StrandStart]:
    """The start of each strand that has one, in `START_PRIORITY` order.

    Args:
        profile (Profile): The learner's stored skills profile.
        topics (Sequence[Any]): Every learning topic in path order.

    Returns:
        list[StrandStart]: One entry per strand with a topic not yet covered; a strand whose tagged
            topics are all covered, or that has none, is left out.
    """
    starts: list[StrandStart] = []
    for strand in START_PRIORITY:
        covered_ids: list[int] = []
        for topic in topics:
            if topic_strand(topic) != strand:
                continue
            covered = _covered(profile, topic)
            if covered is None:
                continue
            if covered:
                covered_ids.append(topic.id)
                continue
            starts.append(
                {
                    "strand": strand,
                    "topic_id": topic.id,
                    "topic_title": topic.title,
                    "course": topic.subject.name,
                    "subject_id": topic.subject_id,
                    "skills": list(topic.skills or []),
                    "reason": "targets_to_learn" if topic.targets else "skill_to_learn",
                    "skip_topic_ids": covered_ids,
                }
            )
            break
    return starts


def gap_queue(profile: Profile, topics: Sequence[Any], strand: str = "code") -> list[Gap]:
    """The letters and words of `strand` still to learn, most urgent first.

    Targets not yet known come first, then ones never tested, then ones only likely, each in the
    skill's own order (letter sets S1 to S7). Each is mapped to the first topic, in path order, that
    lists it; none means the path has no lesson for it yet. A skill that was not assessed adds nothing.
    """
    gaps: list[Gap] = []
    for skill in SKILLS.values():
        if skill.strand != strand or skill.kind != "set" or not skill.targets:
            continue
        entry = profile.get("skills", {}).get(skill.id)
        if not entry or entry.get("status") == "not_assessed":
            continue
        order = {target: n for n, target in enumerate(skill.targets)}
        wanted = [(t, _target_state(profile, skill.id, t)) for t in skill.targets]
        for target, state in sorted((w for w in wanted if w[1] not in ("known",)), key=lambda w: (_GAP_RANK.get(w[1], 1), order[w[0]])):
            teacher = next((t for t in topics if target in (t.targets or []) and skill.id in (t.skills or [])), None)
            gaps.append(
                {
                    "skill": skill.id,
                    "target": target,
                    "state": state,
                    "topic_id": teacher.id if teacher else None,
                    "topic_title": teacher.title if teacher else None,
                }
            )
    return gaps


def _letter_steps(profile: Profile, gaps: list[Gap]) -> list[NextStep]:
    letters = [g for g in gaps if g["skill"] == "en.code.letter_sounds"]
    if not letters:
        return []
    steps: list[NextStep] = []
    unknown = [g for g in letters if g["state"] != "likely"]
    if unknown:
        unknown_targets = {g["target"] for g in unknown}
        for number, letter_set in enumerate(LETTER_SETS, 1):
            missing = [letter for letter in letter_set if letter in unknown_targets]
            if missing:
                first = next(g for g in unknown if g["target"] in missing)
                steps.append(
                    {
                        "key": "skills.next.letters_start_set",
                        "params": {"set": str(number), "letters": ", ".join(missing)},
                        "topic_id": first["topic_id"],
                        "topic_title": first["topic_title"],
                    }
                )
                break
    likely = [g for g in letters if g["state"] == "likely"]
    if likely:
        steps.append(
            {
                "key": "skills.next.review_letters",
                "params": {"letters": ", ".join(g["target"] for g in likely)},
                "topic_id": likely[0]["topic_id"],
                "topic_title": likely[0]["topic_title"],
            }
        )
    return steps


def next_steps(profile: Profile, starts: list[StrandStart], gaps: list[Gap]) -> list[NextStep]:
    """Up to three things for the helper to do with this learner next, most useful first."""
    by_strand = {start["strand"]: start for start in starts}
    skills = profile.get("skills", {})
    steps: list[NextStep] = []
    letters = skills.get("en.code.letter_sounds", {})
    if letters.get("status") == "not_yet" and "oral" in by_strand:
        oral = by_strand["oral"]
        steps.append({"key": "skills.next.oral_first", "params": {}, "topic_id": oral["topic_id"], "topic_title": oral["topic_title"]})
    steps += _letter_steps(profile, gaps)
    counts = _status(profile, "num.counting") == "secure" or _status(profile, "num.quantity") == "secure"
    if counts and _status(profile, "en.num.number_words") != "secure":
        num = by_strand.get("num")
        steps.append(
            {
                "key": "skills.next.number_words",
                "params": {},
                "topic_id": num["topic_id"] if num else None,
                "topic_title": num["topic_title"] if num else None,
            }
        )
    if letters.get("status") != "secure":
        script = next((s for s in profile.get("intake", {}).get("scripts_read", []) if s not in ("Latn", "other")), None)
        if script:
            steps.append({"key": "skills.next.script_transfer", "params": {"script": script}, "topic_id": None, "topic_title": None})
    if _status(profile, "en.oral.speaking") == "not_assessed":
        steps.append({"key": "skills.next.recheck_speaking", "params": {}, "topic_id": None, "topic_title": None})
    return steps[:MAX_NEXT_STEPS]


# --- reading the database -----------------------------------------------------------------------


def path_order(topics: Sequence[Any]) -> list[Any]:
    """`topics` (with their subjects loaded, placement-only scales left out) in path order: course
    band, then topic level, then id."""
    learning = [t for t in topics if not t.subject.map_test_only]
    return sorted(learning, key=lambda t: (t.subject.placement_min_level or 0, t.subject_id, t.level, t.id))


def path_topics() -> list[Any]:
    """Every learning topic in path order."""
    from sqlalchemy.orm import selectinload

    from models import Topic

    return path_order(db.session.scalars(db.select(Topic).options(selectinload(Topic.subject))).all())


def stored_profile(learner: Any) -> Profile | None:
    """The profile the learner's own skills check or lessons wrote; the coarse one computed from an
    old level is deliberately not used to place anyone."""
    stored = getattr(learner, "skill_profile", None)
    return upgrade_profile(stored) if stored else None


def get_recommended_starts(learner: Any, topics: Sequence[Any] | None = None) -> list[StrandStart]:
    """Where each strand starts for `learner`; empty without a stored profile or any tagged topic."""
    profile = stored_profile(learner)
    if profile is None:
        return []
    return strand_starts(profile, topics if topics is not None else path_topics())


def get_gap_queue(learner: Any, strand: str = "code", topics: Sequence[Any] | None = None) -> list[Gap]:
    """The letters and words of `strand` the learner still needs, with the topic that teaches each."""
    profile = stored_profile(learner)
    if profile is None or strand not in STRANDS:
        return []
    return gap_queue(profile, topics if topics is not None else path_topics(), strand)


def read_path(learner: Any) -> PathReading | None:
    """What the staff card shows beside the profile: the next steps, and the letters the path has no
    lesson for. None for a learner with no stored profile (an old-test placement is not read)."""
    profile = stored_profile(learner)
    if profile is None:
        return None
    topics = path_topics()
    starts = strand_starts(profile, topics)
    gaps = gap_queue(profile, topics)
    return {
        "steps": next_steps(profile, starts, gaps),
        "no_lesson": [g["target"] for g in gaps if g["topic_id"] is None and g["skill"] == "en.code.letter_sounds"],
    }
