"""The "Skills Check" entry of `questions.json`: checking its items and counting its pools.

Items belong to a skill of the registry (`helpers/learning/_skills.py`), not to a course; the importer
stores them in `skills_check_items`, keyed by `item_key`. Validation here fails loudly like the rest
of `_validate.py`; a pool that is merely thin is a warning, because the engine copes with one
(`pool_empty`) and a half-written bank must never block a deploy.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from helpers.content._schema import SKILLS_CHECK_ENTRY
from helpers.learning._skills import DOMAINS, SKILLS, SkillDef

__all__ = ["POOL_MINIMUMS", "check_skills_entry", "declared_scale", "pool_warnings"]

_KEY = re.compile(r"^[a-z0-9][a-z0-9._-]{2,79}$")
_CONTENT_TYPES = ("multiple_choice", "tutor_check", "word_build", "open_answer")
_LETTER_SOUNDS = "en.code.letter_sounds"

#: The smallest pool that serves one administration plus a re-check without repeating an item:
#: about twice the block, or two items per target. Skills not listed need no pool (the spoken
#: letter grid is generated from the letter list).
POOL_MINIMUMS: dict[str, int] = {
    "print.concepts": 16, "print.letter_shapes": 12,
    "en.oral.vocab_core": 15, "en.oral.vocab_extended": 15, "en.oral.domains": 24,
    "en.oral.listening_instructions": 12, "en.oral.listening_sentences": 12, "en.oral.speaking": 8,
    "en.code.letter_sounds": 52, "en.phon.syllables": 12, "en.phon.initial_sound": 12, "en.phon.rhyme": 12,
    "en.phon.blending": 12, "en.code.decoding_cvc": 15, "en.code.decoding_digraphs": 12,
    "en.code.decoding_long_vowels": 15, "en.code.sight_words": 40, "en.spelling.cvc": 10,
    "en.read.sentences": 12, "en.read.passage": 8, "en.grammar.basic": 10, "en.grammar.present": 10,
    "en.grammar.past": 10, "num.quantity": 16, "num.numerals_1digit": 12, "num.numerals_2digit": 12,
    "num.numerals_multidigit": 12, "en.num.number_words": 15, "num.money": 12, "num.time_dates": 12,
    "num.counting": 3,
}


def _unsafe(key: Any) -> bool:
    return not isinstance(key, str) or not key or key.startswith("/") or ".." in key.split("/")


def _check_options(item: dict[str, Any], skill: SkillDef, path: str, problems: list[str]) -> None:
    options = item.get("options")
    wanted = 2 if skill.options == 2 else 4
    if not isinstance(options, list) or len(options) != wanted:
        problems.append(f"{path}: a multiple_choice item needs exactly {wanted} options for {skill.id}")
        return
    values: list[Any] = []
    for number, option in enumerate(options, 1):
        where = f"{path} > option {number}"
        if not isinstance(option, dict) or not isinstance(option.get("value"), str) or not option["value"]:
            problems.append(f"{where}: needs a 'value'")
            continue
        values.append(option["value"])
        has_image, has_glyph = "image" in option, "glyph" in option
        if has_image == has_glyph or not (option.get("image") or option.get("glyph")):
            problems.append(f"{where}: needs exactly one of image or glyph")
        elif has_image:
            if _unsafe(option["image"]):
                problems.append(f"{where}: image must be a bucket key under content/images/")
            if not option.get("alt"):
                problems.append(f"{where}: an image needs alt text")
    if len(set(values)) != len(values):
        problems.append(f"{path}: option values must be unique")
    elif item.get("answer") not in values:
        problems.append(f"{path}: answer {item.get('answer')!r} is not one of the option values")


def _check_item(item: Any, number: int, problems: list[str]) -> str | None:
    """Check one item; returns its `item_key` when it has a usable one."""
    key = item.get("item_key") if isinstance(item, dict) else None
    path = f"{SKILLS_CHECK_ENTRY} > {key or f'item {number}'}"
    if not isinstance(item, dict):
        problems.append(f"{path}: must be an object")
        return None
    if not isinstance(key, str) or not _KEY.match(key):
        problems.append(f"{path}: item_key must match {_KEY.pattern}")
        key = None
    skill = SKILLS.get(item.get("skill", ""))
    if skill is None:
        problems.append(f"{path}: unknown skill {item.get('skill')!r}")
        return key
    if item.get("difficulty") not in (1, 2, 3):
        problems.append(f"{path}: difficulty must be 1, 2 or 3")
    content_type = item.get("content_type")
    if content_type not in _CONTENT_TYPES:
        problems.append(f"{path}: unknown content_type {content_type!r}")
    elif content_type == "open_answer" and not skill.id.startswith("en.grammar."):
        problems.append(f"{path}: open_answer is only for en.grammar.* skills")
    ipa = item.get("prompt_ipa")
    if ipa is not None and not (isinstance(ipa, str) and ipa.strip() and len(ipa) <= 40 and "/" not in ipa):
        problems.append(f"{path}: prompt_ipa must be the sound's IPA symbols, without slashes (for example s)")
    if content_type != "tutor_check" and not (item.get("prompt") or item.get("prompt_audio") or ipa):
        problems.append(f"{path}: needs a prompt, a prompt_ipa or a recorded prompt_audio")
    if not item.get("tutor_text"):
        problems.append(f"{path}: missing tutor_text")
    if skill.strand == "oral" and not item.get("domain"):
        problems.append(f"{path}: an oral skill item needs a domain")
    if item.get("domain") is not None and item["domain"] not in DOMAINS:
        problems.append(f"{path}: unknown domain {item['domain']!r}")
    target = item.get("target")
    if skill.kind == "set" and not target:
        problems.append(f"{path}: a {skill.id} item needs a target")
    if target and skill.targets is not None and target not in skill.targets:
        problems.append(f"{path}: target {target!r} is not one of the targets of {skill.id}")
    if skill.id == _LETTER_SOUNDS and not (item.get("prompt_audio") or ipa):
        problems.append(f"{path}: letter-sound items need a prompt_ipa or a recorded prompt_audio (TTS says a letter's name, not its sound)")
    if content_type == "multiple_choice":
        _check_options(item, skill, path, problems)
    elif content_type == "tutor_check":
        if not item.get("criterion"):
            problems.append(f"{path}: a tutor_check item needs a criterion")
        stimulus = item.get("stimulus")
        if stimulus is not None and not (isinstance(stimulus, dict) and ("image" in stimulus) != ("glyph" in stimulus)):
            problems.append(f"{path}: stimulus must hold exactly one of image or glyph")
    elif content_type == "word_build":
        tiles, answer = item.get("tiles"), item.get("answer")
        if not (isinstance(tiles, list) and 4 <= len(tiles) <= 6 and all(isinstance(t, str) and len(t) == 1 for t in tiles)):
            problems.append(f"{path}: tiles must be 4 to 6 single letters")
        elif not isinstance(answer, str) or Counter(answer) - Counter(tiles):
            problems.append(f"{path}: tiles cannot spell the answer {answer!r}")
        elif item.get("slots") not in (None, len(answer)):
            problems.append(f"{path}: slots must equal the length of the answer")
    elif content_type == "open_answer" and not item.get("answer"):
        problems.append(f"{path}: an open_answer item needs an answer")
    return key


def declared_scale(entry: dict[str, Any]) -> tuple[str, int] | None:
    """The placement scale the "Skills Check" entry declares with `projects_to`: its name and level count.

    The skills profile projects onto one level (`project_level`) for the course bands. Declaring the
    scale here lets a content file drop the old placement questions and keep its course bands.
    """
    declared = entry.get("projects_to")
    if isinstance(declared, dict) and isinstance(declared.get("scale"), str) and declared["scale"] \
            and isinstance(declared.get("levels"), int) and not isinstance(declared["levels"], bool) \
            and declared["levels"] >= 1:
        return declared["scale"], declared["levels"]
    return None


def check_skills_entry(entry: dict[str, Any], problems: list[str]) -> None:
    """Add to `problems` every way the "Skills Check" entry breaks the contract."""
    if "projects_to" in entry and declared_scale(entry) is None:
        problems.append(f"{SKILLS_CHECK_ENTRY}: 'projects_to' must be {{\"scale\": name, \"levels\": whole number, 1 or more}}")
    items = entry.get("items")
    if not isinstance(items, list):
        problems.append(f"{SKILLS_CHECK_ENTRY}: needs an 'items' list")
        return
    seen: set[str] = set()
    practiced: set[str] = set()
    scored: set[str] = set()
    for number, item in enumerate(items, 1):
        key = _check_item(item, number, problems)
        if key is not None:
            if key in seen:
                problems.append(f"{SKILLS_CHECK_ENTRY} > {key}: appears twice; the second would overwrite the first")
            seen.add(key)
        if isinstance(item, dict) and item.get("skill") in SKILLS:
            (practiced if item.get("practice") else scored).add(item["skill"])
    for skill_id in sorted(scored - practiced):
        problems.append(f"{SKILLS_CHECK_ENTRY}: {skill_id} has no practice item (practice: true)")


def pool_warnings(data: list[Any]) -> list[str]:
    """One line per skill whose scored pool is under its minimum; empty when the file has no entry."""
    entry = next((e for e in data if e.get("name") == SKILLS_CHECK_ENTRY), None)
    if entry is None:
        return []
    counts = Counter(i["skill"] for i in entry.get("items", []) if not i.get("practice"))
    return [
        f"{SKILLS_CHECK_ENTRY}: {skill_id} has {counts[skill_id]} scored item{'s' if counts[skill_id] != 1 else ''}, "
        f"needs {minimum}"
        for skill_id, minimum in POOL_MINIMUMS.items()
        if counts[skill_id] < minimum
    ]
