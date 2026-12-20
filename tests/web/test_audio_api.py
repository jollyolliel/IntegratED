"""`POST /api/audio`: the stored clip for some words, else 404 — never a call to ElevenLabs.

It is the signed-in twin of `GET /audio/speak?text=…`: the words travel in the body, not the URL,
and any role may ask. `{"ipa": "s"}` asks for the clip of a bare sound (`audio_cache.ipa_speech`).
"""

from __future__ import annotations

import pytest

from helpers import audio_cache, eleven_labs
from tests.support.auth import login_as
from tests.support.factories import make_learner, make_teacher, make_volunteer
from tests.support.storage import FakeBucket

pytestmark = pytest.mark.web


@pytest.fixture
def storage(app, monkeypatch):
    fake = FakeBucket()
    monkeypatch.setitem(app.config, "BUCKET", fake)
    return fake


@pytest.fixture(autouse=True)
def no_api(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a request must never call ElevenLabs")

    monkeypatch.setattr(eleven_labs, "_synthesize", refuse)


def _store(storage, text):
    storage.write_key("audio/" + eleven_labs.audio_filename(audio_cache.spoken_form(text)), b"ID3" + text.encode())


def test_a_stored_clip_comes_back_as_audio(client, db_session, storage):
    login_as(client, make_learner(db_session))
    _store(storage, "Which is the cat?")

    response = client.post("/api/audio", json={"text": "Which is the cat?"})

    assert response.status_code == 200
    assert response.mimetype == "audio/mpeg"
    assert response.data == b"ID3Which is the cat?"


def test_the_clip_is_found_by_the_spoken_form_of_the_words(client, db_session, storage):
    login_as(client, make_learner(db_session))
    _store(storage, "The cat is blank the box.")

    response = client.post("/api/audio", json={"text": "<p>The cat is ___ the <b>box</b>.</p>"})

    assert response.status_code == 200


def test_a_clip_that_was_never_made_is_a_404_and_is_not_generated(client, db_session, storage):
    login_as(client, make_learner(db_session))

    response = client.post("/api/audio", json={"text": "Never made"})

    assert response.status_code == 404
    assert response.get_json() == {"error": "audio_missing"}


@pytest.mark.parametrize("body", [{}, {"text": ""}, {"text": "   "}, {"text": 5}, {"text": "x" * 2001}, {"ipa": ""}, {"ipa": 3}])
def test_a_body_with_nothing_to_say_is_a_400(client, db_session, storage, body):
    login_as(client, make_learner(db_session))

    assert client.post("/api/audio", json=body).status_code == 400


def test_a_body_that_is_not_json_is_a_400(client, db_session, storage):
    login_as(client, make_learner(db_session))

    assert client.post("/api/audio", data="Which is the cat?").status_code == 400


def test_a_bare_sound_is_found_by_its_ipa(client, db_session, storage):
    login_as(client, make_learner(db_session))
    storage.write_key("audio/" + eleven_labs.audio_filename(audio_cache.ipa_speech("s")), b"ID3sss")

    response = client.post("/api/audio", json={"ipa": "s"})

    assert response.status_code == 200
    assert response.data == b"ID3sss"


def test_an_ipa_clip_is_not_found_by_plain_text(client, db_session, storage):
    login_as(client, make_learner(db_session))
    storage.write_key("audio/" + eleven_labs.audio_filename(audio_cache.ipa_speech("s")), b"ID3sss")

    assert client.post("/api/audio", json={"text": "s"}).status_code == 404


def test_the_get_twin_serves_the_same_clip(client, db_session, storage):
    login_as(client, make_learner(db_session))
    storage.write_key("audio/" + eleven_labs.audio_filename(audio_cache.ipa_speech("s")), b"ID3sss")

    assert client.get(audio_cache.ipa_url("s")).data == b"ID3sss"


def test_signed_out_is_refused(client, db_session, storage):
    _store(storage, "cat")

    response = client.post("/api/audio", json={"text": "cat"})

    assert response.status_code in (302, 401)


@pytest.mark.parametrize("make", [make_learner, make_teacher, make_volunteer])
def test_any_signed_in_role_may_ask(client, db_session, storage, make):
    login_as(client, make(db_session))
    _store(storage, "cat")

    assert client.post("/api/audio", json={"text": "cat"}).status_code == 200


def test_a_page_full_of_audio_buttons_is_not_cut_off_by_the_api_limit(client, db_session, storage):
    login_as(client, make_learner(db_session))
    _store(storage, "cat")

    statuses = {client.post("/api/audio", json={"text": "cat"}).status_code for _ in range(90)}

    assert statuses == {200}
