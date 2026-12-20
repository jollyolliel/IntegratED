"""The audio manifest: everything the app can speak, and which of it is in the bucket.

One list feeds the batch generator, `flask audio-status` and the production readiness guard. The
call-site test at the bottom fails when a page speaks text the manifest does not cover.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from helpers import audio_cache, eleven_labs
from helpers.audio_cache import SPOKEN_UI_KEYS, AudioEntry
from tests.support.factories import (
    make_learning_content,
    make_map_question,
    make_question,
)
from tests.support.storage import FakeBucket

pytestmark = pytest.mark.web

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def bucket(app, monkeypatch):
    fake = FakeBucket()
    monkeypatch.setitem(app.config, "BUCKET", fake)
    return fake


def _item(db_session, key, **fields):
    from models import SkillsCheckItem

    base = {
        "item_key": key, "skill": "en.oral.vocab_core", "difficulty": 1, "content_type": "multiple_choice",
        "prompt": None, "tutor_text": "x", "options": [], "answer": "a", "practice": False,
    }
    base.update(fields)
    db_session.add(SkillsCheckItem(**base))
    db_session.commit()


def _by_key(entries):
    return {entry.key: entry for entry in entries}


# ── what is in it ────────────────────────────────────────────────────────────


def test_each_entry_names_its_bucket_key_and_its_sources(db_session, bucket):
    subject, topic, lesson, _first = make_learning_content(db_session)
    make_question(db_session, subject, topic, lesson, question_text="Which is the cat?", options=["cat", "dog"])
    make_map_question(db_session, subject, question_text="Tap the cat", options=["cat", "dog"])

    entries = _by_key(audio_cache.audio_manifest())

    cat = entries["audio/" + eleven_labs.audio_filename("cat")]
    assert cat == AudioEntry(
        kind="speech", text="cat", key="audio/" + eleven_labs.audio_filename("cat"), sources=("lessons", "placement")
    )
    assert entries["audio/" + eleven_labs.audio_filename("Tap the cat")].sources == ("placement",)


def test_a_skills_check_prompt_is_spoken_and_a_recorded_clip_is_a_clip(db_session, bucket):
    _item(db_session, "a.1", prompt="Show me the apple")
    _item(db_session, "s.1", skill="en.code.letter_sounds", target="s", prompt_audio="phonemes/s.mp3")

    entries = _by_key(audio_cache.audio_manifest())

    apple = entries["audio/" + eleven_labs.audio_filename("Show me the apple")]
    assert (apple.kind, apple.sources) == ("speech", ("skills_check",))
    clip = entries["content/audio/phonemes/s.mp3"]
    assert (clip.kind, clip.text, clip.sources) == ("clip", "phonemes/s.mp3", ("skills_check",))


def test_an_ipa_item_is_voiced_from_its_ipa_and_a_recorded_clip_overrides_it(db_session, bucket):
    _item(db_session, "s.1", skill="en.code.letter_sounds", target="s", prompt_ipa="s")
    _item(db_session, "m.1", skill="en.code.letter_sounds", target="m", prompt_ipa="m", prompt_audio="phonemes/m.mp3")

    entries = _by_key(audio_cache.audio_manifest())

    ipa_key = "audio/" + eleven_labs.audio_filename(audio_cache.ipa_speech("s"))
    assert entries[ipa_key].kind == "ipa"
    assert entries[ipa_key].text == audio_cache.ipa_speech("s")
    assert "audio/" + eleven_labs.audio_filename(audio_cache.ipa_speech("m")) not in entries
    assert entries["content/audio/phonemes/m.mp3"].kind == "clip"


def test_the_interface_lines_and_the_landing_demo_are_in_it(db_session, bucket):
    from routes.base._public import LANDING_DEMO_QUESTIONS

    entries = audio_cache.audio_manifest()

    sources = {source for entry in entries for source in entry.sources}
    assert {"interface", "landing_demo"} <= sources
    demo = audio_cache.spoken_form(str(LANDING_DEMO_QUESTIONS[0]["question_text"]))
    assert "audio/" + eleven_labs.audio_filename(demo) in _by_key(entries)


def test_asking_for_some_sources_leaves_out_the_rest(db_session, bucket):
    subject, topic, lesson, _first = make_learning_content(db_session)
    make_question(db_session, subject, topic, lesson, question_text="Lesson only words", options=[])
    _item(db_session, "a.1", prompt="Skills only words")

    texts = {entry.text for entry in audio_cache.audio_manifest({"skills_check"})}

    assert texts == {"Skills only words"}


def test_the_texts_the_batch_voices_exclude_clips(db_session, bucket):
    _item(db_session, "s.1", skill="en.code.letter_sounds", target="s", prompt_audio="phonemes/s.mp3")

    assert "phonemes/s.mp3" not in audio_cache.spoken_texts()


# ── what is missing ──────────────────────────────────────────────────────────


def test_status_splits_the_manifest_into_present_and_missing(db_session, bucket):
    _item(db_session, "a.1", prompt="Have it")
    _item(db_session, "a.2", prompt="Lack it")
    _item(db_session, "s.1", skill="en.code.letter_sounds", target="s", prompt_audio="phonemes/s.mp3")
    bucket.write_key("audio/" + eleven_labs.audio_filename("Have it"), b"ID3")

    status = audio_cache.audio_status({"skills_check"})

    assert [entry.text for entry in status.present] == ["Have it"]
    assert sorted(entry.text for entry in status.missing) == ["Lack it", "phonemes/s.mp3"]
    assert status.ratio == pytest.approx(1 / 3)


def test_an_empty_manifest_is_fully_ready(db_session, bucket):
    assert audio_cache.audio_status({"skills_check"}).ratio == 1.0


# ── the generator uses the same list ─────────────────────────────────────────


def test_the_batch_voices_ipa_text_and_cannot_make_a_clip(db_session, bucket, monkeypatch):
    from settings import Settings

    spoken = []
    monkeypatch.setattr(eleven_labs, "get_bucket", lambda: bucket)
    monkeypatch.setattr(eleven_labs, "_synthesize", lambda text, voice_id: spoken.append(text) or b"ID3")
    monkeypatch.setattr(
        eleven_labs, "get_settings",
        lambda: Settings.from_env({**os.environ, "APP_ENV": "development", "TTS_ENABLED": "true", "ELEVEN_API_KEY": "k"}),
    )
    _item(db_session, "s.1", skill="en.code.letter_sounds", target="s", prompt_ipa="s")
    _item(db_session, "m.1", skill="en.code.letter_sounds", target="m", prompt_audio="phonemes/m.mp3")

    ready, total = audio_cache.generate_spoken_audio()

    # The interface lines and the landing demo are voiced too; the clip never is.
    assert ready == total == len(audio_cache.audio_manifest()) - 1
    assert audio_cache.ipa_speech("s") in spoken
    assert "phonemes/m.mp3" not in spoken


# ── flask audio-status ───────────────────────────────────────────────────────


def test_audio_status_command_lists_what_is_missing(app, db_session, bucket):
    _item(db_session, "a.1", prompt="Lack it")
    _item(db_session, "s.1", skill="en.code.letter_sounds", target="s", prompt_audio="phonemes/s.mp3")

    result = app.test_cli_runner().invoke(args=["audio-status", "--source", "skills_check"])

    assert result.exit_code == 0, result.output
    assert "0 of 2" in result.output
    assert "Lack it" in result.output
    assert "content/audio/phonemes/s.mp3" in result.output
    assert "skills_check" in result.output


def test_audio_status_command_can_fail_a_release_that_is_not_ready(app, db_session, bucket):
    _item(db_session, "a.1", prompt="Lack it")

    result = app.test_cli_runner().invoke(args=["audio-status", "--strict", "--source", "skills_check"])

    assert result.exit_code == 1


# ── every page that speaks is covered ────────────────────────────────────────

_JS_CALL = re.compile(r"\b(?:ReadAloud\.(?:play|speak)|GameKit\.(?:speak|speakQuestion))\(")
_PY_CALL = re.compile(r"\b(?:audio_url|linked_audio)\(")

#: Every front-end call that speaks, by file and argument, and the manifest source that covers it:
#: a source name (see `audio_cache.AUDIO_SOURCES`) or `ui:<key>` for a `SPOKEN_UI_KEYS` line, or a
#: tuple of those when one call speaks several lines.
#: Adding a call means adding a row here, which means checking its words are in `audio_manifest`.
SPEAKING_CALLS = {
    ("templates/page_components/landing/lesson_demo.jx", "DEMO[qi].question_text"): "landing_demo",
    ("templates/components/game_kit.jx", "text"): "forwarded",
    ("templates/components/game_kit.jx", "q.question_text || q.question_prompt"): "lessons",
    ("templates/pages/learner/map.jx", "question.question_text || question.question_prompt"): "placement",
    ("templates/pages/learner/learning/quiz.jx", "question.question_text || question.question_prompt"): "lessons",
    ("templates/pages/learner/learning/quiz.jx", "word"): "lessons",
    ("templates/pages/learner/learning/garden_grow.jx", "questions[qi]"): "lessons",
    ("templates/pages/learner/learning/garden_grow.jx", "word"): "lessons",
    ("templates/pages/learner/learning/rocket.jx", "questions[qi]"): "lessons",
    ("templates/pages/learner/learning/rocket.jx", "word"): "lessons",
    ("templates/pages/learner/learning/word_storm.jx", "questions[qi]"): "lessons",
    ("templates/pages/learner/learning/word_storm.jx", "b.word"): "lessons",
    ("templates/pages/learner/learning/match_up.jx", "T.instruction"): "ui:learner.match_up.instruction",
    ("templates/pages/learner/learning/match_up.jx", 'b.querySelector(".mu-tile-word").textContent'): "lessons",
    ("templates/pages/learner/learning/potion_workshop.jx", 'document.getElementById("bookTitle").textContent'): "ui:learner.potion_workshop.book_title_first",
    ("templates/pages/learner/learning/potion_workshop.jx", "current.steps[stepIdx]"): "lessons",
    ("templates/pages/learner/learning/potion_workshop.jx", "word"): "lessons",
    ("templates/pages/learner/learning/potion_workshop.jx", "step"): "lessons",
    # The skills check page: item prompts are clips the API names (`prompt_audio_url`), its interface
    # lines go through `speakLine` (checked below), and a learner alone hears the two `_solo` questions.
    ("templates/pages/learner/skills_check.jx", "null"): "skills_check",
    ("templates/pages/learner/skills_check.jx", "str('sound_check')"): "ui:learner.skills_check.sound_check",
    ("templates/pages/learner/skills_check.jx", "str(name)"): "speak_line",
    ("templates/pages/learner/skills_check.jx", "S[key]"): (
        "ui:learner.skills_check.intake.scripts_solo", "ui:learner.skills_check.intake.schooling_solo"),
}

#: Python callers that turn words into a clip URL, and what they speak.
URL_BUILDERS = {
    "routes/api/lessons.py": "lessons",
    "routes/api/map_test.py": "placement",
    "routes/api/skills_check.py": "skills_check",
    "helpers/audio_cache.py": "forwarded",
    "helpers/eleven_labs.py": "forwarded",
}


def _argument(source: str, start: int) -> str:
    depth, i = 1, start
    while depth and i < len(source):
        depth += {"(": 1, ")": -1}.get(source[i], 0)
        i += 1
    arg = source[start : i - 1]
    return re.split(r",\s*\{", arg, maxsplit=1)[0].strip()


def _front_end_calls() -> set[tuple[str, str]]:
    found = set()
    for path in (ROOT / "templates").rglob("*"):
        if path.suffix not in {".jx", ".js", ".html"} or path.name == "read_aloud.jx":
            continue
        source = path.read_text(encoding="utf-8")
        for match in _JS_CALL.finditer(source):
            found.add((str(path.relative_to(ROOT)), _argument(source, match.end())))
    return found


def test_every_front_end_call_that_speaks_is_registered_with_a_manifest_source():
    found = _front_end_calls()

    unregistered = sorted(found - SPEAKING_CALLS.keys())
    assert not unregistered, f"these calls speak text no manifest source is known to cover: {unregistered}"
    stale = sorted(SPEAKING_CALLS.keys() - found)
    assert not stale, f"these rows no longer match a call: {stale}"


def test_every_registered_source_exists_in_the_manifest_vocabulary():
    for value in SPEAKING_CALLS.values():
        for source in (value,) if isinstance(value, str) else value:
            if source.startswith("ui:"):
                assert source[3:] in SPOKEN_UI_KEYS
            else:
                assert source in {"forwarded", "speak_line", *audio_cache.AUDIO_SOURCES}


def test_every_line_the_skills_check_page_speaks_is_a_spoken_interface_key():
    page = (ROOT / "templates/pages/learner/skills_check.jx").read_text(encoding="utf-8")
    names = set(re.findall(r"speakLine\('(\w+)'", page)) | {"strength_" + n for n in ("words", "letters", "reading", "numbers")}
    names.discard("strength_")  # the prefix of `speakLine('strength_' + name)`

    assert {"part_done_title", "done_title", "practice_good", "practice_try", "slow_down", "dont_know"} <= names
    for name in names:
        assert f"learner.skills_check.{name}" in SPOKEN_UI_KEYS, name


def test_every_python_caller_that_builds_a_clip_url_is_registered():
    found = set()
    for folder in ("routes", "helpers"):
        for path in (ROOT / folder).rglob("*.py"):
            if _PY_CALL.search(path.read_text(encoding="utf-8")):
                found.add(str(path.relative_to(ROOT)))

    assert found == URL_BUILDERS.keys()


def test_the_potion_book_title_is_spoken_in_both_forms():
    assert {"learner.potion_workshop.book_title_first", "learner.potion_workshop.book_title_next"} <= set(SPOKEN_UI_KEYS)
