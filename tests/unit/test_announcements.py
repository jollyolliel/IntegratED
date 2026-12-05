"""Announcement lifecycle and targeting: draft → scheduled → live → retired, who sees what.

Only the newest live announcement a user has not dismissed shows (ADR 0003). The order is the
order announcements went live, not the order they were written, so a draft published late still
reaches the people who dismissed a newer one.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from werkzeug.datastructures import MultiDict

from helpers.utils import utcnow_naive
from tests.support.factories import (
    make_admin,
    make_feature_announcement,
    make_learner,
    make_school,
    make_teacher,
)

pytestmark = pytest.mark.unit


@pytest.fixture
def learner(db_session):
    school = make_school(db_session)
    return make_learner(db_session, school, make_teacher(db_session, school))


def _form(**overrides):
    fields = {
        "title": "Brand new garden",
        "body": "Plants grow when you finish a lesson.",
        "layout": "text_only",
        "roles": ["learner"],
        "when": "now",
    }
    fields.update(overrides)
    return MultiDict([(key, item) for key, value in fields.items()
                      for item in (value if isinstance(value, list) else [value])])


# ── who sees it ──────────────────────────────────────────────────────────────


def test_a_draft_is_never_shown(db_session, learner):
    from helpers.announcements import get_pending_announcement

    make_feature_announcement(db_session, roles=["learner"], live=False)

    assert get_pending_announcement(learner) is None


def test_a_scheduled_announcement_waits_for_its_time(db_session, learner):
    from helpers.announcements import get_pending_announcement

    make_feature_announcement(db_session, roles=["learner"], live=False,
                              publish_at=utcnow_naive() + timedelta(hours=1))

    assert get_pending_announcement(learner) is None


def test_a_scheduled_announcement_goes_live_once_its_time_has_passed(db_session, learner):
    from helpers.announcements import get_pending_announcement

    due = make_feature_announcement(db_session, roles=["learner"], live=False,
                                    publish_at=utcnow_naive() - timedelta(minutes=1))

    pending = get_pending_announcement(learner)

    assert pending is not None and pending.id == due.id
    assert due.live_seq is not None


def test_a_retired_announcement_is_not_shown(db_session, learner):
    from helpers.announcements import get_pending_announcement

    make_feature_announcement(db_session, roles=["learner"], retired_at=utcnow_naive())

    assert get_pending_announcement(learner) is None


def test_retiring_the_newest_lets_an_older_unseen_one_show(db_session, learner):
    from helpers.announcements import get_pending_announcement

    older = make_feature_announcement(db_session, roles=["learner"])
    make_feature_announcement(db_session, roles=["learner"], retired_at=utcnow_naive())

    pending = get_pending_announcement(learner)
    assert pending is not None and pending.id == older.id


def test_an_announcement_for_one_school_skips_other_schools(db_session, learner):
    from helpers.announcements import get_pending_announcement

    elsewhere = make_school(db_session)
    make_feature_announcement(db_session, roles=["learner"], school_ids=[elsewhere.id])

    assert get_pending_announcement(learner) is None


def test_an_announcement_for_the_users_school_is_shown(db_session, learner):
    from helpers.announcements import get_pending_announcement

    mine = make_feature_announcement(db_session, roles=["learner"], school_ids=[learner.school_id])

    pending = get_pending_announcement(learner)
    assert pending is not None and pending.id == mine.id


def test_a_school_targeted_announcement_skips_users_with_no_school(db_session):
    from helpers.announcements import get_pending_announcement

    admin = make_admin(db_session)
    school = make_school(db_session)
    make_feature_announcement(db_session, roles=["administrator"], school_ids=[school.id])

    assert get_pending_announcement(admin) is None


def test_a_draft_published_late_still_reaches_people_who_dismissed_a_newer_one(db_session, learner):
    """Order is go-live order: the draft was written first but went live second."""
    from helpers.announcements import get_pending_announcement, go_live

    draft = make_feature_announcement(db_session, roles=["learner"], live=False)
    newer = make_feature_announcement(db_session, roles=["learner"])
    learner.last_seen_announcement_id = newer.live_seq
    db_session.commit()

    go_live(draft)

    pending = get_pending_announcement(learner)
    assert pending is not None and pending.id == draft.id


def test_go_live_never_reuses_a_mark_a_user_already_holds(db_session, learner):
    """A mark can point past every surviving row (an announcement deleted before this system)."""
    from helpers.announcements import go_live

    learner.last_seen_announcement_id = 40
    db_session.commit()
    announcement = make_feature_announcement(db_session, roles=["learner"], live=False)

    go_live(announcement)

    assert announcement.live_seq == 41


def test_go_live_keeps_the_place_an_announcement_already_has(db_session):
    from helpers.announcements import go_live

    announcement = make_feature_announcement(db_session)
    before = announcement.live_seq

    go_live(announcement)

    assert announcement.live_seq == before


# ── status ───────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("overrides", "status"),
    [
        ({"live": False}, "draft"),
        ({"live": False, "publish_at_offset": timedelta(days=1)}, "scheduled"),
        ({}, "live"),
        ({"retired": True}, "retired"),
    ],
)
def test_each_announcement_reports_its_status(db_session, overrides, status):
    fields = {"live": overrides.get("live", True)}
    if "publish_at_offset" in overrides:
        fields["publish_at"] = utcnow_naive() + overrides["publish_at_offset"]
    if overrides.get("retired"):
        fields["retired_at"] = utcnow_naive()

    announcement = make_feature_announcement(db_session, **fields)

    assert announcement.status == status


# ── reading the admin form ───────────────────────────────────────────────────


def test_a_complete_form_reads_into_content(db_session):
    from helpers.announcements import read_announcement_form

    school = make_school(db_session)
    result = read_announcement_form(_form(
        badge="New", layout="text_image_top", image_url="https://example.com/garden.png",
        cta_label="Try it", cta_url="/learner/garden", secondary_label="Later",
        roles=["learner", "teacher"], school_ids=[str(school.id)],
    ))

    assert result.errors == []
    assert result.content == {
        "title": "Brand new garden",
        "body": "Plants grow when you finish a lesson.",
        "body_html": "Plants grow when you finish a lesson.",
        "badge": "New",
        "layout": "text_image_top",
        "image_url": "https://example.com/garden.png",
        "cta_label": "Try it",
        "cta_url": "/learner/garden",
        "secondary_label": "Later",
        "roles": ["learner", "teacher"],
        "school_ids": [school.id],
    }


def test_optional_fields_are_left_out_when_blank(db_session):
    from helpers.announcements import read_announcement_form

    result = read_announcement_form(_form(badge="  ", cta_label="", cta_url=""))

    assert result.errors == []
    assert "badge" not in result.content
    assert "cta_label" not in result.content
    assert result.content["school_ids"] == []


@pytest.mark.parametrize(
    ("overrides", "error_fragment"),
    [
        ({"title": ""}, "title"),
        ({"body": "  "}, "message"),
        ({"layout": "carousel"}, "layout"),
        ({"roles": []}, "who"),
        ({"roles": ["learner", "superuser"]}, "who"),
        ({"layout": "text_image_side"}, "image"),
        ({"image_url": "javascript:alert(1)", "layout": "text_image_top"}, "image"),
        ({"cta_label": "Try it"}, "button"),
        ({"cta_url": "/learner/garden"}, "button"),
        ({"cta_label": "Go", "cta_url": "javascript:alert(1)"}, "link"),
        ({"cta_label": "Go", "cta_url": "//evil.example"}, "link"),
        ({"school_ids": ["999999"]}, "school"),
        ({"school_ids": ["abc"]}, "school"),
        ({"title": "x" * 121}, "title"),
    ],
)
def test_an_invalid_form_names_what_is_wrong(db_session, overrides, error_fragment):
    from helpers.announcements import read_announcement_form

    result = read_announcement_form(_form(**overrides))

    assert any(error_fragment in error.lower() for error in result.errors), result.errors


def test_scheduling_reads_the_time_as_athens_time(db_session):
    from helpers.announcements import read_announcement_form

    # 1 July: Athens is on summer time, UTC+3.
    result = read_announcement_form(_form(when="later", publish_date="2031-07-01", publish_time="09:30"))

    assert result.errors == []
    assert result.when == "later"
    assert result.publish_at is not None
    assert result.publish_at.isoformat() == "2031-07-01T06:30:00"


@pytest.mark.parametrize(("day", "time"), [("", ""), ("2031-07-01", ""), ("tomorrow", "09:00"), ("2031-13-01", "09:00")])
def test_scheduling_needs_a_real_time(db_session, day, time):
    from helpers.announcements import read_announcement_form

    result = read_announcement_form(_form(when="later", publish_date=day, publish_time=time))

    assert any("time" in error.lower() for error in result.errors), result.errors


def test_an_unknown_publish_choice_is_an_error(db_session):
    from helpers.announcements import read_announcement_form

    result = read_announcement_form(_form(when="yesterday"))

    assert result.errors


def test_go_live_retries_when_another_request_took_the_same_place(db_session, monkeypatch):
    """Two dashboards loading as a schedule falls due both reach for the next place."""
    from helpers import announcements

    taken = make_feature_announcement(db_session)
    waiting = make_feature_announcement(db_session, live=False)
    real_next = announcements.next_live_seq
    answers = iter([taken.live_seq])
    monkeypatch.setattr(announcements, "next_live_seq", lambda: next(answers, None) or real_next())

    announcements.go_live(waiting)

    assert waiting.live_seq == taken.live_seq + 1


# ── formatted message (the visual editor) ────────────────────────────────────


def test_a_formatted_message_keeps_its_formatting(db_session):
    from helpers.announcements import read_announcement_form

    html = '<p>Plants <strong>grow</strong> <em>fast</em>.</p><ul><li>Water</li></ul><a href="/learner/">Go</a>'
    result = read_announcement_form(_form(body="", body_html=html))

    assert result.errors == []
    assert result.content["body_html"] == html.replace('href="/learner/"', 'href="/learner/" rel="noopener noreferrer"')
    assert result.content["body"] == "Plants grow fast.WaterGo"


@pytest.mark.parametrize(
    ("html", "must_not_contain"),
    [
        ("<p>Hi<script>alert(1)</script></p>", "script"),
        ('<p onclick="alert(1)">Hi</p>', "onclick"),
        ('<a href="javascript:alert(1)">Hi</a>', "javascript"),
        ('<a href="//evil.example">Hi</a>', "evil"),
        ('<a href="http://plain.example">Hi</a>', "plain.example"),
        ('<p style="color:red">Hi</p>', "style"),
        ('<img src="x" onerror="alert(1)">Hi', "img"),
    ],
)
def test_a_formatted_message_is_cleaned(db_session, html, must_not_contain):
    from helpers.announcements import read_announcement_form

    result = read_announcement_form(_form(body="", body_html=html))

    assert must_not_contain not in result.content["body_html"]
    assert "Hi" in result.content["body_html"]


def test_a_formatted_message_with_no_words_is_empty(db_session):
    from helpers.announcements import read_announcement_form

    result = read_announcement_form(_form(body="", body_html="<p><br></p>"))

    assert any("message" in error.lower() for error in result.errors), result.errors


def test_a_long_formatted_message_is_measured_by_its_words(db_session):
    from helpers.announcements import read_announcement_form

    result = read_announcement_form(_form(body="", body_html="<p><strong>" + "x" * 601 + "</strong></p>"))

    assert any("message" in error.lower() for error in result.errors), result.errors


def test_a_plain_message_becomes_safe_html_with_its_line_breaks(db_session):
    from helpers.announcements import read_announcement_form

    result = read_announcement_form(_form(body="Line <one>\nLine two"))

    assert result.content["body"] == "Line <one>\nLine two"
    assert result.content["body_html"] == "Line &lt;one&gt;<br>Line two"


def test_the_popup_body_renders_formatting_and_escapes_old_plain_text():
    from helpers.announcements import announcement_body

    assert str(announcement_body({"body": "a < b"})) == "a &lt; b"
    assert str(announcement_body({"body_html": "<strong>Hi</strong><script>x</script>"})) == "<strong>Hi</strong>"
    assert str(announcement_body({})) == ""
