"""Roster pages must not scale their query count with roster size.

Dev is SQLite on the same machine, where a stray query per person is invisible;
prod is Neon over the network, where it is a round trip each. These budgets are
deliberately loose — they catch a new N+1, not a query or two of drift.

The measured request runs in an application context of its own, as a real
request does: the fixtures built every person in the test's own session, and a
request sharing it finds each lazily loaded row already in memory, so an N+1
never reaches the database here though it does in production.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event

pytestmark = pytest.mark.web

N_VOLUNTEERS = 20
N_LEARNERS = 40


@pytest.fixture
def loaded_roster(db_session, school):
    from tests.support.factories import (
        make_attendance,
        make_learner,
        make_lesson,
        make_subject,
        make_teacher,
        make_topic,
        make_volunteer,
        make_worksheet,
    )

    teacher = make_teacher(db_session, school)
    subject = make_subject(db_session, name="English Grammar")
    topics = [make_topic(db_session, subject, title=f"Topic {i}", level=i) for i in range(1, 5)]
    for topic in topics:
        for j in range(4):
            make_lesson(db_session, topic, title=f"Lesson {topic.id}-{j}")
    for i in range(20):
        make_worksheet(db_session, title=f"Worksheet {i}", subject="English Grammar")

    volunteers = [
        make_volunteer(db_session, school, teacher, name=f"Vol {i}", match_capacity=3)
        for i in range(N_VOLUNTEERS)
    ]
    learners = [
        make_learner(
            db_session, school, teacher, name=f"Learner {i}",
            is_matched=True, volunteer_id=volunteers[i % N_VOLUNTEERS].id,
            completed_topic_ids=[topics[0].id], completed_lesson_ids=[1, 2, 3],
        )
        for i in range(N_LEARNERS)
    ]
    # Two sessions per pair on different days, each side's own record — what
    # the attendance sheet writes — so the history pages have a full page.
    for days_ago in (0, 7):
        day = datetime.now(UTC) - timedelta(days=days_ago)
        for volunteer in volunteers:
            make_attendance(db_session, teacher, volunteer, date=day)
        for learner in learners:
            volunteer = volunteers[learners.index(learner) % N_VOLUNTEERS]
            make_attendance(db_session, teacher, learner, partner=volunteer, date=day)
    db_session.commit()
    return teacher


def _count_queries(client, url):
    from extensions import db

    seen = []

    @event.listens_for(db.engine, "before_cursor_execute")
    def before(conn, cursor, statement, params, context, executemany):
        seen.append(statement)

    try:
        with client.application.app_context():
            response = client.get(url)
    finally:
        event.remove(db.engine, "before_cursor_execute", before)
    return response, len(seen)


@pytest.mark.parametrize("url, budget", [
    ("/teacher/people", 10),
    ("/teacher/", 20),
    ("/teacher/worksheets", 20),
    ("/teacher/worksheets/assign", 20),
    ("/teacher/worksheets/{worksheet_id}", 20),
    ("/teacher/attendance", 10),
    ("/teacher/attendance/history", 15),
])
def test_roster_pages_stay_within_their_query_budget(client, loaded_roster, url, budget):
    from extensions import db
    from models import Worksheet
    from tests.support.auth import login_as

    login_as(client, loaded_roster)
    url = url.format(worksheet_id=db.session.scalars(db.select(Worksheet.id)).first())
    client.get(url)  # warm per-process caches, which are not what is measured

    response, queries = _count_queries(client, url)

    assert response.status_code == 200
    assert queries <= budget, (
        f"{url} issued {queries} queries for {N_LEARNERS} learners and "
        f"{N_VOLUNTEERS} volunteers (budget {budget}) — likely a new N+1"
    )


@pytest.mark.parametrize("url, budget", [
    ("/school/attendance", 12),
])
def test_school_admin_pages_stay_within_their_query_budget(client, db_session, loaded_roster, url, budget):
    from tests.support.auth import login_as
    from tests.support.factories import make_school_admin

    login_as(client, make_school_admin(db_session, loaded_roster.school))
    client.get(url)

    response, queries = _count_queries(client, url)

    assert response.status_code == 200
    assert queries <= budget, f"{url} issued {queries} queries (budget {budget}) — likely a new N+1"


def test_the_admin_user_list_stays_within_its_query_budget(client, db_session, loaded_roster):
    from tests.support.auth import login_as
    from tests.support.factories import make_admin

    login_as(client, make_admin(db_session))
    client.get("/admin/users")

    response, queries = _count_queries(client, "/admin/users")

    assert response.status_code == 200
    # One page of 25 mixed users: a query per subclass is fine, a query per row is not.
    assert queries <= 12, f"/admin/users issued {queries} queries — likely a new N+1"
