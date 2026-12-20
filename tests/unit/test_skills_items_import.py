"""The "Skills Check" entry of `questions.json`: validation, upsert by `item_key`, pool warnings, prune."""

import copy
import json

import pytest
from sqlalchemy import select

from extensions import db
from helpers.content import (
    ContentError,
    import_questions,
    load_content,
    plan_prune,
    read_content,
    validate_content,
)

pytestmark = pytest.mark.unit


def _photo(value, **extra):
    return {"value": value, "image": f"skills/photos/{value}.webp", "alt": f"a {value}", **extra}


def _item(key, skill="en.oral.vocab_core", **extra):
    item = {
        "item_key": key,
        "skill": skill,
        "difficulty": 1,
        "content_type": "multiple_choice",
        "prompt": "Bus. Tap the bus.",
        "tutor_text": "Learner hears 'Bus. Tap the bus.' Answer: the bus.",
        "options": [_photo("bus"), _photo("car"), _photo("bread"), _photo("phone")],
        "answer": "bus",
        "target": None,
        "domain": "transport_places",
        "practice": False,
    }
    item.update(extra)
    if item["target"] is None:
        del item["target"]
    return item


def _entry(*items):
    return {"name": "Skills Check", "items": list(items)}


def _valid_entry():
    return _entry(_item("oral.core.bus.practice", practice=True), _item("oral.core.bus.1"))


def _problems(*items):
    return validate_content([_entry(*items)])


def _mentions(problems, text):
    return any(text in problem for problem in problems)


# --- validation --------------------------------------------------------------------------------


def test_a_valid_skills_entry_alone_validates():
    assert validate_content([_valid_entry()]) == []


def test_skills_item_with_three_options_is_refused():
    item = _item("oral.core.bus.1", options=[_photo("bus"), _photo("car"), _photo("bread")])
    assert _mentions(_problems(_item("p", practice=True), item), "exactly 4 options")


def test_skills_item_two_option_skill_needs_two_options():
    two = _item("quantity.1", skill="num.quantity", domain=None, options=[_photo("a"), _photo("b")], answer="a")
    four = _item("quantity.2", skill="num.quantity", domain=None, answer="bus")
    practice = _item("quantity.p", skill="num.quantity", domain=None, practice=True,
                     options=[_photo("a"), _photo("b")], answer="a")
    assert _problems(two, practice) == []
    assert _mentions(_problems(four, practice), "exactly 2 options")


def test_skills_item_unknown_skill_is_refused():
    assert _mentions(_problems(_item("x.1", skill="en.oral.telepathy")), "unknown skill")


def test_skills_item_unknown_domain_is_refused():
    assert _mentions(_problems(_item("p", practice=True), _item("x.1", domain="weather")), "unknown domain")


def test_oral_skill_item_needs_a_domain():
    assert _mentions(_problems(_item("p", practice=True), _item("x.1", domain=None)), "needs a domain")


def test_skills_item_duplicate_key_is_refused():
    problems = _problems(_item("p", practice=True), _item("x.1"), _item("x.1"))
    assert _mentions(problems, "appears twice")


def test_skills_item_key_must_be_well_formed():
    assert _mentions(_problems(_item("p", practice=True), _item("Bad Key")), "item_key")


def test_skills_item_image_needs_alt():
    option = {"value": "bus", "image": "skills/photos/bus.webp"}
    item = _item("x.1", options=[option, _photo("car"), _photo("bread"), _photo("phone")])
    assert _mentions(_problems(_item("p", practice=True), item), "alt")


def test_skills_item_option_needs_exactly_one_of_image_or_glyph():
    both = {"value": "bus", "image": "skills/photos/bus.webp", "alt": "a bus", "glyph": "B"}
    neither = {"value": "bus"}
    rest = [_photo("car"), _photo("bread"), _photo("phone")]
    practice = _item("p", practice=True)
    assert _mentions(_problems(practice, _item("x.1", options=[both, *rest])), "exactly one of image or glyph")
    assert _mentions(_problems(practice, _item("x.2", options=[neither, *rest])), "exactly one of image or glyph")


def test_skills_item_option_values_must_be_unique_and_include_the_answer():
    practice = _item("p", practice=True)
    dup = _item("x.1", options=[_photo("bus"), _photo("bus"), _photo("bread"), _photo("phone")])
    assert _mentions(_problems(practice, dup), "unique")
    missing = _item("x.2", answer="train")
    assert _mentions(_problems(practice, missing), "answer")


def test_skills_item_target_outside_skill_targets_is_refused():
    letter = _glyph_item("sound.s.1", target="é")
    assert _mentions(_problems(_letter_practice(), letter), "target")


def _glyph_item(key, *, target="s", audio="phonemes/s.mp3", practice=False):
    options = [{"value": v, "glyph": v} for v in ("s", "m", "t", "n")]
    return _item(
        key, skill="en.code.letter_sounds", domain=None, target=target, options=options, answer="s",
        prompt=None, prompt_audio=audio, practice=practice,
    )


def _letter_practice():
    return _glyph_item("sound.practice", practice=True)


def test_set_skill_item_needs_a_target():
    item = _glyph_item("sound.s.1")
    del item["target"]
    assert _mentions(_problems(_letter_practice(), item), "needs a target")


def test_letter_sound_item_needs_recorded_audio():
    item = _glyph_item("sound.s.1", audio=None)
    item["prompt"] = "sss"
    assert _mentions(_problems(_letter_practice(), item), "recorded")


def test_a_valid_letter_sound_item_validates():
    assert _problems(_letter_practice(), _glyph_item("sound.s.1")) == []


def test_word_build_tiles_must_spell_answer():
    base = {
        "skill": "en.spelling.cvc", "content_type": "word_build", "domain": None, "options": None,
        "answer": "sat", "target": "sat", "tiles": ["s", "a", "m", "p"], "slots": 3,
    }
    bad = _item("spell.1", **base)
    del bad["options"]
    good = _item("spell.2", **{**base, "tiles": ["s", "a", "t", "p"]})
    del good["options"]
    practice = copy.deepcopy(good)
    practice.update(item_key="spell.p", practice=True)
    assert _mentions(_problems(practice, bad), "tiles")
    assert _problems(practice, good) == []


def test_tutor_check_item_needs_a_criterion():
    base = {"skill": "en.oral.speaking", "content_type": "tutor_check", "answer": None, "domain": "self_greetings"}
    plain = _item("speak.1", **base)
    del plain["options"], plain["answer"]
    with_criterion = copy.deepcopy(plain)
    with_criterion.update(criterion="Says a name. Mark Not yet for silence.")
    practice = copy.deepcopy(with_criterion)
    practice.update(item_key="speak.p", practice=True)
    assert _mentions(_problems(practice, plain), "criterion")
    assert _problems(practice, with_criterion) == []


def test_open_answer_is_only_for_grammar_skills():
    base = {"content_type": "open_answer", "options": None, "answer": "is", "domain": None}
    grammar = _item("g.1", skill="en.grammar.basic", **base)
    practice = _item("g.p", skill="en.grammar.basic", practice=True, **base)
    oral = _item("o.1", **base)
    del grammar["options"], practice["options"], oral["options"]
    assert _problems(practice, grammar) == []
    assert _mentions(_problems(_item("p", practice=True), oral), "open_answer")


def test_skill_without_practice_item_is_refused():
    assert _mentions(_problems(_item("oral.core.bus.1")), "practice")


def test_skills_item_needs_a_prompt_or_recorded_audio_and_tutor_text():
    no_voice = _item("x.1", prompt=None)
    no_tutor = _item("x.2")
    del no_tutor["tutor_text"]
    problems = _problems(_item("p", practice=True), no_voice, no_tutor)
    assert _mentions(problems, "prompt")
    assert _mentions(problems, "tutor_text")


def test_a_second_skills_entry_is_refused():
    assert _mentions(validate_content([_valid_entry(), _valid_entry()]), "Skills Check")


# --- import ------------------------------------------------------------------------------------


@pytest.fixture
def content_file(app, tmp_path, monkeypatch):
    from tests.support.storage import FakeBucket

    path = tmp_path / "questions.json"
    monkeypatch.setitem(app.config, "BUCKET", FakeBucket())

    def write(data):
        path.write_text(json.dumps(data), encoding="utf-8")
        return str(path)

    return write


def test_import_stores_items_and_a_reimport_of_an_unchanged_file_writes_nothing(db_session, content_file):
    from models import SkillsCheckItem

    path = content_file([_valid_entry()])
    first = import_questions(db, path)
    second = import_questions(db, path)

    assert (first.added, first.updated) == (2, 0)
    assert (second.added, second.updated) == (0, 0)
    item = db_session.scalar(select(SkillsCheckItem).filter_by(item_key="oral.core.bus.1"))
    assert item is not None
    assert (item.skill, item.difficulty, item.answer, item.domain, item.practice) == (
        "en.oral.vocab_core", 1, "bus", "transport_places", False,
    )
    assert item.options[0] == {"value": "bus", "image": "skills/photos/bus.webp", "alt": "a bus"}


def test_reimport_updates_item_by_key(db_session, content_file):
    from models import SkillsCheckItem

    data = [_valid_entry()]
    import_questions(db, content_file(data))
    data[0]["items"][1]["prompt"] = "Tap the bus, please."
    data[0]["items"][1]["difficulty"] = 2

    result = import_questions(db, content_file(data))

    assert (result.added, result.updated) == (0, 1)
    rows = db_session.scalars(select(SkillsCheckItem).filter_by(item_key="oral.core.bus.1")).all()
    assert [(row.prompt, row.difficulty) for row in rows] == [("Tap the bus, please.", 2)]


def test_thin_skill_pool_warns_but_imports(db_session, content_file):
    path = content_file([_valid_entry()])

    result = import_questions(db, path)

    assert any("en.oral.vocab_core has 1 scored item" in warning and "needs 15" in warning
               for warning in result.warnings)
    assert result.added == 2


def test_courses_and_the_skills_entry_import_together(db_session, content_file):
    from models import Subject

    course = {"name": "Phonics", "icon": "book", "description": "p", "topics": [{
        "title": "T", "icon": "star", "description": "t", "overview_markdown": "# t", "level": 1,
        "lessons": [{"title": "L", "icon": "leaf", "description": "l", "game_type": None, "questions": [
            {"content_type": "multiple_choice", "question_prompt": "C", "question_text": "q",
             "options": ["a", "b"], "answer": "a"}]}]}]}
    import_questions(db, content_file([_valid_entry(), course]))

    assert {s.name for s in db_session.scalars(select(Subject))} == {"Phonics"}


def test_read_content_rejects_a_bad_skills_entry_and_names_it(content_file):
    bad = _entry(_item("oral.core.bus.1", skill="en.oral.telepathy"))
    with pytest.raises(ContentError, match="Skills Check"):
        read_content(content_file([bad]))


# --- prune -------------------------------------------------------------------------------------


def test_prune_lists_removed_skills_items(db_session, content_file):
    path = content_file([_valid_entry()])
    import_questions(db, path)
    trimmed = _entry(_item("oral.core.bus.practice", practice=True))

    plan = plan_prune(db, load_content(content_file([trimmed])))

    assert any("oral.core.bus.1" in line for line in plan.lines())
    assert len(plan.skills_item_ids) == 1


def test_a_prune_that_removes_nothing_is_empty(db_session, content_file):
    path = content_file([_valid_entry()])
    import_questions(db, path)

    assert plan_prune(db, load_content(path)).is_empty


def test_prune_clears_pending_item_in_skills_check_session(db_session, content_file, learner):
    from models import LearningSession, SkillsCheckItem

    path = content_file([_valid_entry()])
    import_questions(db, path)
    rows = db_session.scalars(select(SkillsCheckItem).order_by(SkillsCheckItem.item_key)).all()[::-1]
    keep_id, drop_id, keep_key = rows[0].id, rows[1].id, rows[0].item_key
    state = {"skills_check": {"pending_item_id": drop_id, "seen_item_ids": [keep_id, drop_id],
                              "current": {"skill": "en.oral.vocab_core", "asked": [keep_id, drop_id]}}}
    session = LearningSession(learner_id=learner.id, session_type="skills_check", subject_state=state,
                              asked_ids=[], history=[])
    db_session.add(session)
    db_session.commit()
    trimmed = [e for e in [_valid_entry()]]
    trimmed[0]["items"] = [item for item in trimmed[0]["items"] if item["item_key"] == keep_key]

    import_questions(db, content_file(trimmed), prune=True)
    db_session.expire_all()

    assert db_session.scalar(select(SkillsCheckItem).filter_by(id=drop_id)) is None
    stored = db_session.get(LearningSession, session.id)
    assert stored is not None
    sc = stored.subject_state["skills_check"]
    assert sc["pending_item_id"] is None
    assert sc["seen_item_ids"] == [keep_id]
    assert sc["current"]["asked"] == [keep_id]
