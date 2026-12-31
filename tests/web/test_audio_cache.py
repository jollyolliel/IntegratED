"""`/audio/<file>`: pre-generated ElevenLabs audio, served by the hash of its words.

A stored file is served as it is. A missing one is a 404 and never reaches ElevenLabs: the page
falls back to the browser's voice. The files are made ahead, in one batch, for every text the app
can read aloud (`spoken_texts`): question text, options, word banks, Match Up pairs, placement
questions, the landing demo and a few spoken game lines.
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


# ── looking a clip up by its words ───────────────────────────────────────────


def test_speak_points_a_text_at_its_audio_file(client, db_session, storage, no_api):
    response = client.get("/audio/speak", query_string={"text": "Which is the cat?"})

    assert response.status_code == 302
    assert response.headers["Location"].endswith(audio_cache.audio_url("Which is the cat?"))


def test_speak_ends_in_the_stored_file(client, db_session, storage, no_api):
    storage.write_key("audio/" + eleven_labs.audio_filename("cat"), b"ID3cat")

    response = client.get("/audio/speak", query_string={"text": "cat"}, follow_redirects=True)

    assert response.data == b"ID3cat"


def test_speak_with_nothing_to_say_is_a_404(client, db_session, storage, no_api):
    assert client.get("/audio/speak").status_code == 404
    assert client.get("/audio/speak", query_string={"text": "  "}).status_code == 404


def test_speak_for_words_that_were_never_generated_ends_in_a_404(client, db_session, storage, no_api):
    response = client.get("/audio/speak", query_string={"text": "Say something else"}, follow_redirects=True)

    assert response.status_code == 404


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


def test_speak_refuses_text_longer_than_any_read_aloud(client, db_session, storage, no_api):
    response = client.get("/audio/speak", query_string={"text": "a" * (audio_cache.MAX_SPOKEN_CHARS + 1)})

    assert response.status_code == 404


@pytest.mark.parametrize("text", ["", "   ", "<p></p>", None])
def test_text_with_nothing_to_say_has_no_audio_url(app, text):
    assert audio_cache.audio_url(text) is None


# ── what the batch voices ────────────────────────────────────────────────────


def test_only_a_question_with_audio_is_spoken_with_its_options(db_session):
    _question(db_session, "On?", options=["cat", "dog"], question_sound=True)
    _question(db_session, "Never set?", options=["cow", "hen"], question_sound=None)
    _question(db_session, "Off?", options=["fish", "bird"], question_sound=False)

    texts = audio_cache.spoken_texts()

    assert {"On?", "cat", "dog", "Never set?", "cow", "hen"} <= texts
    assert not {"Off?", "fish", "bird"} & texts


def test_word_bank_words_and_match_up_pairs_are_spoken(db_session):
    _question(db_session, "Tap a word", content_type="vocabulary_audio", options=None, word_bank=["sun", "moon"])
    _question(
        db_session, "", content_type="match", options=None,
        match_pairs=[{"left": "cat", "right": "kitten"}, {"left": "dog", "right": "puppy"}],
    )

    assert {"sun", "moon", "cat", "kitten", "dog", "puppy"} <= audio_cache.spoken_texts()


def test_placement_questions_with_audio_are_spoken_with_their_options(db_session):
    subject = make_subject(db_session)
    make_map_question(db_session, subject, question_text="Which word is a colour?", options=["green", "dog"])
    make_map_question(
        db_session, subject, question_text="Silent?", options=["quiet", "still"], question_sound=False,
    )

    texts = audio_cache.spoken_texts()

    assert {"Which word is a colour?", "green", "dog"} <= texts
    assert not {"Silent?", "quiet", "still"} & texts


def test_the_landing_demo_questions_are_spoken(db_session):
    from routes.base._public import LANDING_DEMO_QUESTIONS

    demo_texts = {audio_cache.spoken_form(str(q["question_text"])) for q in LANDING_DEMO_QUESTIONS}

    assert demo_texts <= audio_cache.spoken_texts()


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
