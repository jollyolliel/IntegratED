"""The worksheet step a lesson may carry: reached from the path, marked done once, seen by the teacher."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from tests.support.assertions import assert_denied, assert_redirects_to, assert_success
from tests.support.auth import login_as
from tests.support.factories import (
    make_learner,
    make_lesson,
    make_subject,
    make_topic,
    make_worksheet,
)

pytestmark = pytest.mark.web


@pytest.fixture
def step(db_session):
    """A lesson with a markdown worksheet attached, followed by one without."""
    topic = make_topic(db_session, make_subject(db_session))
    sheet = make_worksheet(db_session, title="Trace the letters")
    lesson = make_lesson(db_session, topic, title="Letters", worksheet_id=sheet.id)
    make_lesson(db_session, topic, title="Words")
    return lesson


def _url(lesson, tail=""):
    return f"/learner/learn/worksheet/{lesson.id}{tail}"


def _completions(db_session):
    from models import WorksheetCompletion

    return db_session.scalars(select(WorksheetCompletion)).all()


def test_the_topic_shows_the_step_between_its_lesson_and_the_next(client, authenticated_learner, step):
    body = assert_success(client.get(f"/learner/learn/topics/{step.topic_id}/lessons")).get_data(as_text=True)

    assert body.count("/learner/learn/worksheet/") == 1
    assert body.index("Letters") < body.index(_url(step)) < body.index("Words")


def test_finishing_the_lesson_offers_its_worksheet(client, authenticated_learner, step):
    page = f"/learner/learn/questions/{step.id}"
    assert f'href="{_url(step)}"' in assert_success(client.get(page)).get_data(as_text=True)


def test_the_step_opens_the_sheet_with_a_print_link_and_mark_done(client, authenticated_learner, step):
    body = assert_success(client.get(_url(step))).get_data(as_text=True)

    assert "Trace the letters" in body
    assert f'href="{_url(step, "/file")}"' in body
    assert f'action="{_url(step, "/complete")}"' in body
    assert f'href="/learner/learn/topics/{step.topic_id}/lessons"' in body


def test_a_markdown_sheet_prints_as_a_pdf(client, authenticated_learner, step):
    response = assert_success(client.get(_url(step, "/file")))

    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF")


def test_a_pdf_sheet_serves_its_file_and_a_missing_one_is_not_found(
    app, client, db_session, authenticated_learner, step, monkeypatch
):
    from tests.support.storage import FakeBucket

    monkeypatch.setitem(app.config, "BUCKET", FakeBucket({"a.pdf": b"%PDF-1.4"}))
    step.worksheet.file_type, step.worksheet.filepath = "pdf", "worksheets/a.pdf"
    db_session.commit()
    assert assert_success(client.get(_url(step, "/file"))).data == b"%PDF-1.4"

    step.worksheet.filepath = "worksheets/gone.pdf"
    db_session.commit()
    assert client.get(_url(step, "/file")).status_code == 404


def test_marking_done_records_it_once_and_awards_xp_once(client, db_session, authenticated_learner, step):
    before = authenticated_learner.xp or 0

    assert_redirects_to(client.post(_url(step, "/complete")), _url(step))
    db_session.expire_all()
    earned = authenticated_learner.xp - before
    client.post(_url(step, "/complete"))
    db_session.expire_all()

    assert earned == 20
    assert authenticated_learner.xp == before + earned
    (done,) = _completions(db_session)
    assert (done.learner_id, done.worksheet_id) == (authenticated_learner.id, step.worksheet_id)
    body = client.get(_url(step)).get_data(as_text=True)
    assert "Completed" in body
    assert "Mark as Done" not in body


def test_the_same_sheet_on_two_lessons_earns_xp_once(client, db_session, authenticated_learner, step):
    other = make_lesson(db_session, step.topic, title="Again", worksheet_id=step.worksheet_id)

    client.post(_url(step, "/complete"))
    client.post(_url(other, "/complete"))
    db_session.expire_all()

    assert authenticated_learner.xp == 20
    assert len(_completions(db_session)) == 1


def test_the_step_is_optional_and_never_moves_lesson_progress(client, db_session, authenticated_learner, step):
    client.post(_url(step, "/complete"))
    db_session.expire_all()

    assert not authenticated_learner.completed_lesson_ids
    assert not authenticated_learner.completed_topic_ids
    assert "0%" in client.get(f"/learner/learn/overview/{step.id}").get_data(as_text=True)


def test_a_waiting_potion_boost_is_kept_for_a_lesson(client, db_session, authenticated_learner, step):
    authenticated_learner.xp_boost_pending = True
    db_session.commit()

    client.post(_url(step, "/complete"))
    db_session.expire_all()

    assert authenticated_learner.xp == 20
    assert authenticated_learner.xp_boost_pending is True


@pytest.mark.parametrize(("method", "tail"), [("get", ""), ("get", "/file"), ("post", "/complete")])
def test_only_a_lesson_with_a_sheet_has_a_step(client, db_session, authenticated_learner, step, method, tail):
    bare = make_lesson(db_session, step.topic, title="Bare")

    assert getattr(client, method)(_url(bare, tail)).status_code == 404
    assert getattr(client, method)(f"/learner/learn/worksheet/999999{tail}").status_code == 404


def test_a_deleted_sheet_takes_the_step_away(client, db_session, authenticated_learner, step):
    # SQLite keeps the dangling id that Postgres' ON DELETE SET NULL would clear.
    db_session.delete(step.worksheet)
    db_session.commit()

    assert client.get(_url(step)).status_code == 404
    body = assert_success(client.get(f"/learner/learn/topics/{step.topic_id}/lessons")).get_data(as_text=True)
    assert "/learner/learn/worksheet/" not in body


@pytest.mark.parametrize(("method", "tail"), [("get", ""), ("get", "/file"), ("post", "/complete")])
def test_other_roles_and_visitors_are_refused(client, db_session, teacher, step, method, tail):
    assert getattr(client, method)(_url(step, tail)).status_code in (302, 401, 403)
    login_as(client, teacher)
    assert_denied(getattr(client, method)(_url(step, tail)))
    assert _completions(db_session) == []


def test_a_learner_still_onboarding_is_sent_there_first(client, db_session, school, step):
    login_as(client, make_learner(db_session, school, completed_survey=False))

    assert client.post(_url(step, "/complete")).status_code in (302, 403)
    assert _completions(db_session) == []


def test_the_teacher_sees_it_on_the_learner_page(client, db_session, pair, step):
    from models import WorksheetCompletion

    page = f"/teacher/learners/{pair['learner'].id}"
    assert "Trace the letters" not in client.get(page).get_data(as_text=True).split('id="pathWorksheets"')[1].split("</section>")[0]

    db_session.add(WorksheetCompletion(learner_id=pair["learner"].id, worksheet_id=step.worksheet_id))
    db_session.commit()

    assert "Trace the letters" in client.get(page).get_data(as_text=True).split('id="pathWorksheets"')[1].split("</section>")[0]
