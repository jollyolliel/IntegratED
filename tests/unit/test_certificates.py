"""Certificate codes, the school year, and how much of a name the public page may show."""

from datetime import date

import pytest

pytestmark = pytest.mark.unit


def test_a_code_has_no_character_that_can_be_mistaken_for_another():
    from helpers.certificates import new_code
    from models import CERTIFICATE_CODE_LENGTH

    codes = {new_code() for _ in range(200)}

    assert len(codes) == 200
    assert all(len(code) == CERTIFICATE_CODE_LENGTH for code in codes)
    assert not set("".join(codes)) & set("0O1IL2Z5S8BUAE")


@pytest.mark.parametrize("typed", ["CDFG-HJKM-NPQR", "cdfghjkmnpqr", " cdfg hjkm npqr ", "CDFG–HJKM–NPQR", "cdfg_hjkm.npqr"])
def test_a_typed_code_matches_whatever_its_case_dashes_or_spaces(typed):
    from helpers.certificates import normalize_code

    assert normalize_code(typed) == "CDFGHJKMNPQR"


@pytest.mark.parametrize("typed", [None, "", "short", "CDFGHJKMNPQRX", "%" * 12, "\x00" * 12])
def test_text_that_cannot_be_a_code_is_no_code(typed):
    from helpers.certificates import normalize_code

    assert normalize_code(typed) is None


@pytest.mark.parametrize(("today", "years"), [
    (date(2026, 8, 31), [2025, 2024]),
    (date(2026, 9, 1), [2026, 2025]),
    (date(2027, 6, 15), [2026, 2025]),
])
def test_the_school_year_starts_in_september(today, years):
    from helpers.certificates import school_years

    assert school_years(today) == years


@pytest.mark.parametrize(("name", "shown"), [
    ("Amina Hassan", "Amina H."),
    ("Amina Noor Hassan", "Amina H."),
    ("Amina", "Amina"),
    ("Hassan, Amina", "Amina H."),
    ("amina.hassan@example.com", "amina C."),
    ("Amina Hassan (Room 3)", "Amina R."),
    ("Jean-Pierre Dupont", "Jean-Pierre D."),
    ("أمينة حسن", "أمينة ح."),
    ("Ame\u0301lie Dupont", "Ame\u0301lie D."),
])
def test_the_public_name_is_a_first_name_and_one_initial(name, shown):
    from models import Certificate

    assert Certificate(name=name).public_name == shown


def test_the_database_allows_one_valid_certificate_per_person_and_year(db_session, learner):
    from sqlalchemy.exc import IntegrityError

    from tests.support.factories import make_certificate

    make_certificate(db_session, learner, revoked=True)
    make_certificate(db_session, learner)
    make_certificate(db_session, learner, school_year=2024)

    with pytest.raises(IntegrityError):
        make_certificate(db_session, learner)
    db_session.rollback()
