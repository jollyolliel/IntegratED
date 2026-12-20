"""The skills profile (helpers/learning/_skill_profile.py): validation, projection to one level,
the coarse profile for learners placed by the old test, confidence, merging and strengths."""

import copy
import json
import logging
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from helpers.learning._skill_profile import (
    InvalidProfile,
    coarse_profile_from_level,
    confidence_for,
    displayed_confidence,
    effective_profile,
    merge_profiles,
    profile_strengths,
    project_level,
    set_status,
    upgrade_profile,
    validate_profile,
)
from helpers.learning._skill_sample import sample_profile
from helpers.learning._skills import SKILLS

pytestmark = pytest.mark.unit

NOW = datetime(2027, 2, 3, 10, 14)


def _skill(status, *, basis="tested", reason="pass", confidence="high", **extra):
    entry = {"status": status, "basis": basis, "reason": reason, "confidence": confidence}
    entry.update(extra)
    return entry


def _profile(skills, **overrides):
    profile = {
        "schema_version": 1,
        "taxonomy_version": "2027.1",
        "language": "en",
        "updated_at": "2027-02-03T10:14:00Z",
        "administration": {"mode": "tutor", "source": "skills_check"},
        "intake": {},
        "skills": skills,
    }
    profile.update(overrides)
    return profile


def _learner(*, profile=None, levels=None, completed=True, deferred=False):
    return SimpleNamespace(
        skill_profile=profile,
        subject_levels=levels if levels is not None else {},
        completed_map_test=completed,
        map_test_deferred=deferred,
    )


# --- projection to one legacy level ------------------------------------------------------------


def test_project_level_is_1_when_letter_sounds_not_emerging():
    profile = _profile({"en.code.letter_sounds": _skill("not_yet", reason="early_stop")})
    assert project_level(profile) == 1
    assert project_level(_profile({})) == 1


def test_project_level_requires_every_lower_condition():
    profile = _profile(
        {
            "en.code.letter_sounds": _skill("not_yet", reason="early_stop"),
            "en.grammar.basic": _skill("secure"),
            "en.grammar.present": _skill("secure"),
        }
    )
    assert project_level(profile) == 1


def test_project_level_stops_below_the_first_condition_that_fails():
    profile = _profile(
        {
            "en.code.letter_sounds": _skill("secure"),
            "en.code.decoding_cvc": _skill("secure"),
            "en.code.decoding_digraphs": _skill("secure"),
            "en.code.sight_words": _skill("not_yet", reason="fail"),
        }
    )
    assert project_level(profile) == 4


# --- the coarse profile for old placements -----------------------------------------------------


@pytest.mark.parametrize("level", range(1, 11))
def test_coarse_profile_round_trips_every_legacy_level(level):
    assert project_level(coarse_profile_from_level(level)) == level


@pytest.mark.parametrize("level", range(1, 11))
def test_coarse_profile_never_asserts_not_yet(level):
    skills = coarse_profile_from_level(level)["skills"]
    assert {entry["status"] for entry in skills.values()} <= {"secure", "emerging", "not_assessed"}


def test_coarse_profile_marks_legacy_basis_and_low_confidence():
    profile = coarse_profile_from_level(3)

    assert profile["administration"] == {"mode": "legacy", "source": "legacy_placement"}
    assert profile["legacy"] == {"subject_levels": {"English": 3}}
    letters = profile["skills"]["en.code.letter_sounds"]
    assert (letters["status"], letters["basis"], letters["confidence"]) == ("secure", "legacy", "low")
    cvc = profile["skills"]["en.code.decoding_cvc"]
    assert cvc["status"] == "emerging"
    assert profile["skills"]["num.money"]["status"] == "not_assessed"
    assert profile["skills"]["num.money"]["confidence"] is None
    validate_profile(profile)


def test_coarse_profile_lists_every_skill_of_the_registry():
    assert set(coarse_profile_from_level(5)["skills"]) == set(SKILLS)


# --- which profile a learner has ---------------------------------------------------------------


def test_effective_profile_prefers_stored_profile():
    stored = sample_profile(NOW)
    learner = _learner(profile=stored, levels={"English": 2})

    profile = effective_profile(learner)

    assert profile is not None
    assert profile["administration"]["source"] == "skills_check"


def test_effective_profile_is_coarse_for_an_old_placement():
    profile = effective_profile(_learner(levels={"English": 3}))

    assert profile is not None
    assert profile["administration"]["source"] == "legacy_placement"


def test_effective_profile_is_none_for_deferred_learner():
    assert effective_profile(_learner(levels={}, deferred=True)) is None
    assert effective_profile(_learner(levels={"English": 3}, deferred=True)) is None


def test_effective_profile_is_none_when_not_assessed():
    assert effective_profile(_learner(levels={"English": 3}, completed=False)) is None
    assert effective_profile(_learner(levels={})) is None


def test_effective_profile_ignores_scales_other_than_legacy_scale():
    assert effective_profile(_learner(levels={"English Grammar": 4})) is None


def test_effective_profile_does_not_write_back():
    learner = _learner(levels={"English": 3})
    effective_profile(learner)
    assert learner.skill_profile is None


# --- validation --------------------------------------------------------------------------------


def test_the_sample_profile_is_valid():
    validate_profile(sample_profile(NOW))


def test_validate_profile_rejects_unknown_status():
    profile = _profile({"en.oral.vocab_core": _skill("great")})
    with pytest.raises(InvalidProfile, match="status"):
        validate_profile(profile)


def test_validate_profile_rejects_correct_above_asked():
    profile = _profile({"en.oral.vocab_core": _skill("secure", asked=3, correct=4)})
    with pytest.raises(InvalidProfile, match="correct"):
        validate_profile(profile)


def test_validate_profile_rejects_letter_outside_alphabet():
    entry = _skill("emerging", reason="emerging_band", items={"é": "known"})
    with pytest.raises(InvalidProfile, match="items"):
        validate_profile(_profile({"en.code.letter_sounds": entry}))


def test_validate_profile_rejects_unknown_skill_id():
    with pytest.raises(InvalidProfile, match="skill"):
        validate_profile(_profile({"en.oral.telepathy": _skill("secure")}))


def test_validate_profile_requires_a_reason_and_no_confidence_when_not_assessed():
    bad = _skill("not_assessed", basis="none", reason=None, confidence=None)
    with pytest.raises(InvalidProfile, match="reason"):
        validate_profile(_profile({"num.money": bad}))
    bad = _skill("not_assessed", basis="none", reason="not_reached", confidence="low")
    with pytest.raises(InvalidProfile, match="confidence"):
        validate_profile(_profile({"num.money": bad}))


def test_validate_profile_allows_attempts_only_on_spelling():
    attempts = [{"target": "sat", "given": "sta"}]
    validate_profile(_profile({"en.spelling.cvc": _skill("emerging", reason="emerging_band", attempts=attempts)}))
    with pytest.raises(InvalidProfile, match="attempts"):
        validate_profile(_profile({"num.money": _skill("emerging", reason="emerging_band", attempts=attempts)}))


def test_validate_profile_reports_every_problem_at_once():
    profile = _profile({"en.oral.vocab_core": _skill("great"), "num.money": _skill("secure", asked=1, correct=2)})
    with pytest.raises(InvalidProfile) as caught:
        validate_profile(profile)
    assert len(caught.value.problems) == 2


def test_validate_profile_rejects_wrong_schema_version_and_domain():
    with pytest.raises(InvalidProfile, match="schema_version"):
        validate_profile(_profile({}, schema_version=2))
    with pytest.raises(InvalidProfile, match="domain"):
        validate_profile(_profile({}, domains={"weather": {"asked": 1, "correct": 1}}))


# --- upgrading on read -------------------------------------------------------------------------


def test_upgrade_profile_drops_unknown_skill_with_warning(caplog):
    profile = _profile({"num.money": _skill("secure"), "en.oral.telepathy": _skill("secure")})

    with caplog.at_level(logging.WARNING):
        upgraded = upgrade_profile(profile)

    assert set(upgraded["skills"]) == {"num.money"}
    assert "en.oral.telepathy" in caplog.text
    assert "en.oral.telepathy" in profile["skills"]


def test_upgrade_profile_applies_taxonomy_rename(monkeypatch):
    monkeypatch.setattr("helpers.learning._skill_profile.TAXONOMY_RENAMES", {"en.oral.old_name": "num.money"})
    profile = _profile({"en.oral.old_name": _skill("secure")})

    upgraded = upgrade_profile(profile)

    assert set(upgraded["skills"]) == {"num.money"}


def test_upgrade_profile_returns_a_copy():
    profile = sample_profile(NOW)
    before = copy.deepcopy(profile)
    upgraded = upgrade_profile(profile)
    upgraded["skills"].clear()
    assert profile == before


# --- confidence --------------------------------------------------------------------------------


def test_confidence_high_for_clear_pass_of_five():
    assert confidence_for("en.phon.syllables", "secure", asked=5, correct=5, basis="tested") == "high"
    assert confidence_for("num.numerals_1digit", "secure", asked=4, correct=4, basis="tested") == "high"


def test_confidence_high_for_clear_fail():
    assert confidence_for("en.oral.listening_instructions", "not_yet", asked=3, correct=0, basis="tested") == "high"


def test_confidence_medium_on_threshold_pass():
    assert confidence_for("en.phon.syllables", "secure", asked=5, correct=4, basis="tested") == "medium"
    assert confidence_for("num.quantity", "secure", asked=8, correct=7, basis="tested") == "medium"


def test_confidence_medium_for_a_fail_on_the_threshold():
    assert confidence_for("en.phon.syllables", "not_yet", asked=5, correct=2, basis="tested") == "medium"


def test_confidence_capped_at_medium_for_tutor_basis():
    assert confidence_for("en.oral.speaking", "secure", asked=4, correct=4, basis="tutor") == "medium"


def test_confidence_medium_for_inferred_basis():
    assert confidence_for("print.concepts", "secure", asked=0, correct=0, basis="inferred") == "medium"


def test_confidence_low_for_two_option_emerging():
    assert confidence_for("num.quantity", "emerging", asked=8, correct=6, basis="tested") == "low"


def test_confidence_medium_for_four_option_emerging():
    assert confidence_for("en.oral.vocab_core", "emerging", asked=5, correct=3, basis="tested") == "medium"


def test_confidence_low_when_the_pool_ran_out():
    confidence = confidence_for("en.phon.rhyme", "secure", asked=3, correct=3, basis="tested", reason="pool_empty")
    assert confidence == "low"


def test_confidence_low_for_legacy_basis():
    assert confidence_for("en.code.letter_sounds", "secure", asked=0, correct=0, basis="legacy") == "low"


def test_confidence_falls_with_rapid_guesses():
    def level(rapid):
        return confidence_for("en.phon.syllables", "secure", asked=5, correct=5, basis="tested", rapid_guesses=rapid)

    assert level(1) == "high"
    assert level(2) == "medium"
    assert level(3) == "medium"
    assert level(4) == "low"


def test_confidence_is_none_when_not_assessed():
    assert confidence_for("num.money", "not_assessed", asked=0, correct=0, basis="none") is None


def test_displayed_confidence_drops_one_step_after_56_days():
    entry = _skill("secure", confidence="high", assessed_at=(NOW - timedelta(days=57)).isoformat())
    assert displayed_confidence(entry, NOW) == "medium"
    entry["confidence"] = "medium"
    assert displayed_confidence(entry, NOW) == "low"
    entry["confidence"] = "low"
    assert displayed_confidence(entry, NOW) == "low"


def test_displayed_confidence_is_kept_inside_56_days_and_without_a_date():
    fresh = _skill("secure", confidence="high", assessed_at=(NOW - timedelta(days=56)).isoformat())
    assert displayed_confidence(fresh, NOW) == "high"
    undated = _skill("secure", confidence="high")
    assert displayed_confidence(undated, NOW) == "high"
    assert displayed_confidence(_skill("not_assessed", basis="none", reason="not_reached", confidence=None), NOW) is None


def test_displayed_confidence_reads_a_trailing_z():
    entry = _skill("secure", confidence="high", assessed_at="2026-12-01T10:00:00Z")
    assert displayed_confidence(entry, NOW) == "medium"


# --- statuses of set skills --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("skill_id", "known", "expected"),
    [
        ("en.code.letter_sounds", 26, "secure"),
        ("en.code.letter_sounds", 22, "secure"),
        ("en.code.letter_sounds", 21, "emerging"),
        ("en.code.letter_sounds", 6, "emerging"),
        ("en.code.letter_sounds", 5, "not_yet"),
        ("en.code.sight_words", 16, "secure"),
        ("en.code.sight_words", 15, "emerging"),
        ("en.code.sight_words", 5, "emerging"),
        ("en.code.sight_words", 4, "not_yet"),
    ],
)
def test_set_status_uses_the_count_of_known_pieces(skill_id, known, expected):
    assert set_status(skill_id, known) == expected


# --- merging two administrations ---------------------------------------------------------------


def test_merge_profiles_newer_skill_replaces_older():
    old = _profile({"num.money": _skill("emerging", reason="emerging_band", confidence="medium")})
    new = _profile({"num.money": _skill("secure")})

    assert merge_profiles(old, new)["skills"]["num.money"]["status"] == "secure"


def test_merge_profiles_keeps_skills_not_in_new_profile():
    old = _profile({"en.oral.vocab_core": _skill("secure")})
    new = _profile({"num.money": _skill("secure")})

    merged = merge_profiles(old, new)

    assert set(merged["skills"]) == {"en.oral.vocab_core", "num.money"}


def test_merge_profiles_intake_replaces_only_when_non_null():
    old = _profile({}, intake={"schooling": "3-5", "keyboard": "yes", "age": 15})
    new = _profile({}, intake={"schooling": "6+", "keyboard": None})

    merged = merge_profiles(old, new)

    assert merged["intake"] == {"schooling": "6+", "keyboard": "yes", "age": 15}


def test_merge_profiles_joins_the_two_parts_of_one_administration():
    old = _profile({"en.oral.vocab_core": _skill("secure")})
    old["administration"].update(parts_done=["words_letters"], item_count=40, started_at="2027-02-03T09:58:10Z")
    new = _profile({"num.money": _skill("secure")})
    new["administration"].update(parts_done=["numbers"], item_count=18, completed_at="2027-02-03T10:14:00Z")

    admin = merge_profiles(old, new)["administration"]

    assert admin["parts_done"] == ["words_letters", "numbers"]
    assert admin["item_count"] == 58
    assert admin["started_at"] == "2027-02-03T09:58:10Z"
    assert admin["completed_at"] == "2027-02-03T10:14:00Z"


def test_merge_profiles_with_nothing_before_returns_the_new_profile():
    new = sample_profile(NOW)
    merged = merge_profiles(None, new)
    assert merged == new
    assert merged is not new


def test_merge_profiles_domains_are_replaced_per_domain():
    old = _profile({}, domains={"food_shopping": {"asked": 2, "correct": 1}, "body_health": {"asked": 1, "correct": 1}})
    new = _profile({}, domains={"food_shopping": {"asked": 4, "correct": 4}})

    domains = merge_profiles(old, new)["domains"]

    assert domains["food_shopping"] == {"asked": 4, "correct": 4}
    assert domains["body_health"] == {"asked": 1, "correct": 1}


def test_merged_profile_stays_valid():
    old = sample_profile(NOW)
    new = _profile({"num.money": _skill("emerging", reason="emerging_band", confidence="medium")})
    validate_profile(merge_profiles(old, new))


# --- strengths ---------------------------------------------------------------------------------


def test_profile_strengths_lists_secure_numbers_when_code_not_yet():
    profile = _profile(
        {
            "en.code.letter_sounds": _skill("not_yet", reason="early_stop"),
            "num.money": _skill("secure"),
            "num.numerals_multidigit": _skill("secure"),
            "num.quantity": _skill("emerging", reason="emerging_band", confidence="low"),
        }
    )

    strengths = profile_strengths(profile)

    assert {"kind": "skills", "strand": "num", "skills": ["num.numerals_multidigit", "num.money"]} in strengths


def test_profile_strengths_is_empty_for_a_learner_with_nothing_secure():
    assert profile_strengths(_profile({"num.money": _skill("emerging", reason="emerging_band")})) == []


def test_profile_strengths_names_a_script_other_than_latin():
    profile = _profile({}, intake={"scripts_read": ["Arab"]})
    assert {"kind": "script", "script": "Arab"} in profile_strengths(profile)
    assert profile_strengths(_profile({}, intake={"scripts_read": ["Latn"]})) == []


def test_profile_strengths_names_spoken_english_when_reading_is_not_secure():
    spoken = _profile({}, intake={"english_speaking": "sentences"})
    assert {"kind": "english", "level": "sentences"} in profile_strengths(spoken)
    words = _profile({}, intake={"english_speaking": "words"})
    assert profile_strengths(words) == []


def test_the_sample_profile_shows_numbers_and_script_as_strengths():
    kinds = {(s["kind"], s.get("strand") or s.get("script")) for s in profile_strengths(sample_profile(NOW))}
    assert ("skills", "num") in kinds
    assert ("script", "Arab") in kinds


def test_an_old_profile_that_recorded_home_languages_still_validates():
    from datetime import UTC, datetime

    from helpers.learning._skill_profile import validate_profile
    from helpers.learning._skill_sample import sample_profile

    profile = json.loads(json.dumps(sample_profile(datetime.now(UTC))))  # as stored: plain JSON
    profile["intake"]["home_languages"] = ["prs", "other"]

    validate_profile(profile)  # raises on a problem
