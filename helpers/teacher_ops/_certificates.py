from collections.abc import Collection

from sqlalchemy.exc import IntegrityError

from extensions import db
from helpers.certificates import new_code, school_years
from helpers.refusal import Refusal
from helpers.utils import utcnow_naive
from models import Certificate, Learner, Teacher, Volunteer


def certificate_blocker(person: Learner | Volunteer) -> str | None:
    """What the person still needs before a certificate can name them: "name", "school" or None."""
    if not any(char.isalpha() for char in person.name or ""):
        return "name"
    return None if person.school else "school"


def _valid_holder_ids(holder_ids: Collection[int], school_year: int) -> set[int]:
    return set(db.session.scalars(
        db.select(Certificate.holder_id).where(
            Certificate.holder_id.in_(holder_ids),
            Certificate.school_year == school_year,
            Certificate.revoked_at.is_(None),
        )
    ))


def issue_certificates(teacher: Teacher, person_ids: Collection[int], school_year: int | None) -> int:
    """Give each of these people a certificate for the year, unless they already hold a valid one.

    Args:
        teacher (Teacher): Whose roster everyone must be on.
        person_ids (Collection[int]): Learners and volunteers.
        school_year (int | None): Starting year, one of `school_years()`.

    Returns:
        int: How many certificates were issued.
    """
    if school_year not in school_years():
        raise Refusal("Choose this school year or the last one.")
    if not person_ids:
        raise Refusal("Choose at least one person.")
    roster = {person.id: person for person in (*teacher.managed_volunteers, *teacher.managed_learners)}
    if not roster.keys() >= set(person_ids):
        raise LookupError("Someone in this list is not on your roster.")
    printed = {}
    for person_id in person_ids:
        name, school = roster[person_id].name, roster[person_id].school
        if name is None or school is None or certificate_blocker(roster[person_id]):
            raise Refusal("Everyone needs a name and a school before they can get a certificate.")
        printed[person_id] = {"role": roster[person_id].user_type, "name": name.strip(), "school_name": school.name}

    def add_missing() -> int:
        missing = set(person_ids) - _valid_holder_ids(person_ids, school_year)
        db.session.add_all(
            Certificate(code=new_code(), holder_id=person_id, school_year=school_year, **printed[person_id])
            for person_id in sorted(missing)
        )
        db.session.commit()
        return len(missing)

    try:
        return add_missing()
    except IntegrityError:
        # A second submit issued some of them between the check and the insert: count those as held.
        db.session.rollback()
        return add_missing()


def owned_certificate(teacher: Teacher, certificate_id: int) -> Certificate:
    """A certificate whose holder is on the teacher's roster now, whoever issued it."""
    certificate = db.session.get(Certificate, certificate_id)
    if certificate is None:
        raise LookupError(f"No certificate with id {certificate_id}.")
    if getattr(certificate.holder, "teacher_id", None) != teacher.id:
        raise PermissionError("That certificate belongs to another teacher's roster.")
    return certificate


def revoke_certificate(teacher: Teacher, certificate_id: int) -> Certificate:
    """Withdraw a certificate for good; its code then reads as revoked. A replacement gets a new code."""
    certificate = owned_certificate(teacher, certificate_id)
    if certificate.revoked_at is None:
        certificate.revoked_at = utcnow_naive()
        db.session.commit()
    return certificate
