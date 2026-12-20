"""The skills check's routing: which skill to ask next, which item, and what each answer settles.

Pure: the state is a plain dict (stored in `LearningSession.subject_state["skills_check"]`), items are
plain dicts, and nothing here reads a request or the database. The orchestration around it is
`_skills_check_test.py`; the rules are the tables of the design (ADR 0018):

* a skill is a **block** (a fixed number of items, easy first, stopping as soon as the outcome is
  decided), a **set** (letters or sight words, one item per target, set after set) or a **tutor** block
  (the helper marks each item);
* skills run in a fixed queue per part, each with a run condition. A skill whose condition fails settles
  at once with the listed outcome and costs no items, so the strands stay independent;
* a part has an item budget; what is left when it runs out settles `not_assessed`, reason `not_reached`.

`next_step` never mutates anything the caller has not already given it: it advances `state` in place and
returns what to show. `apply_answer` records one answer.
"""

import random
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from typing import Any, Literal, TypedDict, cast

from helpers.learning._skill_profile import SkillEntry, confidence_for, set_status
from helpers.learning._skills import (
    LETTER_SETS,
    SCRIPTS,
    SIGHT_WORD_SETS,
    SKILLS,
    SkillDef,
)

__all__ = [
    "BUDGETS",
    "ENGINE_VERSION",
    "INTAKE_STEPS",
    "PART1_QUEUE",
    "PART2_QUEUE",
    "STALE_AFTER",
    "Item",
    "Step",
    "answer_is_pending",
    "apply_answer",
    "audio_failed_skip",
    "begin_part",
    "check_phase",
    "intake_progress",
    "new_check_state",
    "next_step",
    "no_tutor",
    "record_intake",
    "refresh_if_stale",
]

ENGINE_VERSION = "1"
#: Scored items a part may ask before the rest of its queue settles `not_reached`.
BUDGETS = {1: 45, 2: 30}
#: Active seconds a part may take (12 and 8 minutes): what is left settles `not_reached` like the item cap.
#: Nothing on screen counts time; this only stops a check that drags (docs/learning/learner-journey.md).
TIME_BUDGETS = {1: 12 * 60, 2: 8 * 60}
#: A gap between two calls counts for at most this long: a break, a phone call, a closed tab is not work.
IDLE_CAP_SECONDS = 60
#: A check left this long restarts its in-progress skill; finished skills are kept.
STALE_AFTER = timedelta(days=21)

#: The helper's questions, in order, after "are you sitting with your learner?". A learner alone is
#: asked the first and the third themselves and the rest stay unanswered.
INTAKE_STEPS = ("scripts", "name_writing", "schooling", "english", "keyboard")
_SOLO_STEPS = ("scripts", "schooling")
_INTAKE_CHOICES: dict[str, tuple[str, ...]] = {
    "name_writing": ("fluent", "slow", "cannot"),
    "schooling": ("none", "1-2", "3-5", "6+"),
    "english": ("none", "words", "sentences", "conversation"),
    "keyboard": ("yes", "a_bit", "no"),
}
_INTAKE_FIELDS = {
    "scripts": "scripts_read", "name_writing": "l1_name_writing",
    "schooling": "schooling", "english": "english_speaking", "keyboard": "keyboard",
}

PART1_QUEUE: tuple[str, ...] = (
    "print.concepts", "print.letter_shapes", "en.oral.vocab_core", "en.oral.listening_instructions",
    "en.oral.speaking", "en.code.letter_sounds", "en.phon.syllables", "en.phon.initial_sound",
    "en.phon.blending", "en.code.decoding_cvc", "en.code.sight_words", "en.spelling.cvc",
    "en.code.decoding_digraphs", "en.code.decoding_long_vowels", "en.read.sentences", "en.read.passage",
    "en.grammar.basic", "en.grammar.present", "en.grammar.past", "en.oral.vocab_extended",
    "en.oral.listening_sentences", "en.oral.domains", "en.phon.rhyme",
)
PART2_QUEUE: tuple[str, ...] = (
    "num.quantity", "num.numerals_1digit", "en.num.number_words", "num.numerals_2digit", "num.money",
    "num.time_dates", "num.numerals_multidigit", "num.counting",
)

#: Latin-literate learners get this sample of eight letters instead of the whole alphabet.
_FAST_PATH_LETTERS = ("m", "s", "t", "b", "k", "g", "h", "j")
_FAST_PATH_SECURE = 7
_RANK = {"not_assessed": 0, "not_yet": 1, "emerging": 2, "secure": 3}
_RAPID_NUDGE = 3

Item = dict[str, Any]
Pool = Callable[[str], list[Item]]
Outcome = tuple[str, str, str | None, str | None]  # status, basis, confidence, reason


class Step(TypedDict, total=False):
    kind: Literal["intake", "item", "part_done", "done"]
    step: str
    item: Item
    practice: bool
    skill: str
    part: int


# --- state --------------------------------------------------------------------------------------


def new_check_state(now: datetime) -> dict[str, Any]:
    """A fresh check: waiting for the first intake answer ("are you sitting with your learner?")."""
    return {
        "v": 1, "mode": "tutor", "phase": "intake", "intake_step": "helper_present", "intake": {},
        "part": 1, "queue": [], "current": None, "pending_item_id": None, "results": {}, "items": {},
        "domains": {}, "practiced": [], "budget": {"part_items": 0, "items": 0, "part_seconds": 0},
        "seen_item_ids": [], "audio_failed_ids": [], "start_extended": False,
        "started_at": now.isoformat(timespec="seconds"), "active_at": now.isoformat(timespec="seconds"),
    }


def check_phase(state: Mapping[str, Any]) -> str:
    return state["phase"]


def intake_progress(state: Mapping[str, Any]) -> tuple[int, int]:
    """(answered, total) intake steps, for the helper's progress."""
    steps = _steps_for(state["mode"])
    done = 0 if state["intake_step"] == "helper_present" else len(steps) - len(_remaining(state))
    return done, len(steps)


def _steps_for(mode: str) -> tuple[str, ...]:
    return _SOLO_STEPS if mode == "solo" else INTAKE_STEPS


def _remaining(state: Mapping[str, Any]) -> list[str]:
    steps = _steps_for(state["mode"])
    step = state["intake_step"]
    if step == "helper_present":
        return list(steps)
    return list(steps[steps.index(step):]) if step in steps else []


def record_intake(state: dict[str, Any], step: str, value: Any) -> None:
    """Store one intake answer and advance; the last answer builds Part 1's queue.

    Raises:
        ValueError: `step` is not the one being asked, or `value` is not an allowed answer.
    """
    if state["phase"] != "intake" or step != state["intake_step"]:
        raise ValueError(f"intake is waiting for {state['intake_step']!r}, not {step!r}")
    if step == "helper_present":
        if value not in ("yes", "no"):
            raise ValueError("helper_present must be 'yes' or 'no'")
        state["mode"] = "tutor" if value == "yes" else "solo"
        state["intake"]["reported_by"] = "tutor" if value == "yes" else "learner"
        state["intake_step"] = _steps_for(state["mode"])[0]
        return
    stored = _intake_value(step, value)
    state["intake"][_INTAKE_FIELDS[step]] = stored
    steps = _steps_for(state["mode"])
    following = steps.index(step) + 1
    if following < len(steps):
        state["intake_step"] = steps[following]
        return
    state["intake_step"] = None
    begin_part(state, 1)


def _intake_value(step: str, value: Any) -> Any:
    if step == "scripts":
        if not isinstance(value, list) or len(set(value)) != len(value) or any(code not in SCRIPTS for code in value):
            raise ValueError("scripts holds an unknown script")
        return list(value)  # empty = "none of these"
    if value not in _INTAKE_CHOICES[step]:
        raise ValueError(f"{step} must be one of {', '.join(_INTAKE_CHOICES[step])}")
    return value


# --- queue, run conditions ----------------------------------------------------------------------


def begin_part(state: dict[str, Any], part: int) -> None:
    """Start Part 1 (after intake) or Part 2 ("Keep going" or the dashboard card)."""
    state["phase"] = f"part{part}"
    state["part"] = part
    state["current"] = None
    state["pending_item_id"] = None
    state["budget"]["part_items"] = 0
    state["budget"]["part_seconds"] = 0
    if part == 2:
        state["queue"] = list(PART2_QUEUE)
        return
    queue = list(PART1_QUEUE)
    if state["intake"].get("english_speaking") == "conversation":
        # Start one rung higher: a pass infers `vocab_core`, a fail tests it.
        state["start_extended"] = True
        queue.insert(queue.index("en.oral.vocab_core"), "en.oral.vocab_extended")
    state["queue"] = queue


def _rank(state: Mapping[str, Any], skill_id: str) -> int:
    return _RANK[state["results"].get(skill_id, {}).get("status", "not_assessed")]


def _latin(state: Mapping[str, Any]) -> bool:
    return "Latn" in state["intake"].get("scripts_read", [])


def _letters_known(state: Mapping[str, Any]) -> int:
    letters = state["items"].get("en.code.letter_sounds", {})
    return sum(1 for known in letters.values() if known in ("known", "likely"))


def _na(reason: str) -> Outcome:
    return ("not_assessed", "none", None, reason)


def _inferred(status: str, reason: str) -> Outcome:
    return (status, "inferred", "medium", reason)


def _gate(state: Mapping[str, Any], skill_id: str) -> Outcome | None:
    """What a skill settles as without being asked, or None when it should run (the §5.5 tables)."""
    rank = lambda other: _rank(state, other)
    secure, emerging = 3, 2
    tutor = state["mode"] == "tutor"
    match skill_id:
        case "print.concepts" | "print.letter_shapes":
            return _inferred("secure", "inferred_from_intake") if _latin(state) else None
        case "en.oral.vocab_core":
            extended = state["results"].get("en.oral.vocab_extended")
            if extended and extended["status"] == "secure" and extended["basis"] == "tested":
                return _inferred("secure", "pass")
        case "en.oral.speaking":
            return None if tutor else _na("no_tutor")
        case "en.phon.syllables" | "en.phon.initial_sound" | "en.phon.rhyme":
            return None if rank("en.oral.vocab_core") >= emerging and (
                skill_id != "en.phon.rhyme" or rank("en.oral.vocab_core") == secure
            ) else _na("needs_oral_english")
        case "en.phon.blending":
            ok = rank("en.code.letter_sounds") >= emerging or rank("en.phon.initial_sound") == secure
            return None if ok else _na("skipped_prerequisite")
        case "en.code.decoding_cvc":
            if _letters_known(state) >= 10 or _latin(state):
                return None
            return _inferred("not_yet", "skipped_prerequisite")
        case "en.code.sight_words":
            ok = rank("en.code.decoding_cvc") >= emerging or _latin(state)
            return None if ok else _na("skipped_prerequisite")
        case "en.spelling.cvc":
            return None if rank("en.code.decoding_cvc") >= emerging else _na("skipped_prerequisite")
        case "en.code.decoding_digraphs":
            return None if rank("en.code.decoding_cvc") == secure else _na("skipped_prerequisite")
        case "en.code.decoding_long_vowels":
            return None if rank("en.code.decoding_digraphs") == secure else _na("skipped_prerequisite")
        case "en.read.sentences":
            ok = rank("en.code.decoding_cvc") == secure and rank("en.code.sight_words") >= emerging
            return None if ok else _na("skipped_prerequisite")
        case "en.read.passage":
            return None if rank("en.read.sentences") == secure else _na("skipped_prerequisite")
        case "en.grammar.basic":
            return None if rank("en.read.passage") == secure else _na("skipped_prerequisite")
        case "en.grammar.present":
            return None if rank("en.grammar.basic") == secure else _na("skipped_prerequisite")
        case "en.grammar.past":
            return None if rank("en.grammar.present") == secure else _na("skipped_prerequisite")
        case "en.oral.vocab_extended":
            if state["start_extended"]:
                return None
            return None if rank("en.oral.vocab_core") == secure else _na("skipped_prerequisite")
        case "en.oral.listening_sentences":
            return None if rank("en.oral.listening_instructions") == secure else _na("skipped_prerequisite")
        case "en.oral.domains":
            return None if rank("en.oral.vocab_core") == secure else _na("skipped_prerequisite")
        case "num.numerals_2digit":
            return None if rank("num.numerals_1digit") >= emerging else _inferred("not_yet", "skipped_prerequisite")
        case "num.money" | "num.time_dates":
            return None if rank("num.numerals_1digit") >= emerging else _na("skipped_prerequisite")
        case "num.numerals_multidigit":
            return None if rank("num.numerals_2digit") == secure else _inferred("not_yet", "skipped_prerequisite")
        case "num.counting":
            if rank("num.numerals_1digit") == secure:
                return _inferred("secure", "pass")
            return None if tutor else _na("no_tutor")
    return None


# --- settling -----------------------------------------------------------------------------------


def _settle(
    state: dict[str, Any], skill_id: str, status: str, *, basis: str, reason: str | None,
    asked: int = 0, correct: int = 0, rapid: int = 0, dont_know: int = 0,
    confidence: str | None = "auto", now_iso: str | None = None,
) -> None:
    skill = SKILLS[skill_id]
    if status != "not_assessed" and skill.kind == "tutor" and skill.strand == "code" and status == "secure":
        status = "emerging"  # helper-only evidence never carries a reading skill above emerging
    entry = cast("SkillEntry", {"status": status, "basis": basis, "reason": reason})
    if status == "not_assessed":
        entry["confidence"] = None
    else:
        entry["confidence"] = cast("Any", (
            confidence_for(skill_id, cast("Any", status), asked=asked, correct=correct, basis=basis,
                           rapid_guesses=rapid, reason=reason)
            if confidence == "auto" else confidence
        ))
        entry.update({"asked": asked, "correct": correct, "options": skill.options})
        if rapid:
            entry["rapid_guesses"] = rapid
        if dont_know:
            entry["dont_know"] = dont_know
    if now_iso:
        entry["assessed_at"] = now_iso
    items = state["items"].get(skill_id)
    if items:
        entry["items"] = dict(items)
    state["results"][skill_id] = entry
    if state["current"] and state["current"]["skill"] == skill_id:
        state["current"] = None
        state["pending_item_id"] = None


def _settle_outcome(state: dict[str, Any], skill_id: str, outcome: Outcome) -> None:
    status, basis, confidence, reason = outcome
    _settle(state, skill_id, status, basis=basis, reason=reason, confidence=confidence)


def _settle_by_evidence(state: dict[str, Any], reason: str = "pool_empty") -> None:
    """Close the current skill on what it has: by proportion (80% secure, 60% emerging), low confidence."""
    cur = state["current"]
    skill_id = cur["skill"]
    skill = SKILLS[skill_id]
    asked, correct = cur["n"], cur["correct"]
    if asked == 0:
        _settle(state, skill_id, "not_assessed", basis="none", reason="not_reached")
        return
    if skill.kind == "set":
        status = set_status(skill_id, correct)
        reason = {"secure": "pass", "emerging": "emerging_band", "not_yet": "fail"}[status] if cur.get("finished") else reason
    else:
        ratio = correct / asked
        status = "secure" if ratio >= 0.8 else "emerging" if ratio >= 0.6 else "not_yet"
    basis = "tutor" if skill.kind == "tutor" else "tested"
    _settle(state, skill_id, status, basis=basis, reason=reason, asked=asked, correct=correct,
            rapid=cur["rapid"], dont_know=cur["dont_know"])


def _block_status(cur: Mapping[str, Any]) -> tuple[str, str] | None:
    """(status, reason) once the block's outcome is decided, else None (the §5.4 early-stop rules)."""
    n, c, size = cur["n"], cur["correct"], cur["size"]
    remaining = size - n
    if cur.get("quick") and n == 4 and c == 4:
        return "secure", "pass"
    if c >= cur["secure_at"]:
        return "secure", "pass"
    if c + remaining < cur["emerging_at"]:
        return "not_yet", "early_stop" if n < size else "fail"
    if n >= size:
        return ("emerging", "emerging_band") if c >= cur["emerging_at"] else ("not_yet", "fail")
    return None


# --- answers ------------------------------------------------------------------------------------


def apply_answer(
    state: dict[str, Any], item: Item, *, correct: bool, now: datetime,
    dont_know: bool = False, rapid: bool = False, unsure: bool = False,
) -> list[str]:
    """Record the answer to the pending item; returns the skills it settled (usually none or one).

    A practice item is never scored: answering it only ends the practice. "I don't know" and a
    helper's "not sure" count as not correct.
    """
    cur = state["current"]
    state["pending_item_id"] = None
    _tick(state, now)
    state["seen_item_ids"].append(item["id"])
    if cur is None or cur["skill"] != item["skill"]:
        return []
    if item.get("practice"):
        cur["practice_left"] = 0
        state["practiced"].append(item["skill"])
        return []
    correct = correct and not dont_know and not unsure
    cur["asked"].append(item["id"])
    cur["n"] += 1
    cur["correct"] += int(correct)
    cur["rapid"] += int(rapid)
    cur["dont_know"] += int(dont_know)
    cur["unsure"] += int(unsure)
    state["budget"]["part_items"] += 1
    state["budget"]["items"] += 1
    if item.get("domain"):
        tally = state["domains"].setdefault(item["domain"], {"asked": 0, "correct": 0})
        tally["asked"] += 1
        tally["correct"] += int(correct)
    skill = SKILLS[item["skill"]]
    if skill.kind == "set":
        _record_target(state, cur, item, correct)
        return []
    decided = _block_status(cur)
    if decided is None:
        return []
    status, reason = decided
    basis = "tutor" if skill.kind == "tutor" else "tested"
    _settle(state, skill.id, status, basis=basis, reason=reason, asked=cur["n"], correct=cur["correct"],
            rapid=cur["rapid"], dont_know=cur["dont_know"], now_iso=now.isoformat(timespec="seconds"))
    return [skill.id]


def _record_target(state: dict[str, Any], cur: dict[str, Any], item: Item, correct: bool) -> None:
    target = item.get("target")
    state["items"].setdefault(item["skill"], {})[target] = "known" if correct else "not_yet"
    cur["set_n"] += 1
    cur["set_correct"] += int(correct)


def answer_is_pending(state: Mapping[str, Any], item_id: Any) -> bool:
    return state["pending_item_id"] is not None and state["pending_item_id"] == item_id


def no_tutor(state: dict[str, Any]) -> list[str]:
    """"No helper now": the current helper-marked skill settles `not_assessed`, which is never a penalty."""
    cur = state["current"]
    if cur is None or SKILLS[cur["skill"]].kind != "tutor":
        return []
    skill_id = cur["skill"]
    _settle(state, skill_id, "not_assessed", basis="none", reason="no_tutor")
    return [skill_id]


def audio_failed_skip(state: dict[str, Any], item_id: int) -> None:
    """A solo learner whose audio would not play: the item is dropped unscored and never asked again."""
    if answer_is_pending(state, item_id):
        state["seen_item_ids"].append(item_id)
        state["pending_item_id"] = None


def _tick(state: dict[str, Any], now: datetime) -> None:
    """Add the time since the last call (at most `IDLE_CAP_SECONDS`) to the part's clock, and move `active_at`."""
    try:
        elapsed = (now - datetime.fromisoformat(state["active_at"])).total_seconds()
    except (KeyError, ValueError):
        elapsed = 0
    budget = state["budget"]
    budget["part_seconds"] = budget.get("part_seconds", 0) + int(min(max(elapsed, 0), IDLE_CAP_SECONDS))
    state["active_at"] = now.isoformat(timespec="seconds")


def _time_is_up(state: Mapping[str, Any]) -> bool:
    return state["budget"].get("part_seconds", 0) >= TIME_BUDGETS[state["part"]]


def refresh_if_stale(state: dict[str, Any], now: datetime) -> bool:
    """After 21 quiet days the in-progress skill starts over (finished skills stay); True if it did."""
    try:
        active = datetime.fromisoformat(state["active_at"])
    except (KeyError, ValueError):
        return False
    if now - active <= STALE_AFTER:
        _tick(state, now)
        return False
    state["active_at"] = now.isoformat(timespec="seconds")
    if state["current"] is None:
        return False
    state["queue"].insert(0, state["current"]["skill"])
    state["items"].pop(state["current"]["skill"], None)
    state["current"] = None
    state["pending_item_id"] = None
    return True


# --- serving ------------------------------------------------------------------------------------


def _scored(pool: Pool, skill_id: str) -> list[Item]:
    return [item for item in pool(skill_id) if not item.get("practice")]


def _start_skill(state: dict[str, Any], skill_id: str, pool: Pool) -> bool:
    """Open `skill_id` as the current skill; False (it settled instead) when it has no scored items."""
    skill = SKILLS[skill_id]
    if not _scored(pool, skill_id):
        _settle(state, skill_id, "not_assessed", basis="none", reason="not_reached")
        return False
    has_practice = any(item.get("practice") for item in pool(skill_id))
    cur: dict[str, Any] = {
        "skill": skill_id, "asked": [], "n": 0, "correct": 0, "rapid": 0, "dont_know": 0, "unsure": 0,
        "size": skill.block_size, "secure_at": skill.secure_at, "emerging_at": skill.emerging_at,
        "practice_left": 1 if has_practice and skill_id not in state["practiced"] else 0,
    }
    if skill_id == "print.concepts" and state["intake"].get("l1_name_writing") == "fluent" and any(
        code != "Latn" for code in state["intake"].get("scripts_read", [])
    ):
        cur["quick"] = True  # a reader of another script: stop at 4 of 4
    if skill.kind == "set":
        sets = LETTER_SETS if skill_id == "en.code.letter_sounds" else SIGHT_WORD_SETS
        fast = skill_id == "en.code.letter_sounds" and _latin(state)
        cur.update({"sets": [list(s) for s in sets], "set_index": 0, "set_n": 0, "set_correct": 0, "fast": fast,
                    "plan": list(_FAST_PATH_LETTERS) if fast else list(sets[0])})
    state["current"] = cur
    state.setdefault("items", {}).pop(skill_id, None)
    return True


def _pick_block_item(state: Mapping[str, Any], cur: Mapping[str, Any], pool: Pool, rng: random.Random) -> Item | None:
    seen = set(state["seen_item_ids"]) | set(cur["asked"])
    free = [item for item in _scored(pool, cur["skill"]) if item["id"] not in seen]
    if not free:
        return None
    easiest = min(item["difficulty"] for item in free)
    return rng.choice(sorted((i for i in free if i["difficulty"] == easiest), key=lambda i: i["id"]))


def _pick_set_item(state: dict[str, Any], cur: dict[str, Any], pool: Pool, rng: random.Random) -> Item | None:
    """The next target's item; a target without a free item is skipped (it stays untested)."""
    seen = set(state["seen_item_ids"]) | set(cur["asked"])
    while cur["plan"]:
        target = cur["plan"][0]
        free = [i for i in _scored(pool, cur["skill"]) if i.get("target") == target and i["id"] not in seen]
        if free:
            return rng.choice(sorted(free, key=lambda i: (i["difficulty"], i["id"])))
        cur["plan"].pop(0)
    return None


def _advance_set(state: dict[str, Any], cur: dict[str, Any], now_iso: str) -> bool:
    """The set just served is done: decide to continue (fills `plan`) or settle. True when it settled."""
    skill_id = cur["skill"]
    skill = SKILLS[skill_id]
    tested = set(state["items"].get(skill_id, {}))
    if cur["fast"]:
        cur["fast"] = False
        if cur["correct"] >= _FAST_PATH_SECURE:
            _settle(state, skill_id, "secure", basis="tested", reason="pass", asked=cur["n"], correct=cur["correct"],
                    rapid=cur["rapid"], dont_know=cur["dont_know"], confidence="medium", now_iso=now_iso)
            return True
        cur["set_index"] = -1  # fall back to the standard sequence, skipping what was tested
    else:
        cum_ok = 2 * cur["correct"] >= cur["n"]
        set_ok = 2 * cur["set_correct"] >= cur["set_n"] if cur["set_n"] else True
        if not (set_ok or cum_ok):
            return _finish_set(state, cur, skill, now_iso, "fail")
    cur["set_index"] += 1
    cur["set_n"], cur["set_correct"] = 0, 0
    while cur["set_index"] < len(cur["sets"]):
        cur["plan"] = [t for t in cur["sets"][cur["set_index"]] if t not in tested]
        if cur["plan"]:
            return False
        cur["set_index"] += 1
    return _finish_set(state, cur, skill, now_iso, None)


def _finish_set(state: dict[str, Any], cur: dict[str, Any], skill: SkillDef, now_iso: str, _why: str | None) -> bool:
    cur["finished"] = True
    _settle_by_evidence(state)
    state["results"][skill.id]["assessed_at"] = now_iso
    return True


def _exhaust_budget(state: dict[str, Any], now_iso: str) -> None:
    if state["current"]:
        _settle_by_evidence(state)
    for skill_id in state["queue"]:
        if skill_id not in state["results"]:
            _settle(state, skill_id, "not_assessed", basis="none", reason="not_reached")
    state["queue"] = []


def next_step(state: dict[str, Any], pool: Pool, now: datetime, rng: random.Random | None = None) -> Step:
    """Advance the check as far as it can go without an answer and say what to show.

    Skills whose run condition fails settle on the way; a skill with no items left settles on its
    evidence. Calling it again before the answer re-serves the same pending item.
    """
    rng = rng or random.Random()
    now_iso = now.isoformat(timespec="seconds")
    while True:
        phase = state["phase"]
        if phase == "intake":
            return {"kind": "intake", "step": state["intake_step"]}
        if phase == "part1_done":
            return {"kind": "part_done", "part": 1}
        if phase == "done":
            return {"kind": "done"}
        part = state["part"]
        if state["current"] is None:
            if state["budget"]["part_items"] >= BUDGETS[part] or _time_is_up(state) or not state["queue"]:
                _exhaust_budget(state, now_iso)
                state["phase"] = "part1_done" if part == 1 else "done"
                continue
            skill_id = state["queue"].pop(0)
            if skill_id in state["results"]:
                continue
            outcome = _gate(state, skill_id)
            if outcome is not None:
                _settle_outcome(state, skill_id, outcome)
                state["results"][skill_id]["assessed_at"] = now_iso
                continue
            _start_skill(state, skill_id, pool)
            continue
        cur = state["current"]
        if state["pending_item_id"] is not None:
            pending = next((i for i in pool(cur["skill"]) if i["id"] == state["pending_item_id"]), None)
            if pending is not None:
                return {"kind": "item", "item": pending, "practice": bool(pending.get("practice")), "skill": cur["skill"]}
            state["pending_item_id"] = None  # the item was pruned: serve another
        if state["budget"]["part_items"] >= BUDGETS[part] or _time_is_up(state):
            _exhaust_budget(state, now_iso)
            continue
        if cur["practice_left"]:
            practice = next((i for i in pool(cur["skill"]) if i.get("practice")), None)
            if practice is not None:
                state["pending_item_id"] = practice["id"]
                return {"kind": "item", "item": practice, "practice": True, "skill": cur["skill"]}
            cur["practice_left"] = 0
        skill = SKILLS[cur["skill"]]
        if skill.kind == "set":
            item = _pick_set_item(state, cur, pool, rng)
            if item is None:
                if _advance_set(state, cur, now_iso):
                    continue
                item = _pick_set_item(state, cur, pool, rng)
                if item is None:  # the next sets have no items at all
                    _finish_set(state, cur, skill, now_iso, None)
                    continue
            cur["plan"].remove(item["target"])
        else:
            item = _pick_block_item(state, cur, pool, rng)
            if item is None:
                _settle_by_evidence(state)
                state["results"][skill.id]["assessed_at"] = now_iso
                continue
        state["pending_item_id"] = item["id"]
        return {"kind": "item", "item": item, "practice": False, "skill": cur["skill"]}


def rapid_nudge(state: Mapping[str, Any]) -> bool:
    """Three rapid guesses in the current block: the helper is told to slow down."""
    cur = state["current"]
    return bool(cur and cur["rapid"] >= _RAPID_NUDGE)
