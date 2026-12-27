"""End-of-year certificates: a teacher issues and revokes them, the holder opens their own,
and anyone with the code can check one without learning more than they must."""

from __future__ import annotations

import pytest

from tests.support.auth import login_as
from tests.support.factories import (
    make_certificate,
    make_learner,
    make_school,
    make_teacher,
    make_volunteer,
)

pytestmark = pytest.mark.web


def _certificates():
    from extensions import db
    from models import Certificate

    db.session.expire_all()
    return db.session.scalars(db.select(Certificate).order_by(Certificate.id)).all()


@pytest.fixture
def year():
    from helpers.certificates import school_years

    return school_years()[0]


@pytest.fixture
def roster(db_session, authenticated_teacher, teacher, school):
    """The signed-in teacher's own volunteer and learner."""
    return {
        "volunteer": make_volunteer(db_session, school, teacher, name="Nikos Papadopoulos"),
        "learner": make_learner(db_session, school, teacher, username="secret-login", name="Amina Hassan"),
    }


@pytest.fixture
def stranger(db_session, school):
    """A learner at the same school, on another teacher's roster."""
    colleague = make_teacher(db_session, school)
    return make_learner(db_session, school, colleague, name="Not Yours")


# ── issuing ──────────────────────────────────────────────────────────────────


def test_a_teacher_issues_to_several_people_at_once(client, roster, year):
    ids = [person.id for person in roster.values()]

    response = client.post("/teacher/certificates", data={"people": ids, "school_year": year})

    assert response.status_code == 302
    certificates = _certificates()
    assert {(c.holder_id, c.role, c.name, c.school_name, c.school_year) for c in certificates} == {
        (roster["volunteer"].id, "volunteer", "Nikos Papadopoulos", "Test School", year),
        (roster["learner"].id, "learner", "Amina Hassan", "Test School", year),
    }
    assert len({c.code for c in certificates}) == 2


def test_issuing_twice_keeps_the_first_certificate(client, roster, year):
    for _ in range(2):
        client.post("/teacher/certificates", data={"people": roster["learner"].id, "school_year": year})

    [certificate] = _certificates()
    assert certificate.revoked_at is None


def test_a_certificate_issued_at_the_same_moment_is_not_an_error(client, db_session, roster, year, monkeypatch):
    """Two submits race: the second finds nothing, then hits the unique index."""
    from helpers.teacher_ops import _certificates as ops

    real, calls = ops._valid_holder_ids, []

    def stale_once(holder_ids, school_year):
        calls.append(1)
        if len(calls) == 1:
            make_certificate(db_session, roster["learner"], school_year=school_year)
            return set()
        return real(holder_ids, school_year)

    monkeypatch.setattr(ops, "_valid_holder_ids", stale_once)
    ids = [person.id for person in roster.values()]

    assert client.post("/teacher/certificates", data={"people": ids, "school_year": year}).status_code == 302
    assert sorted(c.holder_id for c in _certificates()) == sorted(ids)


def test_someone_on_another_roster_gets_nothing_and_neither_does_the_batch(client, roster, stranger, year):
    response = client.post(
        "/teacher/certificates", data={"people": [roster["learner"].id, stranger.id], "school_year": year}
    )

    assert response.status_code == 404
    assert _certificates() == []


@pytest.mark.parametrize("data", [{}, {"school_year": 1999}, {"school_year": "soon"}])
def test_a_request_without_people_or_a_real_year_issues_nothing(client, roster, data):
    if data:
        data = {**data, "people": roster["learner"].id}

    assert client.post("/teacher/certificates", data=data).status_code == 302
    assert _certificates() == []


@pytest.mark.parametrize("change", [{"name": None}, {"name": "  "}, {"school_id": None}])
def test_nobody_gets_a_certificate_without_a_name_and_a_school(client, db_session, roster, year, change):
    for field, value in change.items():
        setattr(roster["learner"], field, value)
    db_session.commit()

    client.post("/teacher/certificates", data={"people": roster["learner"].id, "school_year": year})

    assert _certificates() == []
    page = client.get("/teacher/certificates")
    assert page.status_code == 200
    assert f'name="people" value="{roster["learner"].id}"' not in page.get_data(as_text=True)


def test_the_teacher_page_lists_only_their_own_roster(client, roster, stranger):
    page = client.get("/teacher/certificates").get_data(as_text=True)

    assert "Amina Hassan" in page and "Nikos Papadopoulos" in page
    assert "Not Yours" not in page


def test_the_teacher_page_renders_with_an_empty_roster_and_an_odd_year(client, authenticated_teacher):
    assert client.get("/teacher/certificates?school_year=abc").status_code == 200


# ── revoking ─────────────────────────────────────────────────────────────────


def test_a_revoked_certificate_can_be_replaced_and_its_code_stays_revoked(client, db_session, roster, year):
    first = make_certificate(db_session, roster["learner"], school_year=year)

    assert client.post(f"/teacher/certificates/{first.id}/revoke").status_code == 302
    client.post("/teacher/certificates", data={"people": roster["learner"].id, "school_year": year})

    old, new = _certificates()
    assert old.revoked_at is not None and new.revoked_at is None
    assert old.code != new.code


def test_revoking_twice_keeps_the_first_date(client, db_session, roster):
    certificate = make_certificate(db_session, roster["learner"])
    client.post(f"/teacher/certificates/{certificate.id}/revoke")
    [before] = [c.revoked_at for c in _certificates()]

    client.post(f"/teacher/certificates/{certificate.id}/revoke")

    assert [c.revoked_at for c in _certificates()] == [before]


def test_a_teacher_cannot_open_or_revoke_another_rosters_certificate(client, db_session, roster, stranger):
    certificate = make_certificate(db_session, stranger)

    assert client.get(f"/teacher/certificates/{certificate.id}").status_code == 403
    assert client.post(f"/teacher/certificates/{certificate.id}/revoke").status_code == 403
    assert _certificates()[0].revoked_at is None


# ── the certificate itself ───────────────────────────────────────────────────


def test_a_teacher_opens_a_certificate_with_its_code_and_address(client, db_session, roster):
    certificate = make_certificate(db_session, roster["learner"], code="CDFGHJKMNPQR")

    page = client.get(f"/teacher/certificates/{certificate.id}").get_data(as_text=True)

    assert "Amina Hassan" in page and "Test School" in page and "2025–2026" in page
    assert "http://localhost/verify/CDFG-HJKM-NPQR" in page


# ── printing the whole roster ────────────────────────────────────────────────


def test_print_all_has_a_sheet_for_each_valid_certificate_of_the_year(client, db_session, roster, stranger, school, teacher, year):
    revoked = make_learner(db_session, school, teacher, name="Revoked Person")
    make_learner(db_session, school, teacher, name="Never Issued")
    make_certificate(db_session, roster["learner"], school_year=year, code="CDFGHJKMNPQR")
    make_certificate(db_session, roster["volunteer"], school_year=year, code="CDFGHJKMNPQT")
    make_certificate(db_session, roster["learner"], school_year=year - 1, code="CDFGHJKMNPQV")
    make_certificate(db_session, revoked, school_year=year, revoked=True)
    make_certificate(db_session, stranger, school_year=year)

    page = client.get(f"/teacher/certificates/print?school_year={year}").get_data(as_text=True)

    assert page.count("<article") == 2
    # The order of the list: volunteers, then learners.
    assert page.index("Nikos Papadopoulos") < page.index("Amina Hassan")
    assert "http://localhost/verify/CDFG-HJKM-NPQR" in page and "http://localhost/verify/CDFG-HJKM-NPQT" in page
    for absent in ("CDFG-HJKM-NPQV", "Revoked Person", "Never Issued", "Not Yours"):
        assert absent not in page


def test_print_all_prints_the_replacement_of_a_revoked_certificate(client, db_session, roster, year):
    make_certificate(db_session, roster["learner"], school_year=year, code="CDFGHJKMNPQR", revoked=True)
    make_certificate(db_session, roster["learner"], school_year=year, code="CDFGHJKMNPQT")

    page = client.get(f"/teacher/certificates/print?school_year={year}").get_data(as_text=True)

    assert "CDFG-HJKM-NPQT" in page and "CDFG-HJKM-NPQR" not in page


def test_print_all_is_offered_only_when_there_is_something_to_print(client, db_session, roster, year):
    link = f"/teacher/certificates/print?school_year={year}"
    certificate = make_certificate(db_session, roster["learner"], school_year=year, revoked=True)

    assert link not in client.get(f"/teacher/certificates?school_year={year}").get_data(as_text=True)
    response = client.get(link)
    assert response.status_code == 302
    assert response.location.endswith(f"/teacher/certificates?school_year={year}")

    certificate.revoked_at = None
    db_session.commit()
    assert link in client.get(f"/teacher/certificates?school_year={year}").get_data(as_text=True)


@pytest.mark.parametrize("role", ["learner", "volunteer"])
def test_a_holder_opens_their_own_certificate_from_their_dashboard(client, db_session, school, role):
    make = {"learner": make_learner, "volunteer": make_volunteer}[role]
    holder, other = make(db_session, school), make(db_session, school)
    mine, theirs = make_certificate(db_session, holder), make_certificate(db_session, other)
    revoked = make_certificate(db_session, holder, school_year=2024, revoked=True)
    login_as(client, holder)

    dashboard = client.get(f"/{role}/").get_data(as_text=True)

    assert f"/{role}/certificates/{mine.id}" in dashboard
    assert f"/{role}/certificates/{revoked.id}" not in dashboard
    assert client.get(f"/{role}/certificates/{mine.id}").status_code == 200
    assert client.get(f"/{role}/certificates/{theirs.id}").status_code == 404
    assert client.get(f"/{role}/certificates/{revoked.id}").status_code == 404


def test_the_certificate_keeps_the_name_and_school_it_was_issued_with(client, db_session, authenticated_learner, learner, school):
    certificate = make_certificate(db_session, learner)
    learner.name, school.name = "Someone Else", "Renamed School"
    db_session.commit()

    page = client.get(f"/learner/certificates/{certificate.id}").get_data(as_text=True)

    assert "Test Learner" in page and "Test School" in page
    assert "Renamed School" not in page


# ── the public check ─────────────────────────────────────────────────────────


@pytest.fixture
def public_certificate(db_session):
    school = make_school(db_session, name="Harbour School")
    holder = make_learner(db_session, school, username="amina-login", name="Amina Noor Hassan")
    return make_certificate(db_session, holder, code="CDFGHJKMNPQR", school_name="Harbour School")


@pytest.mark.parametrize("url", [
    "/verify/CDFG-HJKM-NPQR", "/verify/cdfghjkmnpqr", "/verify?code=cdfg+hjkm+npqr",
])
def test_anyone_can_check_a_code_however_it_is_typed(client, public_certificate, url):
    response = client.get(url)
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'data-result="valid"' in page
    assert "Amina H." in page and "Harbour School" in page and "2025–2026" in page


def test_the_public_page_gives_away_nothing_else(client, public_certificate):
    page = client.get("/verify/CDFGHJKMNPQR").get_data(as_text=True)

    for private in ("Hassan", "Noor", "amina-login"):
        assert private not in page


def test_a_revoked_certificate_says_so(client, db_session, public_certificate):
    from helpers.utils import utcnow_naive

    public_certificate.revoked_at = utcnow_naive()
    db_session.commit()

    page = client.get("/verify/CDFGHJKMNPQR").get_data(as_text=True)

    assert 'data-result="revoked"' in page and 'data-result="valid"' not in page


def test_a_code_still_checks_out_after_the_holder_is_deleted(client, public_certificate):
    from helpers import roster_ops

    roster_ops.delete_user(public_certificate.holder)

    response = client.get("/verify/CDFGHJKMNPQR")
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'data-result="valid"' in page
    assert "Amina H." in page and "Harbour School" in page


def test_no_teacher_opens_a_deleted_persons_certificate(client, db_session, roster):
    from helpers import roster_ops

    certificate = make_certificate(db_session, roster["learner"])
    certificate_id = certificate.id
    roster_ops.delete_user(roster["learner"])

    assert client.get(f"/teacher/certificates/{certificate_id}").status_code == 403
    assert client.post(f"/teacher/certificates/{certificate_id}/revoke").status_code == 403
    assert client.get("/teacher/certificates").status_code == 200


def test_settings_says_what_stays_only_to_someone_with_a_certificate(client, db_session, authenticated_learner, learner):
    note = "first name and last initial"

    assert note not in client.get("/settings").get_data(as_text=True)
    make_certificate(db_session, learner)
    assert note in client.get("/settings").get_data(as_text=True)


@pytest.mark.parametrize("url", ["/verify/CDFG-HJKM-NPQT", "/verify/x", "/verify/%00", "/verify?code=%3Cscript%3Ealert(1)%3C/script%3E"])
def test_an_unknown_code_is_plainly_not_found(client, public_certificate, url):
    response = client.get(url)
    page = response.get_data(as_text=True)

    assert response.status_code == 404
    assert 'data-result="not_found"' in page
    assert "<script>alert(1)" not in page


def test_the_empty_form_is_an_ordinary_page(client, db_session):
    response = client.get("/verify")

    assert response.status_code == 200
    assert "data-result" not in response.get_data(as_text=True)


@pytest.mark.parametrize("url", ["/verify", "/verify/CDFGHJKMNPQR", "/verify/unknown"])
def test_no_check_is_indexed_or_cached(client, public_certificate, url):
    headers = client.get(url).headers

    assert headers["X-Robots-Tag"] == "noindex"
    assert headers["Cache-Control"] == "no-store"
    # The code is in the address, so no other page or site is told it.
    assert headers["Referrer-Policy"] == "strict-origin"


def test_analytics_never_receive_a_code(client, public_certificate, monkeypatch):
    from routes.base import _certificates

    events = []
    monkeypatch.setattr(_certificates, "capture_event", lambda *args: events.append(args))

    client.get("/verify/CDFGHJKMNPQR")
    client.get("/verify/CDFGHJKMNPQT")

    # `path` replaces the request path that every event carries by default.
    assert events == [
        (None, "certificate_checked", {"result": "valid", "path": "/verify"}),
        (None, "certificate_checked", {"result": "not_found", "path": "/verify"}),
    ]


def test_guessing_codes_is_throttled(client, db_session, rate_limits_on):
    statuses = [client.get("/verify/CDFGHJKMNPQT").status_code for _ in range(21)]

    assert statuses[0] == 404
    assert statuses[-1] == 429
