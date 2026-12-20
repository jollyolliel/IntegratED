"""The skills check's pure routing: blocks, sets, skip logic, budgets, tutor items, determinism."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

import pytest

from helpers.learning._skill_profile import validate_profile
from helpers.learning._skills import LETTERS, SIGHT_WORDS, SKILLS
from helpers.learning._skills_check import (
    BUDGETS,
    IDLE_CAP_SECONDS,
    PART1_QUEUE,
    PART2_QUEUE,
    TIME_BUDGETS,
    apply_answer,
    begin_part,
    new_check_state,
    next_step,
    no_tutor,
    record_intake,
    refresh_if_stale,
)

pytestmark = pytest.mark.unit

NOW = datetime(2027, 2, 3, 10, 0, tzinfo=UTC)


def build_pool(per_skill: int = 12) -> dict[str, list[dict]]:
    """Every skill gets a practice item and enough scored items; sets get two items per target."""
    pool: dict[str, list[dict]] = {}
    ids = iter(range(1, 100_000))

    def item(skill, **fields) -> dict:
        return {"id": next(ids), "skill": skill.id, "practice": False, "difficulty": 1, "domain": None,
                "target": None, **fields}

    for skill in SKILLS.values():
        items = [item(skill, practice=True)]
        if skill.kind == "set":
            for target in skill.targets or ():
                items += [item(skill, target=target), item(skill, target=target, difficulty=2)]
        else:
            domain = "food_shopping" if skill.strand == "oral" else None
            items += [item(skill, difficulty=1 + number % 3, domain=domain) for number in range(per_skill)]
        pool[skill.id] = items
    return pool


def started(*, mode="tutor", scripts=(), writing="cannot", english="none", schooling="none") -> dict:
    state = new_check_state(NOW)
    record_intake(state, "helper_present", "yes" if mode == "tutor" else "no")
    record_intake(state, "scripts", list(scripts))
    if mode == "tutor":
        record_intake(state, "name_writing", writing)
        record_intake(state, "schooling", schooling)
        record_intake(state, "english", english)
        record_intake(state, "keyboard", "no")
    else:
        record_intake(state, "schooling", schooling)
    return state


def drive(state: dict, pool: dict, knows, *, until=None, rng=None, limit=400, rapid=False) -> list[dict]:
    """Answer every item with `knows(item) -> bool` until the check stops (or `until(state)` is true)."""
    rng = rng or random.Random(1)
    served: list[dict] = []
    for _ in range(limit):
        step = next_step(state, lambda skill_id: pool[skill_id], NOW, rng)
        if step["kind"] in ("part_done", "done", "intake"):
            return served
        item = step["item"]
        served.append(item)
        apply_answer(state, item, correct=bool(knows(item)), now=NOW, rapid=rapid)
        if until and until(state):
            return served
    raise AssertionError("the check never stopped")


def answers(correct_pattern: list[bool]):
    """A `knows` that answers one block's items in the given order, then wrongly."""
    queue = list(correct_pattern)
    return lambda item: item["practice"] or (queue.pop(0) if queue else False)


def only(skill_id: str, knows):
    """Answer `skill_id` with `knows`; every other skill correctly."""
    return lambda item: knows(item) if item["skill"] == skill_id else True


def result(state: dict, skill_id: str) -> dict:
    return state["results"][skill_id]


def run_skill(skill_id: str, pattern: list[bool], *, options=None) -> dict:
    """One skill driven alone: the state has only it in the queue."""
    state = started()
    state["queue"] = [skill_id]
    pool = build_pool()
    drive(state, pool, answers(pattern))
    return result(state, skill_id)


# --- blocks -------------------------------------------------------------------------------------


def test_four_option_block_secure_after_four_correct():
    entry = run_skill("en.oral.vocab_core", [True] * 5)

    assert (entry["status"], entry["asked"], entry["correct"], entry["reason"]) == ("secure", 4, 4, "pass")


def test_four_option_block_stops_after_three_misses_at_start():
    entry = run_skill("en.oral.vocab_core", [False] * 5)

    assert (entry["status"], entry["asked"], entry["reason"]) == ("not_yet", 3, "early_stop")


def test_four_option_block_three_of_five_is_emerging():
    entry = run_skill("en.oral.vocab_core", [True, False, True, False, True])

    assert (entry["status"], entry["asked"], entry["correct"]) == ("emerging", 5, 3)


def test_two_option_block_needs_seven_of_eight():
    seven = run_skill("print.concepts", [True] * 7 + [False])
    six = run_skill("print.concepts", [True, True, False, True, True, False, True, True])

    assert (seven["status"], seven["asked"]) == ("secure", 7)
    assert (six["status"], six["correct"], six["confidence"]) == ("emerging", 6, "low")


def test_two_option_block_stops_when_seven_unreachable():
    """Once even an emerging 6 can no longer be reached the block settles, without finishing its eight."""
    entry = run_skill("print.concepts", [False, False, True, False, True, True, True, True])

    assert entry["status"] == "not_yet"
    assert entry["reason"] == "early_stop"
    assert entry["asked"] < 8


def test_thin_pool_settles_by_proportion_with_low_confidence():
    state = started()
    state["queue"] = ["en.oral.vocab_core"]
    pool = build_pool()
    pool["en.oral.vocab_core"] = pool["en.oral.vocab_core"][:4]  # practice + 3 scored
    drive(state, pool, answers([True, False, False]))

    entry = result(state, "en.oral.vocab_core")
    assert (entry["status"], entry["reason"], entry["confidence"]) == ("not_yet", "pool_empty", "low")


def test_skill_with_no_scored_items_is_not_assessed():
    state = started()
    state["queue"] = ["en.oral.vocab_core"]
    pool = build_pool()
    pool["en.oral.vocab_core"] = []
    drive(state, pool, lambda item: True)

    assert result(state, "en.oral.vocab_core")["reason"] == "not_reached"


def test_dont_know_counts_as_wrong():
    state = started()
    state["queue"] = ["en.oral.vocab_core"]
    pool = build_pool()
    for _ in range(10):
        step = next_step(state, lambda s: pool[s], NOW, random.Random(2))
        if step["kind"] != "item":
            break
        apply_answer(state, step["item"], correct=True, now=NOW, dont_know=not step["practice"])

    entry = result(state, "en.oral.vocab_core")
    assert (entry["status"], entry["correct"], entry["dont_know"]) == ("not_yet", 0, 3)


def test_three_rapid_guesses_lower_confidence():
    base, hurried = started(), started()
    for state, rapid in ((base, False), (hurried, True)):
        state["queue"] = ["en.oral.vocab_core"]
        drive(state, build_pool(), answers([True, True, True, True]), rapid=rapid)

    assert result(base, "en.oral.vocab_core")["confidence"] == "high"
    assert result(hurried, "en.oral.vocab_core")["confidence"] == "low"
    assert result(hurried, "en.oral.vocab_core")["rapid_guesses"] == 4


def test_items_served_easy_first_and_never_repeat():
    state = started()
    state["queue"] = ["en.oral.vocab_core"]
    served = drive(state, build_pool(), answers([False, True, False, True, False]))
    scored = [item for item in served if not item["practice"]]

    assert [i["difficulty"] for i in scored] == sorted(i["difficulty"] for i in scored)
    assert len({i["id"] for i in served}) == len(served)


def test_practice_item_comes_first_and_is_not_scored():
    state = started()
    state["queue"] = ["en.oral.vocab_core"]
    served = drive(state, build_pool(), answers([True] * 5))

    assert served[0]["practice"] is True
    assert result(state, "en.oral.vocab_core")["asked"] == 4


# --- sets ---------------------------------------------------------------------------------------


def letters_known(known: set[str]):
    return lambda item: item["practice"] or item["target"] in known


def run_letters(state: dict, knows) -> dict:
    state["queue"] = ["en.code.letter_sounds"]
    drive(state, build_pool(), knows)
    return result(state, "en.code.letter_sounds")


def test_letter_sounds_stop_after_first_set_all_wrong():
    state = started()

    entry = run_letters(state, letters_known(set()))

    assert (entry["status"], entry["asked"]) == ("not_yet", 4)
    assert set(entry["items"]) == {"s", "a", "t", "p"}


def test_letter_sounds_continue_past_weak_set_when_cumulative_accuracy_high():
    # S1 all right, S2 one right (a weak set), S3 all right: the run goes on while accuracy stays >= 50%.
    known = {"s", "a", "t", "p", "i", "g", "o", "c", "k"}
    state = started()

    entry = run_letters(state, letters_known(known))

    assert entry["asked"] >= 12
    assert entry["items"]["k"] == "known"


def test_latin_literate_fast_path_secure_at_seven_of_eight():
    state = started(scripts=["Latn"])

    entry = run_letters(state, letters_known(set("mstbkgh")))

    assert (entry["status"], entry["asked"], entry["confidence"], entry["basis"]) == ("secure", 8, "medium", "tested")


def test_latin_literate_fast_path_falls_back_without_retesting_letters():
    state = started(scripts=["Latn"])
    pool = build_pool()
    state["queue"] = ["en.code.letter_sounds"]
    served = drive(state, pool, letters_known(set("mstb")))

    targets = [i["target"] for i in served if not i["practice"]]
    assert len(targets) == len(set(targets))
    assert targets[:8] == ["m", "s", "t", "b", "k", "g", "h", "j"]
    assert len(targets) > 8


def test_untested_letters_stay_untested():
    state = started()

    entry = run_letters(state, letters_known(set()))

    assert len(entry["items"]) < len(LETTERS)
    assert "z" not in entry["items"]


def test_sight_words_run_as_sets_of_five():
    state = started(scripts=["Latn"])
    state["queue"] = ["en.code.sight_words"]
    drive(state, build_pool(), lambda item: item["practice"] or item["target"] in SIGHT_WORDS[:5])

    entry = result(state, "en.code.sight_words")
    # W1 all right, W2 all wrong (50% overall: go on), W3 all wrong (under 50%: stop).
    assert entry["asked"] == 15 and entry["correct"] == 5


# --- skip logic ---------------------------------------------------------------------------------


def test_decoding_inferred_not_yet_below_ten_letters():
    state = started()

    drive(state, build_pool(), lambda item: item["practice"] or item["skill"] != "en.code.letter_sounds" or False)

    entry = result(state, "en.code.decoding_cvc")
    assert (entry["status"], entry["basis"], entry["confidence"], entry["reason"]) == (
        "not_yet", "inferred", "medium", "skipped_prerequisite")


def test_phonological_skills_not_assessed_without_oral_english():
    state = started()

    drive(state, build_pool(), lambda item: item["practice"] or item["skill"] not in ("en.oral.vocab_core", "en.code.letter_sounds"))

    for skill_id in ("en.phon.syllables", "en.phon.initial_sound"):
        assert (result(state, skill_id)["status"], result(state, skill_id)["reason"]) == (
            "not_assessed", "needs_oral_english")


def test_numbers_part_runs_even_when_all_code_skills_not_yet():
    state = started()
    drive(state, build_pool(), lambda item: item["practice"] or item["skill"].startswith("en.oral"))
    assert state["phase"] == "part1_done"

    begin_part(state, 2)
    served = drive(state, build_pool(), lambda item: True)

    assert {i["skill"] for i in served} >= {"num.quantity", "num.numerals_1digit"}
    assert state["phase"] == "done"


def test_number_words_run_when_oral_vocab_not_yet():
    state = started()
    begin_part(state, 2)
    state["queue"] = list(PART2_QUEUE)

    served = drive(state, build_pool(), lambda item: item["skill"] != "en.oral.vocab_core")

    assert "en.num.number_words" in {i["skill"] for i in served}


def test_conversation_prior_starts_at_extended_vocab_and_infers_core():
    state = started(english="conversation")

    served = drive(state, build_pool(), lambda item: True, until=lambda s: "en.oral.vocab_extended" in s["results"])

    assert served[0]["skill"] == "print.concepts"
    assert any(i["skill"] == "en.oral.vocab_extended" for i in served)
    next_step(state, lambda s: build_pool()[s], NOW, random.Random(3))
    core = result(state, "en.oral.vocab_core")
    assert (core["status"], core["basis"]) == ("secure", "inferred")


def test_failed_high_start_routes_down():
    state = started(english="conversation")

    served = drive(state, build_pool(), lambda item: item["practice"] or item["skill"] != "en.oral.vocab_extended")

    assert result(state, "en.oral.vocab_extended")["status"] == "not_yet"
    assert any(i["skill"] == "en.oral.vocab_core" and not i["practice"] for i in served)


def test_latin_script_infers_print_concepts_secure():
    state = started(scripts=["Latn"])

    next_step(state, lambda s: build_pool()[s], NOW, random.Random(4))

    for skill_id in ("print.concepts", "print.letter_shapes"):
        assert (result(state, skill_id)["status"], result(state, skill_id)["reason"], result(state, skill_id)["basis"]) == (
            "secure", "inferred_from_intake", "inferred")


def test_another_script_with_fluent_name_writing_stops_concepts_at_four_of_four():
    state = started(scripts=["Arab"], writing="fluent")
    state["queue"] = ["print.concepts"]

    drive(state, build_pool(), lambda item: True)

    assert result(state, "print.concepts")["asked"] == 4


# --- budget -------------------------------------------------------------------------------------


def test_part_one_budget_settles_remaining_as_not_reached():
    state = started(english="conversation", scripts=["Latn"])
    state["budget"]["part_items"] = BUDGETS[1] - 3

    drive(state, build_pool(), lambda item: True)

    assert state["phase"] == "part1_done"
    assert state["budget"]["part_items"] <= BUDGETS[1]
    assert any(e.get("reason") == "not_reached" for e in state["results"].values())
    assert set(state["results"]) >= set(PART1_QUEUE) - {"en.oral.speaking"}


def test_budget_cut_mid_skill_settles_on_evidence():
    state = started()
    state["queue"] = ["en.oral.vocab_core"]
    state["budget"]["part_items"] = BUDGETS[1] - 2

    drive(state, build_pool(), answers([True, False, True]))

    entry = result(state, "en.oral.vocab_core")
    assert entry["asked"] == 2
    assert entry["reason"] == "pool_empty"


def test_the_time_budgets_are_twelve_and_eight_minutes():
    assert TIME_BUDGETS == {1: 12 * 60, 2: 8 * 60}


def test_part_one_ends_when_its_time_is_spent_even_with_items_left():
    state = started(english="conversation", scripts=["Latn"])
    state["budget"]["part_seconds"] = TIME_BUDGETS[1]

    drive(state, build_pool(), lambda item: True)

    assert state["phase"] == "part1_done"
    assert state["budget"]["part_items"] < BUDGETS[1]
    assert any(e.get("reason") == "not_reached" for e in state["results"].values())


def test_time_is_counted_between_answers_and_a_long_gap_counts_only_the_idle_cap():
    state = started()
    state["queue"] = ["en.oral.vocab_core"]
    pool = build_pool()
    next_step(state, lambda skill_id: pool[skill_id], NOW)  # the practice item
    state["active_at"] = NOW.isoformat()
    item = pool["en.oral.vocab_core"][0]

    apply_answer(state, item, correct=True, now=NOW + timedelta(seconds=20))
    assert state["budget"]["part_seconds"] == 20

    apply_answer(state, pool["en.oral.vocab_core"][1], correct=True, now=NOW + timedelta(hours=3))
    assert state["budget"]["part_seconds"] == 20 + IDLE_CAP_SECONDS


def test_part_two_starts_its_clock_afresh():
    state = started()
    state["budget"]["part_seconds"] = 700
    state["phase"] = "part1_done"

    begin_part(state, 2)

    assert state["budget"]["part_seconds"] == 0


def test_a_check_saved_before_the_clock_existed_still_runs():
    state = started()
    del state["budget"]["part_seconds"]

    pool = build_pool()

    assert next_step(state, lambda skill_id: pool[skill_id], NOW)["kind"] == "item"


# --- tutor --------------------------------------------------------------------------------------


def test_tutor_skills_not_assessed_in_solo_mode():
    state = started(mode="solo")

    drive(state, build_pool(), lambda item: True)

    entry = result(state, "en.oral.speaking")
    assert (entry["status"], entry["reason"]) == ("not_assessed", "no_tutor")
    assert state["intake"]["reported_by"] == "learner"


def test_not_sure_counts_as_not_correct():
    state = started()
    state["queue"] = ["en.oral.speaking"]
    for _ in range(8):
        step = next_step(state, lambda s: build_pool()[s], NOW, random.Random(5))
        if step["kind"] != "item":
            break
        apply_answer(state, step["item"], correct=True, now=NOW, unsure=not step["practice"])

    entry = result(state, "en.oral.speaking")
    assert (entry["status"], entry["correct"]) == ("not_yet", 0)


def test_tutor_basis_cannot_raise_code_skill_above_emerging():
    state = started()
    state["queue"] = ["en.code.letter_sounds_spoken"]

    drive(state, build_pool(), lambda item: True)

    entry = result(state, "en.code.letter_sounds_spoken")
    assert (entry["status"], entry["basis"]) == ("emerging", "tutor")
    assert entry["confidence"] in ("low", "medium")


def test_no_helper_now_settles_the_current_tutor_skill():
    state = started()
    state["queue"] = ["en.oral.speaking"]
    next_step(state, lambda s: build_pool()[s], NOW, random.Random(6))

    assert no_tutor(state) == ["en.oral.speaking"]
    assert result(state, "en.oral.speaking")["reason"] == "no_tutor"


# --- resume, intake, profile validity -----------------------------------------------------------


def test_next_step_reserves_the_same_pending_item():
    state = started()
    pool = build_pool()

    first = next_step(state, lambda s: pool[s], NOW, random.Random(7))
    again = next_step(state, lambda s: pool[s], NOW, random.Random(8))

    assert first["item"]["id"] == again["item"]["id"]


def test_stale_check_restarts_current_skill_only():
    state = started()
    pool = build_pool()
    drive(state, pool, lambda item: True, until=lambda s: s["current"] and s["current"]["skill"] == "en.oral.vocab_core")
    done_before = set(state["results"])

    assert refresh_if_stale(state, NOW + timedelta(days=22)) is True

    assert state["current"] is None and state["queue"][0] == "en.oral.vocab_core"
    assert set(state["results"]) == done_before


def test_intake_refuses_a_step_out_of_order_and_bad_values():
    state = new_check_state(NOW)

    with pytest.raises(ValueError):
        record_intake(state, "schooling", "none")
    record_intake(state, "helper_present", "yes")
    with pytest.raises(ValueError):
        record_intake(state, "home_languages", ["ar"])  # the intake no longer asks: language is for matching only


def test_a_finished_part_one_is_a_valid_profile():
    from helpers.learning._skills_check_test import build_profile

    state = started(scripts=["Latn"], english="sentences")
    drive(state, build_pool(), lambda item: True)

    profile = build_profile(state, NOW, part=1)

    validate_profile(profile)
