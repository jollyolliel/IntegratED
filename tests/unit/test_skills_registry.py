"""The skill registry (helpers/learning/_skills.py): the fixed vocabulary every profile, item and topic tag uses."""

import json
from pathlib import Path

import pytest

from helpers.learning._skills import (
    DOMAINS,
    INTAKE_LANGUAGES,
    LETTER_SETS,
    LETTERS,
    PARTS,
    SIGHT_WORD_SETS,
    SIGHT_WORDS,
    SKILLS,
    STRAND_LABEL_KEYS,
    STRANDS,
    TAXONOMY_VERSION,
)
from scripts.translation_keys import flatten_keys

pytestmark = pytest.mark.unit

EN_TRANSLATIONS = Path(__file__).resolve().parents[2] / "translations" / "en.json"


def test_every_skill_has_known_strand_and_part():
    for skill in SKILLS.values():
        assert skill.strand in STRANDS, skill.id
        assert skill.part in PARTS, skill.id
        assert skill.strand in PARTS[skill.part], skill.id


def test_the_registry_holds_the_thirty_two_skills_of_the_taxonomy():
    assert len(SKILLS) == 32
    assert all(skill_id == skill.id for skill_id, skill in SKILLS.items())
    assert TAXONOMY_VERSION == "2027.1"


def test_every_label_key_exists_in_english_translations():
    keys = set(flatten_keys(json.loads(EN_TRANSLATIONS.read_text(encoding="utf-8"))))
    wanted = [skill.label_key for skill in SKILLS.values()]
    wanted += STRAND_LABEL_KEYS.values()
    wanted += [f"skills.domain.{domain}" for domain in DOMAINS]
    missing = [key for key in wanted if key not in keys]
    assert missing == []


def test_letter_sets_cover_alphabet_once():
    flat = [letter for letter_set in LETTER_SETS for letter in letter_set]
    assert sorted(flat) == list("abcdefghijklmnopqrstuvwxyz")
    assert len(flat) == len(set(flat)) == 26
    assert LETTERS == tuple(flat)
    assert LETTER_SETS[0] == ("s", "a", "t", "p")


def test_sight_word_sets_cover_twenty_unique_words():
    flat = [word for word_set in SIGHT_WORD_SETS for word in word_set]
    assert len(flat) == len(set(flat)) == 20
    assert SIGHT_WORDS == tuple(flat)
    assert all(len(word_set) == 5 for word_set in SIGHT_WORD_SETS)


def test_set_skills_carry_their_targets_and_others_carry_none():
    assert SKILLS["en.code.letter_sounds"].targets == LETTERS
    assert SKILLS["en.code.sight_words"].targets == SIGHT_WORDS
    assert SKILLS["en.oral.vocab_core"].targets is None


def test_intake_languages_have_endonyms():
    assert "prs" in INTAKE_LANGUAGES and "ar" in INTAKE_LANGUAGES
    for code, endonym in INTAKE_LANGUAGES.items():
        assert code.isalpha() and code.islower()
        assert endonym.strip(), code
    assert INTAKE_LANGUAGES["ar"] == "العربية"


def test_block_skills_use_the_thresholds_of_their_option_count():
    four = SKILLS["en.oral.vocab_core"]
    assert (four.options, four.block_size, four.secure_at, four.emerging_at) == (4, 5, 4, 3)
    two = SKILLS["num.quantity"]
    assert (two.options, two.block_size, two.secure_at, two.emerging_at) == (2, 8, 7, 6)
    speaking = SKILLS["en.oral.speaking"]
    assert (speaking.kind, speaking.block_size, speaking.secure_at, speaking.emerging_at) == ("tutor", 4, 3, 1)


def test_set_skill_thresholds_follow_the_status_rules():
    letters = SKILLS["en.code.letter_sounds"]
    assert (letters.secure_at, letters.emerging_at) == (22, 6)
    words = SKILLS["en.code.sight_words"]
    assert (words.secure_at, words.emerging_at) == (16, 5)
