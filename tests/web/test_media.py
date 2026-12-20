"""Public school images: a school's photo and logo are files under `static/`."""

from __future__ import annotations

import pytest

from tests.support.factories import make_school

pytestmark = pytest.mark.web


def test_a_school_photo_is_served_from_static(client, db_session):
    make_school(db_session, name="Static School", image_path="img/acs-athens.jpg")

    html = client.get("/schools").get_data(as_text=True)

    assert 'src="/static/img/acs-athens.jpg' in html


def test_there_is_no_bucket_image_route_for_schools(client):
    assert client.get("/media/images/acs-athens.jpg").status_code == 404


def _content_bucket(monkeypatch):
    from routes.learner import _content_files
    from tests.support.storage import FakeBucket, use_fake_storage

    bucket = FakeBucket()
    bucket.write_key("content/images/skills/cat.webp", b"RIFFxxxxWEBP")
    bucket.write_key("content/audio/phonemes/s.mp3", b"ID3")
    bucket.write_key("worksheets/secret.pdf", b"%PDF")
    use_fake_storage(monkeypatch, bucket, targets=[_content_files])
    return bucket


def test_content_file_requires_learner_login(client, monkeypatch):
    _content_bucket(monkeypatch)

    response = client.get("/learner/content-file/content/images/skills/cat.webp")

    assert response.status_code in (302, 401)


def test_content_file_serves_a_skills_photo_and_a_sound(authenticated_learner, client, monkeypatch):
    _content_bucket(monkeypatch)

    photo = client.get("/learner/content-file/content/images/skills/cat.webp")
    sound = client.get("/learner/content-file/content/audio/phonemes/s.mp3")

    assert (photo.status_code, photo.mimetype) == (200, "image/webp")
    assert (sound.status_code, sound.mimetype) == (200, "audio/mpeg")


def test_content_file_refuses_path_outside_content_prefix(authenticated_learner, client, monkeypatch):
    _content_bucket(monkeypatch)

    for key in (
        "worksheets/secret.pdf",
        "content/images/skills/../../../worksheets/secret.pdf",
        "content/images/skills/missing.webp",
        "content/images/skills/notes.txt",
    ):
        assert client.get(f"/learner/content-file/{key}").status_code == 404, key


def test_a_gated_learner_can_still_fetch_content_files(client, db_session, school, monkeypatch):
    from tests.support.auth import login_as
    from tests.support.factories import make_learner

    _content_bucket(monkeypatch)
    login_as(client, make_learner(db_session, school, completed_survey=False))

    response = client.get("/learner/content-file/content/images/skills/cat.webp")

    assert response.status_code == 200
