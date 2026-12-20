"""What lessons tell the skills profile (`helpers/learning/_lesson_evidence.py`), and the v1 to v2 upgrade.

First-try results from finished lessons move letters and words between `untested`, `not_yet`, `likely`
and `known`, and can lift or lower a whole skill, but only on evidence from different days: in-session
accuracy overstates learning, so one good day is never enough.
"""

from datetime import date, datetime

import pytest

from helpers.learning._lesson_evidence import apply_lesson_evidence
from helpers.learning._skill_profile import upgrade_profile, validate_profile
from helpers.learning._skills import LETTERS, SCHEMA_VERSION

pytestmark = pytest.mark.unit

LS = "en.code.letter_sounds"
CVC = "en.code.decoding_cvc"
NOW = datetime(2027, 2, 10, 9, 0)


def _letters(**states):
    return {letter: states.get(letter, "untested") for letter in LETTERS}


def _profile(skills):
    return {
        "schema_version": SCHEMA_VERSION, "taxonomy_version": "2027.1", "language": "en", "updated_at": "2027-02-01T09:00:00",
        "administration": {"mode": "tutor", "source": "skills_check", "parts_done": ["words_letters", "numbers"]},
        "intake": {}, "skills": skills,
    }


def _entry(status="emerging", **extra):
    return {"status": status, "confidence": "medium", "basis": "tested", "asked": 10, "correct": 6, **extra}


def _day(n):
    return date(2027, 2, n)


def _letter_state(profile, letter="p"):
    return profile["skills"][LS]["items"][letter]


def _apply(profile, results, day):
    updated, changes = apply_lesson_evidence(profile, results, day, NOW)
    return updated, changes


# ── letters and words ───────────────────────────────────────────────────────


def test_likely_letter_becomes_known_after_two_days_correct():
    profile = _profile({LS: _entry(items=_letters(p="likely"))})

    profile, _ = _apply(profile, [(LS, "p", True)], _day(3))
    assert _letter_state(profile) == "likely"
    profile, changes = _apply(profile, [(LS, "p", True)], _day(4))

    assert _letter_state(profile) == "known"
    assert [(c["skill"], c["target"], c["from"], c["to"]) for c in changes] == [(LS, "p", "likely", "known")]


def test_two_correct_answers_on_the_same_day_are_one_day_of_evidence():
    profile = _profile({LS: _entry(items=_letters(p="likely"))})

    profile, _ = _apply(profile, [(LS, "p", True), (LS, "p", True)], _day(3))
    profile, _ = _apply(profile, [(LS, "p", True)], _day(3))

    assert _letter_state(profile) == "likely"


def test_a_letter_not_yet_known_first_becomes_likely_not_known():
    profile = _profile({LS: _entry(items=_letters(p="not_yet"))})

    profile, _ = _apply(profile, [(LS, "p", True)], _day(3))

    assert _letter_state(profile) == "likely"


def test_known_letter_drops_after_two_later_misses():
    profile = _profile({LS: _entry(items=_letters(p="known"))})

    profile, _ = _apply(profile, [(LS, "p", False)], _day(5))
    assert _letter_state(profile) == "known"
    profile, changes = _apply(profile, [(LS, "p", False)], _day(6))

    assert _letter_state(profile) == "not_yet"
    assert changes[0]["to"] == "not_yet"


def test_a_correct_answer_after_the_misses_keeps_the_letter():
    profile = _profile({LS: _entry(items=_letters(p="known"))})

    profile, _ = _apply(profile, [(LS, "p", False)], _day(5))
    profile, _ = _apply(profile, [(LS, "p", True)], _day(6))
    profile, _ = _apply(profile, [(LS, "p", False)], _day(7))

    assert _letter_state(profile) == "known"


def test_a_skill_with_letters_changed_is_rescored_from_its_known_count():
    items = _letters(**{letter: "known" for letter in LETTERS[:5]}, **{LETTERS[5]: "likely"})
    profile = _profile({LS: _entry("not_yet", items=items)})
    profile, _ = _apply(profile, [(LS, LETTERS[5], True)], _day(3))
    profile, _ = _apply(profile, [(LS, LETTERS[5], True)], _day(4))

    assert profile["skills"][LS]["status"] == "emerging"  # six known: the "emerging" threshold
    assert profile["skills"][LS]["basis"] == "lessons"


# ── whole skills ────────────────────────────────────────────────────────────


def test_skill_secure_from_lessons_needs_two_days_at_80_percent():
    profile = _profile({CVC: _entry("emerging")})

    profile, _ = _apply(profile, [(CVC, None, True)] * 5, _day(3))
    assert profile["skills"][CVC]["status"] == "emerging"  # one perfect day is not enough
    profile, changes = _apply(profile, [(CVC, None, True)] * 4 + [(CVC, None, False)], _day(4))

    assert profile["skills"][CVC]["status"] == "secure"
    assert profile["skills"][CVC]["basis"] == "lessons"
    assert changes[-1]["to"] == "secure" and changes[-1]["target"] is None


def test_two_days_below_80_percent_do_not_make_a_skill_secure():
    profile = _profile({CVC: _entry("emerging")})

    profile, _ = _apply(profile, [(CVC, None, True)] * 3 + [(CVC, None, False)] * 2, _day(3))
    profile, _ = _apply(profile, [(CVC, None, True)] * 3 + [(CVC, None, False)] * 2, _day(4))

    assert profile["skills"][CVC]["status"] == "emerging"


def test_a_secure_skill_drops_to_emerging_when_a_later_day_is_below_half():
    profile = _profile({CVC: _entry("secure")})

    profile, _ = _apply(profile, [(CVC, None, True)] + [(CVC, None, False)] * 3, _day(9))

    assert profile["skills"][CVC]["status"] == "emerging"


def test_a_secure_skill_survives_a_day_of_two_slips():
    profile = _profile({CVC: _entry("secure")})

    profile, _ = _apply(profile, [(CVC, None, True)] * 3 + [(CVC, None, False)], _day(9))

    assert profile["skills"][CVC]["status"] == "secure"


def test_a_skill_the_profile_never_assessed_can_be_made_secure_by_lessons():
    profile = _profile({})

    profile, _ = _apply(profile, [(CVC, None, True)] * 5, _day(3))
    profile, _ = _apply(profile, [(CVC, None, True)] * 5, _day(4))

    entry = profile["skills"][CVC]
    assert (entry["status"], entry["basis"], entry["confidence"]) == ("secure", "lessons", "medium")
    validate_profile(profile)


def test_evidence_for_an_unknown_skill_or_a_target_it_does_not_list_is_ignored():
    profile = _profile({LS: _entry(items=_letters(p="likely"))})

    updated, changes = _apply(profile, [("en.code.telepathy", None, True), (LS, "banana", True)], _day(3))

    assert changes == [] and updated["skills"] == profile["skills"]


def test_the_profile_is_stamped_and_stays_valid():
    profile = _profile({LS: _entry(items=_letters(p="likely"))})

    updated, _ = _apply(profile, [(LS, "p", True)], _day(3))

    assert updated["updated_at"] == NOW.isoformat(timespec="seconds")
    validate_profile(updated)
    assert profile["skills"][LS]["items"]["p"] == "likely"  # the input is not changed


# ── schema v2 ───────────────────────────────────────────────────────────────


def test_upgrade_v1_profile_to_v2():
    v1 = _profile({LS: _entry(items=_letters(p="likely")), CVC: _entry("secure")})
    v1["schema_version"] = 1

    upgraded = upgrade_profile(v1)

    assert upgraded["schema_version"] == 2 == SCHEMA_VERSION
    assert upgraded["skills"][LS]["items"]["p"] == "likely"
    assert upgraded["skills"][LS]["days"] == {}
    assert "days" not in upgraded["skills"][CVC]
    assert v1["schema_version"] == 1  # a copy, never written back
    validate_profile(upgraded)


def test_a_v2_profile_is_not_changed_by_upgrading():
    v2 = _profile({LS: _entry(items=_letters(p="likely"), days={"p": {"ok": ["2027-02-03"], "miss": []}})})

    assert upgrade_profile(v2)["skills"] == v2["skills"]
