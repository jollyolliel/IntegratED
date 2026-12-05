"""The administrator's announcement screen: list, create, schedule, edit, retire, delete a draft."""

from __future__ import annotations

import re
from datetime import timedelta

import pytest
from sqlalchemy import select

from helpers.announcements import get_pending_announcement
from helpers.utils import utcnow_naive
from tests.support.assertions import assert_success
from tests.support.factories import (
    make_feature_announcement,
    make_learner,
    make_school,
    make_teacher,
)

pytestmark = pytest.mark.web


def _form(**overrides):
    data = {
        "title": "Brand new garden",
        "body": "Plants grow when you finish a lesson.",
        "layout": "text_only",
        "roles": ["learner"],
        "when": "now",
    }
    data.update(overrides)
    return data


def _only_announcement(db_session):
    from models import FeatureAnnouncement

    db_session.expire_all()
    return db_session.scalars(select(FeatureAnnouncement)).one()


@pytest.fixture
def events(monkeypatch):
    from routes.administrator import announcements

    captured = []
    monkeypatch.setattr(announcements, "capture_event",
                        lambda user, name, properties=None: captured.append((name, properties)))
    return captured


# ── pages ────────────────────────────────────────────────────────────────────


def test_the_list_shows_every_announcement_with_its_status(client, db_session, authenticated_admin):
    make_feature_announcement(db_session, title="Live one")
    make_feature_announcement(db_session, title="Draft one", live=False)
    make_feature_announcement(db_session, title="Old one", retired_at=utcnow_naive())

    body = assert_success(client.get("/admin/announcements")).get_data(as_text=True)

    for marker in ["Live one", "Draft one", "Old one", 'href="/admin/announcements/new"']:
        assert marker in body


def test_the_list_says_so_when_there_are_none(client, db_session, authenticated_admin):
    body = assert_success(client.get("/admin/announcements")).get_data(as_text=True)

    assert 'data-empty="announcements"' in body


def test_the_new_form_renders_every_field(client, db_session, authenticated_admin):
    make_school(db_session, name="ACS Athens")

    body = assert_success(client.get("/admin/announcements/new")).get_data(as_text=True)

    for marker in ['name="title"', 'name="body_html"', 'name="layout"', 'name="image_url"', 'name="cta_label"',
                   'name="cta_url"', 'name="secondary_label"', 'name="roles"', 'name="school_ids"',
                   'name="when"', 'name="publish_date"', 'name="publish_time"', "ACS Athens"]:
        assert marker in body


def test_the_dashboard_links_to_announcements(client, db_session, authenticated_admin):
    body = assert_success(client.get("/admin/dashboard")).get_data(as_text=True)

    assert 'href="/admin/announcements"' in body


@pytest.mark.parametrize("path", ["/admin/announcements", "/admin/announcements/new"])
def test_a_non_admin_is_sent_to_login(client, db_session, authenticated_teacher, path):
    response = client.get(path)

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


# ── creating ─────────────────────────────────────────────────────────────────


def test_publishing_now_offers_it_to_the_learner(client, db_session, authenticated_admin, events):
    school = make_school(db_session)
    learner = make_learner(db_session, school, make_teacher(db_session, school))

    response = client.post("/admin/announcements/new", data=_form(title="Garden is here"))

    assert response.status_code == 302
    announcement = _only_announcement(db_session)
    assert announcement.status == "live"
    assert announcement.uid.startswith("garden-is-here-")
    assert [name for name, _ in events] == ["announcement_created", "announcement_published"]

    # What the learner's dashboard renders (tests/web/test_learner.py covers the popup itself).
    pending = get_pending_announcement(learner)
    assert pending is not None and pending.id == announcement.id


def test_saving_a_draft_publishes_nothing(client, db_session, authenticated_admin, events):
    client.post("/admin/announcements/new", data=_form(when="draft"))

    announcement = _only_announcement(db_session)
    assert announcement.status == "draft"
    assert announcement.live_seq is None
    assert [name for name, _ in events] == ["announcement_created"]


def test_scheduling_stores_the_time_and_waits(client, db_session, authenticated_admin, events):
    client.post("/admin/announcements/new", data=_form(when="later", publish_date="2031-01-15", publish_time="09:00"))

    announcement = _only_announcement(db_session)
    assert announcement.status == "scheduled"
    # January: Athens is UTC+2.
    assert announcement.publish_at.isoformat() == "2031-01-15T07:00:00"
    assert ("announcement_published", {"announcement_uid": announcement.uid, "scheduled": True,
                                       "roles": ["learner"], "school_count": 0}) in events


def test_an_invalid_form_is_shown_again_with_what_was_typed(client, db_session, authenticated_admin):
    from models import FeatureAnnouncement

    response = client.post("/admin/announcements/new", data=_form(title="Kept title", roles=[]))

    assert response.status_code == 400
    body = response.get_data(as_text=True)
    assert "Kept title" in body
    assert db_session.scalars(select(FeatureAnnouncement)).first() is None


# ── editing ──────────────────────────────────────────────────────────────────


def test_the_edit_form_is_filled_with_the_announcement(client, db_session, authenticated_admin):
    announcement = make_feature_announcement(db_session, title="Filled in", live=False)

    body = assert_success(client.get(f"/admin/announcements/{announcement.id}/edit")).get_data(as_text=True)

    assert 'value="Filled in"' in body


def test_editing_a_live_announcement_keeps_it_live_and_in_place(client, db_session, authenticated_admin, events):
    announcement = make_feature_announcement(db_session, roles=["learner"])
    seq = announcement.live_seq

    response = client.post(f"/admin/announcements/{announcement.id}/edit", data=_form(title="Typo fixed"))

    assert response.status_code == 302
    edited = _only_announcement(db_session)
    assert edited.content["title"] == "Typo fixed"
    assert edited.status == "live"
    assert edited.live_seq == seq
    assert [name for name, _ in events] == ["announcement_updated"]


def test_publishing_a_draft_from_the_edit_form(client, db_session, authenticated_admin, events):
    announcement = make_feature_announcement(db_session, live=False)

    client.post(f"/admin/announcements/{announcement.id}/edit", data=_form(when="now"))

    assert _only_announcement(db_session).status == "live"
    assert [name for name, _ in events] == ["announcement_updated", "announcement_published"]


def test_a_scheduled_announcement_can_go_back_to_draft(client, db_session, authenticated_admin):
    announcement = make_feature_announcement(db_session, live=False, publish_at=utcnow_naive() + timedelta(days=2))

    client.post(f"/admin/announcements/{announcement.id}/edit", data=_form(when="draft"))

    edited = _only_announcement(db_session)
    assert edited.status == "draft"
    assert edited.publish_at is None


def test_a_retired_announcement_cannot_be_edited(client, db_session, authenticated_admin):
    announcement = make_feature_announcement(db_session, title="Gone", retired_at=utcnow_naive())

    response = client.post(f"/admin/announcements/{announcement.id}/edit", data=_form(title="Back"))

    assert response.status_code == 302
    assert _only_announcement(db_session).content["title"] == "Gone"


def test_editing_an_unknown_announcement_is_a_404(client, db_session, authenticated_admin):
    assert client.get("/admin/announcements/999999/edit").status_code == 404


# ── retiring and deleting ────────────────────────────────────────────────────


def test_retiring_takes_it_off_dashboards(client, db_session, authenticated_admin, events):
    school = make_school(db_session)
    learner = make_learner(db_session, school, make_teacher(db_session, school))
    announcement = make_feature_announcement(db_session, roles=["learner"], title="Going away")

    response = client.post(f"/admin/announcements/{announcement.id}/retire",
                           headers={"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})

    assert response.get_json()["success"] is True
    assert _only_announcement(db_session).status == "retired"
    assert events[0][0] == "announcement_retired"

    assert get_pending_announcement(learner) is None


def test_a_draft_can_be_deleted(client, db_session, authenticated_admin):
    from models import FeatureAnnouncement

    announcement = make_feature_announcement(db_session, live=False)

    client.post(f"/admin/announcements/{announcement.id}/delete")

    assert db_session.get(FeatureAnnouncement, announcement.id) is None


def test_a_live_announcement_cannot_be_deleted(client, db_session, authenticated_admin):
    """Only drafts: a live one holds a place in everyone's dismissal mark, so it is retired instead."""
    from models import FeatureAnnouncement

    announcement = make_feature_announcement(db_session)

    response = client.post(f"/admin/announcements/{announcement.id}/delete")

    assert response.status_code == 400
    db_session.expire_all()
    assert db_session.get(FeatureAnnouncement, announcement.id) is not None


# ── the visual editor ────────────────────────────────────────────────────────


def test_the_editor_shows_the_popup_to_edit_in_place(client, db_session, authenticated_admin):
    body = assert_success(client.get("/admin/announcements/new")).get_data(as_text=True)

    for marker in ['data-announce-editor', 'data-edit="title"', 'data-edit="body"', 'data-edit="badge"',
                   'data-edit="cta_label"', 'data-edit="secondary_label"', 'contenteditable',
                   'name="body_html"', 'data-format="bold"', 'data-format="link"', 'data-image-upload']:
        assert marker in body
    assert len(re.findall(r'<input[^>]*name="layout"', body)) == 3


def test_the_editor_is_filled_with_the_formatted_message(client, db_session, authenticated_admin):
    announcement = make_feature_announcement(db_session, live=False)
    announcement.content = {**announcement.content, "body_html": "<p>Now <strong>bold</strong></p>"}
    db_session.commit()

    body = assert_success(client.get(f"/admin/announcements/{announcement.id}/edit")).get_data(as_text=True)

    assert "Now <strong>bold</strong>" in body


def test_a_formatted_message_reaches_the_learner_popup(client, db_session, authenticated_admin):
    from tests.support.auth import login_as

    school = make_school(db_session)
    learner = make_learner(db_session, school, make_teacher(db_session, school))

    client.post("/admin/announcements/new", data=_form(body="", body_html="<p>Grow <strong>fast</strong><script>x</script></p>"))

    from flask import g

    # The suite's app context outlives requests, so Flask-Login's cached admin must go first.
    g.pop("_login_user", None)
    login_as(client, learner)
    page = assert_success(client.get("/learner/")).get_data(as_text=True)
    assert "Grow <strong>fast</strong>" in page
    assert "<script>x</script>" not in page


# ── image upload ─────────────────────────────────────────────────────────────

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def _storage(monkeypatch):
    from routes.administrator import announcements
    from tests.support.storage import use_fake_storage

    return use_fake_storage(monkeypatch, targets=(announcements,))


def test_an_image_can_be_uploaded_for_an_announcement(client, db_session, authenticated_admin, monkeypatch):
    import io

    storage = _storage(monkeypatch)

    response = client.post("/admin/announcements/image", data={"image": (io.BytesIO(PNG_BYTES), "garden.png")},
                           content_type="multipart/form-data", headers={"X-Requested-With": "XMLHttpRequest"})

    data = response.get_json()
    assert data["success"] is True
    filename = data["url"].rsplit("/", 1)[1]
    assert data["url"].startswith("/news/images/")
    assert storage.under("images/")[filename] == PNG_BYTES


def test_an_upload_that_is_not_an_image_is_refused(client, db_session, authenticated_admin, monkeypatch):
    import io

    storage = _storage(monkeypatch)

    response = client.post("/admin/announcements/image", data={"image": (io.BytesIO(b"<svg/>"), "x.svg")},
                           content_type="multipart/form-data", headers={"X-Requested-With": "XMLHttpRequest"})

    assert response.status_code == 400
    assert response.get_json()["success"] is False
    assert storage.under("images/") == {}


def test_a_non_admin_cannot_upload_an_image(client, db_session, authenticated_teacher, monkeypatch):
    import io

    storage = _storage(monkeypatch)

    response = client.post("/admin/announcements/image", data={"image": (io.BytesIO(PNG_BYTES), "garden.png")},
                           content_type="multipart/form-data")

    assert response.status_code == 302
    assert storage.under("images/") == {}
