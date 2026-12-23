"""Public pages keep their non-critical reads in a short per-process cache.

Every query is a round trip to Neon in production, and the landing, About,
Donations and school pages mostly show programme numbers that nobody needs to
the second. These tests pin down what is cached, for how long, and which
writes refresh it straight away.
"""

import re

import pytest
from sqlalchemy import event

from tests.support.assertions import assert_success
from tests.support.factories import (
    make_learner,
    make_school,
    make_site_content,
    make_teacher,
    make_team_member,
)

pytestmark = pytest.mark.web


def _queries_during(client, url):
    from extensions import db

    seen = []

    @event.listens_for(db.engine, "before_cursor_execute")
    def before(conn, cursor, statement, params, context, executemany):
        seen.append(statement)

    try:
        response = client.get(url)
    finally:
        event.remove(db.engine, "before_cursor_execute", before)
    return response, seen


@pytest.fixture
def clock(monkeypatch):
    """Wall-clock time the cache reads, moved forward by the test."""
    from helpers import cache

    now = [1_000_000.0]
    monkeypatch.setattr(cache, "_now", lambda: now[0])
    return now


def test_programme_stats_are_counted_in_a_single_query(app, db_session):
    from extensions import db
    from helpers import cache
    from helpers.programme_stats import programme_stats

    school = make_school(db_session)
    make_learner(db_session, school, make_teacher(db_session, school))
    db_session.commit()
    school_id = school.id
    cache.clear()

    seen = []

    @event.listens_for(db.engine, "before_cursor_execute")
    def before(conn, cursor, statement, params, context, executemany):
        seen.append(statement)

    try:
        stats = programme_stats()
        school_stats = programme_stats(school_id)
    finally:
        event.remove(db.engine, "before_cursor_execute", before)

    assert stats["learners"] == 1 and stats["schools"] == 1
    assert school_stats["learners"] == 1 and school_stats["schools"] == 1
    assert len(seen) == 2, seen


@pytest.mark.parametrize("url", ["/", "/about", "/donations"])
def test_a_second_visit_reads_the_programme_numbers_from_the_cache(client, db_session, clock, url):
    assert_success(client.get(url))

    response, seen = _queries_during(client, url)

    assert_success(response)
    assert not [s for s in seen if "count(*)" in s.lower()], seen


def test_the_programme_numbers_refresh_once_the_cache_expires(client, db_session, clock):
    from helpers.programme_stats import PROGRAMME_STATS_TTL

    for _ in range(2):
        make_school(db_session)
    db_session.commit()
    assert re.search(r'data-stat="partner_schools"[^>]*data-counter="2"', client.get("/").get_data(as_text=True))

    make_school(db_session)
    db_session.commit()
    clock[0] += PROGRAMME_STATS_TTL - 1
    assert re.search(r'data-stat="partner_schools"[^>]*data-counter="2"', client.get("/").get_data(as_text=True))

    clock[0] += 2
    assert re.search(r'data-stat="partner_schools"[^>]*data-counter="3"', client.get("/").get_data(as_text=True))


def test_each_school_page_caches_its_own_numbers(client, db_session, clock):
    from tests.support.html import parse

    one = make_school(db_session, name="One Learner School")
    make_learner(db_session, one, make_teacher(db_session, one))
    two = make_school(db_session, name="Two Learner School")
    two_teacher = make_teacher(db_session, two)
    for _ in range(2):
        make_learner(db_session, two, two_teacher)
    db_session.commit()

    def learners_on(url):
        page = parse(assert_success(client.get(url)).get_data(as_text=True))
        return [el.all_text for el in page.find_all() if el.attrs.get("data-stat") == "learners"]

    assert_success(client.get("/"))  # the programme-wide numbers go in the cache first
    assert learners_on(f"/schools/{one.id}") == ["1"]
    assert learners_on(f"/schools/{two.id}") == ["2"]
    assert learners_on(f"/schools/{one.id}") == ["1"]


def test_editing_a_team_member_shows_on_about_straight_away(client, db_session, authenticated_admin, clock):
    member = make_team_member(db_session, name="Original Name")
    db_session.commit()
    assert "Original Name" in client.get("/about").get_data(as_text=True)

    client.post(f"/admin/team/edit/{member.id}", data={"name": "Renamed Person", "job": "Lead"})

    about = client.get("/about").get_data(as_text=True)
    assert "Renamed Person" in about
    assert "Original Name" not in about


def test_adding_and_removing_a_team_member_shows_on_about_straight_away(client, db_session, authenticated_admin, clock):
    assert "Brand New Person" not in client.get("/about").get_data(as_text=True)

    client.post("/admin/team/new", data={"name": "Brand New Person", "job": "Helper"})
    assert "Brand New Person" in client.get("/about").get_data(as_text=True)

    from extensions import db
    from models import TeamMember

    member_id = db.session.scalar(db.select(TeamMember.id).filter_by(name="Brand New Person"))
    client.post(f"/admin/team/delete/{member_id}")
    assert "Brand New Person" not in client.get("/about").get_data(as_text=True)


def test_saving_site_copy_shows_on_about_straight_away(client, db_session, authenticated_admin, clock):
    make_site_content(db_session, key="about_mission", value="Old mission words")
    db_session.commit()
    assert_success(client.get("/about"))

    client.post("/admin/settings", data={"about_mission": "Fresh mission words"})

    from helpers.public_content import about_content

    assert about_content()["site_content"]["about_mission"] == "Fresh mission words"


def test_the_about_page_content_is_plain_data_not_database_rows(app, db_session, clock):
    """A cached ORM row would outlive the session that loaded it and fail on first lazy load."""
    from helpers.public_content import about_content

    make_team_member(db_session, name="Someone")
    db_session.commit()

    content = about_content()

    assert content["team_members"][0]["name"] == "Someone"
    assert all(isinstance(member, dict) for member in content["team_members"])


def test_self_hosted_fonts_are_cached_for_good_but_other_static_files_revalidate(client):
    font = client.get("/static/fonts/nunito-latin.woff2")
    art = client.get("/static/svg/star.svg")

    assert font.headers["Cache-Control"] == "public, max-age=31536000, immutable"
    assert "immutable" not in art.headers["Cache-Control"]
