"""A complete sample skills profile, for the dev login and PR previews.

It is the profile of a learner who reads Dari in Arabic script, has six or more years of school and a
few English words: strong numeracy, early oral English, and seven likely letter sounds. Enough
variety to see every part of the profile card.
"""

from datetime import datetime, timedelta

from helpers.learning._skill_profile import Profile
from helpers.learning._skills import SCHEMA_VERSION, TAXONOMY_VERSION

__all__ = ["sample_profile"]


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def sample_profile(now: datetime) -> Profile:
    """The sample profile, checked at `now` (naive UTC)."""
    at = _stamp(now)

    def entry(status, confidence, basis, reason, asked, correct, options, **extra):
        return {
            "status": status, "confidence": confidence, "basis": basis, "reason": reason,
            "asked": asked, "correct": correct, "options": options, "assessed_at": at, **extra,
        }

    letters = {letter: "likely" for letter in "satngo"} | {"m": "likely"}
    letters |= {letter: "not_yet" for letter in "pidck"} | {"e": "untested"}
    return {
        "schema_version": SCHEMA_VERSION,
        "taxonomy_version": TAXONOMY_VERSION,
        "language": "en",
        "updated_at": at,
        "administration": {
            "mode": "tutor",
            "source": "skills_check",
            "parts_done": ["words_letters", "numbers"],
            "item_count": 58,
            "started_at": _stamp(now - timedelta(minutes=16)),
            "completed_at": at,
            "engine_version": "1",
        },
        "intake": {
            "home_languages": ["prs"],
            "scripts_read": ["Arab"],
            "l1_name_writing": "fluent",
            "schooling": "6+",
            "age": 16,
            "english_speaking": "words",
            "keyboard": "a_bit",
            "reported_by": "tutor",
        },
        "skills": {
            "print.concepts": entry("secure", "high", "tested", "pass", 7, 7, 2),
            "print.letter_shapes": entry("emerging", "medium", "tested", "emerging_band", 5, 3, 4),
            "en.oral.vocab_core": entry("emerging", "medium", "tested", "emerging_band", 5, 3, 4),
            "en.oral.listening_instructions": entry("not_yet", "high", "tested", "early_stop", 3, 0, 4),
            "en.oral.speaking": entry("emerging", "medium", "tutor", "emerging_band", 4, 2, 0),
            "en.code.letter_sounds": entry("emerging", "medium", "tested", "emerging_band", 12, 7, 4, items=letters),
            "en.code.decoding_cvc": {
                "status": "not_assessed", "confidence": None, "basis": "none", "reason": "skipped_prerequisite",
            },
            "en.phon.syllables": entry("secure", "high", "tested", "pass", 5, 5, 4),
            "num.quantity": entry("secure", "high", "tested", "pass", 7, 7, 2),
            "num.numerals_1digit": entry(
                "secure", "high", "tested", "pass", 4, 4, 4, items={"eastern_arabic": "known"}
            ),
            "num.numerals_multidigit": entry("secure", "medium", "tested", "pass", 5, 4, 4, ceiling=True),
            "en.num.number_words": entry("not_yet", "high", "tested", "early_stop", 3, 0, 4),
            "num.money": entry("secure", "medium", "tested", "pass", 5, 4, 4),
        },
        "domains": {
            "food_shopping": {"asked": 2, "correct": 2, "known": ["bread", "water"], "not_yet": []},
            "body_health": {"asked": 1, "correct": 0, "known": [], "not_yet": ["doctor"]},
        },
    }
