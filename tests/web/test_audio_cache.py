"""`/audio/<file>`: pre-generated ElevenLabs audio, served by the hash of its words.

A stored file is served as it is. A missing one is a 404 and never reaches ElevenLabs; pages are told
which clips exist (`Clips`), so they show no button for one that doesn't. The files are made ahead, in
one batch, for every text a button can read (`spoken_texts`), and `missing_clips` lists the gaps.
"""

from __future__ import annotations

import pytest

from helpers import audio_cache, eleven_labs
from tests.support.factories import (
    make_learning_content,
    make_map_question,
    make_question,
    make_subject,
)
from tests.support.storage import FakeBucket

pytestmark = pytest.mark.web


@pytest.fixture
def storage(app, monkeypatch):
    fake = FakeBucket()
    monkeypatch.setitem(app.config, "BUCKET", fake)
    return fake


@pytest.fixture
def no_api(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a request must never call ElevenLabs")

    monkeypatch.setattr(eleven_labs, "_synthesize", refuse)


def _question(db_session, text="Which is the cat?", **overrides):
    subject, topic, lesson, _first = make_learning_content(db_session)
    return make_question(db_session, subject, topic, lesson, question_text=text, **overrides)


# ── serving ──────────────────────────────────────────────────────────────────


def test_a_stored_file_is_served(client, db_session, storage, no_api):
    storage.write_key("audio/" + eleven_labs.audio_filename("Which is the cat?"), b"ID3stored")

    response = client.get(audio_cache.audio_url("Which is the cat?"))

    assert response.status_code == 200
    assert response.data == b"ID3stored"


def test_a_served_file_is_cached_for_good_by_the_browser(client, db_session, storage, no_api):
    storage.write_key("audio/" + eleven_labs.audio_filename("Which is the cat?"), b"ID3stored")

    response = client.get(audio_cache.audio_url("Which is the cat?"))

    assert "immutable" in response.headers["Cache-Control"]


def test_a_missing_file_is_a_404_even_for_a_question_in_the_database(client, db_session, storage, no_api):
    _question(db_session)

    response = client.get(audio_cache.audio_url("Which is the cat?"))

    assert response.status_code == 404


@pytest.mark.parametrize(
    "path",
    [
        "/audio/notahash.mp3",
        "/audio/" + "a" * 32 + ".wav",
        "/audio/" + "A" * 32 + ".mp3",
        "/audio/" + "a" * 31 + ".mp3",
        "/audio/..%2Fsecret.mp3",
    ],
)
def test_a_name_that_is_not_an_audio_hash_is_refused(client, db_session, storage, no_api, path):
    assert client.get(path).status_code == 404


# ── which clips a page may offer ─────────────────────────────────────────────


def test_a_page_is_told_only_about_clips_that_exist(client, db_session, storage):
    storage.write_key("audio/" + eleven_labs.audio_filename("cat"), b"ID3")

    clips = audio_cache.Clips()

    assert clips.url("<b>cat</b>") == audio_cache.audio_url("cat")
    assert clips.url("dog") is None
    assert clips.url("") is None


def test_the_bucket_is_listed_once_however_many_clips_a_page_asks_about(app, storage, monkeypatch):
    listings = []
    monkeypatch.setattr(storage, "names", lambda prefix: listings.append(prefix) or set())

    with app.app_context():
        clips = audio_cache.Clips()
        for word in ("cat", "dog", "sun"):
            clips.url(word)

    assert listings == ["audio/"]


def test_an_unreachable_bucket_does_not_take_every_speaker_away(app, storage, monkeypatch):
    """The page finds out by playing; losing a non-reader's audio over one failed listing is worse."""

    def broken(prefix):
        raise RuntimeError("bucket unreachable")

    monkeypatch.setattr(storage, "names", broken)

    with app.app_context():
        assert audio_cache.Clips().url("cat") == audio_cache.audio_url("cat")


# ── the words as spoken ──────────────────────────────────────────────────────


def test_markup_and_blanks_are_spoken_as_words(app):
    assert audio_cache.spoken_form("<p>The cat is ___ the <b>box</b>.</p>") == "The cat is blank the box."
    assert audio_cache.spoken_form("I {input} a student.") == "I blank a student."
    assert audio_cache.spoken_form("Fish &amp; chips") == "Fish & chips"
    assert audio_cache.audio_url("<b>cat</b>") == audio_cache.audio_url("cat")


def test_a_run_of_unclosed_brackets_is_read_in_linear_time(app):
    import time

    started = time.perf_counter()
    audio_cache.spoken_form("<" * 50_000)

    assert time.perf_counter() - started < 0.5


@pytest.mark.parametrize("text", ["", "   ", "<p></p>", None, "🐱", "⭐⭐", "!"])
def test_text_with_nothing_to_say_has_no_audio_url(app, text):
    assert audio_cache.audio_url(text) is None


# ── what the batch voices ────────────────────────────────────────────────────


def test_only_a_question_with_audio_is_spoken_with_its_words(db_session):
    _question(db_session, "On?", content_type="vocabulary_audio", word_bank=["cat"], question_sound=True)
    _question(db_session, "Never set?", content_type="vocabulary_audio", word_bank=["cow"], question_sound=None)
    _question(db_session, "Off?", content_type="vocabulary_audio", word_bank=["fish"], question_sound=False)

    texts = set(audio_cache.spoken_texts())

    assert {"On?", "cat", "Never set?", "cow"} <= texts
    assert not {"Off?", "fish"} & texts


def test_a_question_with_no_text_is_spoken_from_its_prompt(db_session):
    _question(db_session, "", question_prompt="What word matches?")
    _question(db_session, "Has text", question_prompt="Never read")

    texts = set(audio_cache.spoken_texts())

    assert {"What word matches?", "Has text"} <= texts
    assert "Never read" not in texts


@pytest.mark.parametrize(("game_type", "read"), [(None, False), ("rocket", True), ("potion_workshop", True)])
def test_options_are_spoken_only_where_tapping_one_says_it(db_session, game_type, read):
    subject, topic, lesson, _first = make_learning_content(db_session, game_type=game_type)
    make_question(db_session, subject, topic, lesson, question_text="Pick", options=["zebra"], answer="zebra")

    assert ("zebra" in audio_cache.spoken_texts()) is read


def test_match_up_pairs_are_spoken_but_not_the_stand_in_for_its_text(db_session):
    _question(
        db_session, "cat,dog", content_type="match", options=None,
        match_pairs=[{"left": "cat", "right": "kitten"}, {"left": "dog", "right": "puppy"}],
    )

    texts = set(audio_cache.spoken_texts())

    assert {"cat", "kitten", "dog", "puppy"} <= texts
    assert "cat,dog" not in texts


def test_a_run_of_pictures_does_not_stop_the_batch(db_session, monkeypatch):
    """A picture tile has no words to voice, and three refusals in a row would end every batch there."""
    pictures = ["🐱", "🐶", "🐟", "🐦"]
    _question(db_session, "", content_type="match", options=None,
              match_pairs=[{"left": f"animal {n}", "right": picture} for n, picture in enumerate(pictures)])
    asked = []
    monkeypatch.setattr(eleven_labs, "generate_audio", lambda text: asked.append(text) or "url")

    ready, total = audio_cache.generate_spoken_audio()

    assert ready == total
    assert "animal 3" in asked
    assert not set(pictures) & set(asked)


def test_words_to_drag_into_a_gap_are_not_spoken(db_session):
    _question(db_session, "I {input} here", content_type="text_comprehension_drag_drop", options=None, word_bank=["dragged"])

    assert "dragged" not in audio_cache.spoken_texts()


def test_placement_questions_with_audio_are_spoken_without_their_options(db_session):
    subject = make_subject(db_session)
    make_map_question(db_session, subject, question_text="Which word is a colour?", options=["green", "dog"])
    make_map_question(db_session, subject, question_text="Silent?", question_sound=False)

    texts = set(audio_cache.spoken_texts())

    assert "Which word is a colour?" in texts
    assert not {"Silent?", "green", "dog"} & texts


def test_listening_questions_are_voiced_first(db_session):
    """The batch can stop part way (credits, an outage): what only audio can ask comes first."""
    _question(db_session, "Lesson question")
    subject = make_subject(db_session, name="Scale")
    make_map_question(db_session, subject, question_text="Written")
    make_map_question(db_session, subject, question_text="Heard", audio_only=True)

    assert audio_cache.spoken_texts()[:2] == ["Heard", "Written"]


def test_the_landing_demo_questions_are_spoken(db_session):
    from routes.base._public import LANDING_DEMO_QUESTIONS

    demo_texts = {audio_cache.spoken_form(str(q["question_text"])) for q in LANDING_DEMO_QUESTIONS}

    assert demo_texts <= set(audio_cache.spoken_texts())


def test_a_landing_demo_question_with_its_audio_off_is_not_spoken(db_session, monkeypatch):
    from routes.base._public import LANDING_DEMO_QUESTIONS

    monkeypatch.setitem(LANDING_DEMO_QUESTIONS[0], "question_sound", False)

    assert LANDING_DEMO_QUESTIONS[0]["question_text"] not in audio_cache.spoken_texts()


def test_a_spoken_game_line_is_spoken_in_every_language_that_has_it(db_session):
    from helpers.i18n import _load_json, _resolve

    for lang in ("en", "ar"):
        assert _resolve(_load_json(lang) or {}, "learner.match_up.instruction") in audio_cache.spoken_texts()


def test_texts_are_listed_in_their_spoken_form(db_session):
    _question(db_session, "The cat is ___ the box.")

    texts = audio_cache.spoken_texts()

    assert "The cat is blank the box." in texts
    assert "The cat is ___ the box." not in texts
    assert "" not in texts


# ── what is missing ──────────────────────────────────────────────────────────


def _store_all_but(storage, *missing):
    for text in audio_cache.spoken_texts():
        if text not in missing:
            storage.write_key("audio/" + eleven_labs.audio_filename(text), b"ID3")


def test_missing_clips_names_each_text_without_one_and_where_it_is(client, db_session, storage):
    _question(db_session, "Which is the cat?")
    make_map_question(db_session, make_subject(db_session, name="Scale"), question_text="Heard", level=2, audio_only=True)
    _store_all_but(storage, "Which is the cat?", "Heard")

    missing, total = audio_cache.missing_clips()

    assert total == len(audio_cache.spoken_texts())
    assert [(m.text, m.listening) for m in missing] == [("Heard", True), ("Which is the cat?", False)]
    assert missing[0].where == "Map Test > Scale level 2"
    assert missing[1].where.count(" > ") == 2


def test_nothing_is_missing_once_every_clip_is_stored(client, db_session, storage):
    _question(db_session)
    _store_all_but(storage)

    assert audio_cache.missing_clips()[0] == []
