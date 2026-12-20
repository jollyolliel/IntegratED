"""From a skills profile to where each strand starts, which letters and words to teach next, and what
to tell the helper (`helpers/learning/_skill_path.py`).

The topics are plain objects in path order, so the rules are checked without a database; the last tests
read real rows. The expected starts and gap queues are written out by hand for three learners.
"""

from types import SimpleNamespace

import pytest

from helpers.learning._skill_path import gap_queue, next_steps, strand_starts

pytestmark = pytest.mark.unit

COURSE = SimpleNamespace(name="English: First Steps")
LETTER_SOUNDS = "en.code.letter_sounds"


def _topic(topic_id, title, skills, targets=None, strand=None):
    return SimpleNamespace(
        id=topic_id, title=title, skills=skills, targets=targets, strand=strand, subject=COURSE, subject_id=1, level=topic_id
    )


#: The shape of the production path: ids are in path order.
TOPICS = [
    _topic(1, "Look and listen", ["en.oral.vocab_core"], strand="oral"),
    _topic(2, "Letter shapes", ["print.letter_shapes"], strand="print"),
    _topic(3, "Sounds s,a,t,p,i,n", [LETTER_SOUNDS], list("satpin"), "code"),
    _topic(4, "Sounds m,d,g,o,c,k", [LETTER_SOUNDS], list("mdgock"), "code"),
    _topic(5, "Sounds e,u,r,h,b,f,l", [LETTER_SOUNDS], list("eurhbfl"), "code"),
    _topic(6, "First words", ["en.code.decoding_cvc"], strand="code"),
    _topic(7, "Numbers 1 to 10", ["num.numerals_1digit", "en.num.number_words"], strand="num"),
    _topic(8, "Numbers and time", ["en.num.number_words", "num.time_dates"], strand="num"),
    _topic(9, "Untagged story time", None),
]


def _skill(status, **extra):
    return {"status": status, "confidence": "high", "basis": "tested", **extra}


def _letters(known="", likely="", not_yet=""):
    from helpers.learning._skills import LETTERS

    return {
        letter: "known" if letter in known else "likely" if letter in likely
        else "not_yet" if letter in not_yet else "untested"
        for letter in LETTERS
    }


def _profile(skills=None, **intake):
    return {"schema_version": 1, "skills": skills or {}, "intake": intake}


def _by_strand(starts):
    return {start["strand"]: start for start in starts}


# ── three learners, with the expected table written out ─────────────────────


#: Fifteen letters known, p, d and b not yet, the last seven never tested.
NON_READER_WITH_GAPS = _profile(
    {
        LETTER_SOUNDS: _skill("emerging", items=_letters(known="satinmgockeurhfl", not_yet="pdb")),
        "en.oral.vocab_core": _skill("emerging"),
        "print.letter_shapes": _skill("secure"),
        "en.num.number_words": _skill("not_yet"),
        "num.numerals_1digit": _skill("secure"),
    }
)
#: Reads, and counts and uses numbers; only the spoken English is thin.
STRONG_READER = _profile(
    {
        LETTER_SOUNDS: _skill("secure", items=_letters(known="".join(_letters()))),
        "en.code.decoding_cvc": _skill("secure"),
        "en.oral.vocab_core": _skill("not_yet"),
        "print.letter_shapes": _skill("secure"),
        "en.num.number_words": _skill("not_yet"),
        "num.numerals_1digit": _skill("secure"),
    },
    scripts_read=["Latn"],
)
#: A solo check that could not assess anything.
NOTHING_ASSESSED = _profile({LETTER_SOUNDS: _skill("not_assessed"), "en.oral.vocab_core": _skill("not_assessed")})


def test_the_expected_starts_for_the_learner_with_letter_gaps():
    starts = _by_strand(strand_starts(NON_READER_WITH_GAPS, TOPICS))

    assert {s: (v["topic_id"], v["skip_topic_ids"]) for s, v in starts.items()} == {
        "code": (3, []),  # p is not yet known, and it is the first topic's
        "oral": (1, []),
        "num": (7, []),  # number words are not yet, though numerals are secure
    }
    assert "print" not in starts  # letter shapes are secure


def test_code_start_is_first_topic_with_unknown_target_letters():
    items = _letters(known="satpin", likely="mdgock", not_yet="e")
    profile = _profile({LETTER_SOUNDS: _skill("emerging", items=items)})

    code = _by_strand(strand_starts(profile, TOPICS))["code"]

    assert code["topic_id"] == 5
    assert code["skip_topic_ids"] == [3, 4]
    assert code["reason"] == "targets_to_learn"
    assert (code["topic_title"], code["course"], code["subject_id"]) == ("Sounds e,u,r,h,b,f,l", "English: First Steps", 1)


def test_secure_strand_falls_through_to_next_strand():
    starts = strand_starts(STRONG_READER, TOPICS)

    assert [s["strand"] for s in starts] == ["oral", "num"]
    assert _by_strand(starts)["oral"]["topic_id"] == 1
    # the code strand is all secure: its topics are the skips of nobody, there is no code start
    assert "code" not in _by_strand(starts)


def test_not_assessed_skills_count_as_not_secure():
    starts = _by_strand(strand_starts(NOTHING_ASSESSED, TOPICS))

    assert starts["code"]["topic_id"] == 3
    assert starts["oral"]["topic_id"] == 1


def test_a_topic_without_tags_is_never_a_start_or_a_skip():
    covered_everything = _profile({s: _skill("secure") for s in ("en.oral.vocab_core", "print.letter_shapes",
                                                                 "en.code.decoding_cvc", "en.num.number_words",
                                                                 "num.numerals_1digit", "num.time_dates")}
                                  | {LETTER_SOUNDS: _skill("secure", items=_letters(known="".join(_letters())))})

    assert strand_starts(covered_everything, TOPICS) == []


def test_the_expected_gap_queue_for_the_learner_with_letter_gaps():
    queue = gap_queue(NON_READER_WITH_GAPS, TOPICS)

    assert [(g["target"], g["state"], g["topic_id"]) for g in queue] == [
        # not yet, in set order: p (set 1), d (set 2), b (set 5)
        ("p", "not_yet", 3), ("d", "not_yet", 4), ("b", "not_yet", 5),
        # never tested, in set order: nothing in the path teaches them as sounds
        ("j", "untested", None), ("v", "untested", None), ("w", "untested", None), ("x", "untested", None),
        ("y", "untested", None), ("z", "untested", None), ("q", "untested", None),
    ]


def test_gap_queue_orders_not_yet_then_untested_then_likely():
    items = _letters(known="saimgockeurhfl", likely="t", not_yet="pdb")
    items["n"] = "untested"
    queue = gap_queue(_profile({LETTER_SOUNDS: _skill("emerging", items=items)}), TOPICS)

    states = [g["state"] for g in queue]
    rank = {"not_yet": 0, "untested": 1, "likely": 2}
    assert states == sorted(states, key=lambda state: rank[state])
    assert [g["target"] for g in queue if g["state"] == "likely"] == ["t"]
    assert [g["target"] for g in queue][:4] == ["p", "d", "b", "n"]


def test_gap_queue_maps_letters_to_topics_by_targets():
    queue = {g["target"]: g for g in gap_queue(NON_READER_WITH_GAPS, TOPICS)}

    assert queue["p"]["topic_id"] == 3 and queue["p"]["topic_title"] == "Sounds s,a,t,p,i,n"
    assert queue["b"]["topic_id"] == 5


def test_letters_without_topic_reported_as_no_lesson_yet():
    queue = gap_queue(NON_READER_WITH_GAPS, TOPICS)

    no_lesson = [g["target"] for g in queue if g["topic_id"] is None]
    assert no_lesson == list("jvwxyzq")
    assert all(g["topic_title"] is None for g in queue if g["topic_id"] is None)


def test_the_gap_queue_skips_a_skill_that_was_not_assessed_and_other_strands():
    assert gap_queue(NOTHING_ASSESSED, TOPICS) == []
    assert gap_queue(NON_READER_WITH_GAPS, TOPICS, strand="num") == []


def test_sight_word_gaps_follow_the_same_order():
    skills = {"en.code.sight_words": _skill("not_yet", items={"the": "known", "and": "not_yet", "see": "untested"})}
    topics = [_topic(10, "Sight words 1", ["en.code.sight_words"], ["the", "and", "can", "see", "not"], "code")]

    queue = gap_queue(_profile(skills), topics)

    assert [(g["target"], g["state"], g["topic_id"]) for g in queue[:2]] == [("and", "not_yet", 10), ("can", "untested", 10)]


# ── what the helper is told ─────────────────────────────────────────────────


def _steps(profile, topics=TOPICS):
    return next_steps(profile, strand_starts(profile, topics), gap_queue(profile, topics))


def test_next_steps_name_the_set_to_start_and_the_letters_to_review():
    skills = {
        LETTER_SOUNDS: _skill("emerging", items=_letters(known="sap", likely="t", not_yet="")),
        "en.oral.speaking": _skill("secure", basis="tutor"),
    }
    skills[LETTER_SOUNDS]["items"]["i"] = "not_yet"
    steps = _steps(_profile(skills))
    by_key = {step["key"]: step for step in steps}

    assert by_key["skills.next.letters_start_set"]["params"] == {"set": "2", "letters": "i, n, m, d"}
    assert by_key["skills.next.letters_start_set"]["topic_id"] == 3 or by_key["skills.next.letters_start_set"]["topic_id"] == 4
    assert by_key["skills.next.review_letters"]["params"] == {"letters": "t"}


def test_next_steps_say_to_teach_number_words_when_counting_is_secure():
    profile = _profile({"num.counting": _skill("secure", basis="tutor"), "en.num.number_words": _skill("not_yet"),
                        LETTER_SOUNDS: _skill("secure", items=_letters(known="".join(_letters())))})

    keys = [step["key"] for step in _steps(profile)]

    assert "skills.next.number_words" in keys
    assert _by_key(_steps(profile))["skills.next.number_words"]["topic_id"] == 7


def _by_key(steps):
    return {step["key"]: step for step in steps}


def test_next_steps_say_to_recheck_speaking_when_it_was_not_checked():
    profile = _profile({LETTER_SOUNDS: _skill("secure", items=_letters(known="".join(_letters()))),
                        "en.oral.speaking": _skill("not_assessed", basis="none")})

    assert "skills.next.recheck_speaking" in [step["key"] for step in _steps(profile)]


def test_next_steps_mention_a_script_the_learner_already_reads():
    profile = _profile({LETTER_SOUNDS: _skill("emerging", items=_letters(known="sat"))}, scripts_read=["Arab"])

    step = _by_key(_steps(profile))["skills.next.script_transfer"]

    assert step["params"] == {"script": "Arab"}


def test_next_steps_send_a_learner_with_no_letters_to_listening_and_speaking_first():
    profile = _profile({LETTER_SOUNDS: _skill("not_yet", items=_letters(not_yet="s")),
                        "en.oral.vocab_core": _skill("not_yet")})

    steps = _steps(profile)

    assert steps[0]["key"] == "skills.next.oral_first"
    assert steps[0]["topic_id"] == 1


def test_there_are_never_more_than_three_next_steps():
    profile = _profile(
        {LETTER_SOUNDS: _skill("emerging", items=_letters(known="sat", likely="p", not_yet="i")),
         "num.counting": _skill("secure"), "en.num.number_words": _skill("not_yet"),
         "en.oral.speaking": _skill("not_assessed")},
        scripts_read=["Arab"],
    )

    assert len(_steps(profile)) == 3


# ── real rows ───────────────────────────────────────────────────────────────


@pytest.fixture
def path(db_session):
    from tests.support.factories import make_lesson, make_subject, make_topic

    course = make_subject(db_session, name="English: First Steps")
    rows = []
    for spec in TOPICS[:6]:
        topic = make_topic(db_session, course, title=spec.title, level=spec.level, skills=spec.skills,
                           targets=spec.targets, strand=spec.strand)
        make_lesson(db_session, topic, title=f"{spec.title} lesson")
        rows.append(topic)
    db_session.commit()
    return rows


def test_get_recommended_starts_reads_the_stored_profile(db_session, path):
    from helpers.learning import get_gap_queue, get_recommended_starts
    from tests.support.factories import make_learner

    learner = make_learner(db_session, skill_profile=NON_READER_WITH_GAPS)

    starts = _by_strand(get_recommended_starts(learner))
    assert starts["code"]["topic_id"] == path[2].id
    assert get_gap_queue(learner)[0]["topic_id"] == path[2].id


def test_a_learner_with_no_stored_profile_has_no_starts(db_session, path):
    from helpers.learning import get_gap_queue, get_recommended_starts
    from tests.support.factories import make_learner

    learner = make_learner(db_session, skill_profile=None)

    assert get_recommended_starts(learner) == []
    assert get_gap_queue(learner) == []
