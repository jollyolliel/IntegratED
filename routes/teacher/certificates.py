"""End-of-year certificates for the teacher's own roster: list, issue, open, print all, revoke."""

from flask import flash, redirect, request, url_for
from werkzeug.exceptions import Forbidden, NotFound

from extensions import db
from helpers import teacher_ops
from helpers.analytics import capture_event
from helpers.certificates import certificate_page, school_years
from helpers.current_user import current_teacher as current_user
from helpers.refusal import refusal_message
from helpers.render import render_template
from models import Certificate, Learner, Teacher, Volunteer
from routes.teacher import teacher_bp


def _chosen_year() -> int:
    """`?school_year=` when certificates can be issued for it, else this school year."""
    years = school_years()
    school_year = request.args.get("school_year", type=int)
    return school_year if school_year in years else years[0]


def _roster_certificates(teacher: Teacher, school_year: int) -> list[tuple[Learner | Volunteer, Certificate | None]]:
    """Everyone on the roster, volunteers first, with their newest certificate for the year."""
    people = [
        *sorted(teacher.managed_volunteers, key=lambda person: person.short_name.lower()),
        *sorted(teacher.managed_learners, key=lambda person: person.sort_name),
    ]
    # A replacement always comes after the certificate it replaces, so the newest is the one that counts.
    latest = {
        certificate.holder_id: certificate
        for certificate in db.session.scalars(
            db.select(Certificate)
            .where(Certificate.holder_id.in_([person.id for person in people]), Certificate.school_year == school_year)
            .order_by(Certificate.id)
        )
    }
    return [(person, latest.get(person.id)) for person in people]


@teacher_bp.route("/certificates")
def teacher_certificates():
    """Everyone on the roster with their certificate for `?school_year=` (this year or the last)."""
    teacher = current_user
    school_year = _chosen_year()
    rows = _roster_certificates(teacher, school_year)
    capture_event(str(teacher.id), "page_viewed", properties={"page": "teacher_certificates"})
    return render_template(
        "pages/teacher/certificates.jx",
        rows=[(person, certificate, teacher_ops.certificate_blocker(person)) for person, certificate in rows],
        years=school_years(),
        school_year=school_year,
        can_print=any(certificate and certificate.revoked_at is None for _, certificate in rows),
    )


@teacher_bp.route("/certificates/print")
def teacher_print_certificates():
    """Every valid certificate on the roster for `?school_year=`, one sheet each."""
    teacher = current_user
    school_year = _chosen_year()
    back_url = url_for("teacher.teacher_certificates", school_year=school_year)
    certificates = [
        certificate for _, certificate in _roster_certificates(teacher, school_year)
        if certificate and certificate.revoked_at is None
    ]
    if not certificates:
        return redirect(back_url)
    capture_event(
        str(teacher.id), "page_viewed", properties={"page": "certificates_print_all", "count": len(certificates)}
    )
    return certificate_page(certificates, back_url)


@teacher_bp.route("/certificates", methods=["POST"])
def teacher_issue_certificates():
    """Issue to everyone ticked (`people`) for `school_year`; whoever holds one already keeps it."""
    teacher = current_user
    school_year = request.form.get("school_year", type=int)
    person_ids = set(request.form.getlist("people", type=int))
    back = redirect(url_for("teacher.teacher_certificates", school_year=school_year))
    try:
        issued = teacher_ops.issue_certificates(teacher, person_ids, school_year)
    except LookupError:
        raise NotFound() from None
    except ValueError as exc:
        flash(refusal_message(exc), "warning")
        return back

    already = len(person_ids) - issued
    capture_event(
        str(teacher.id),
        "certificates_issued",
        properties={"issued": issued, "already_held": already, "school_year": school_year},
    )
    message = f"{issued} certificate{'' if issued == 1 else 's'} issued."
    if already:
        message += f" {already} already had one."
    flash(message, "success")
    return back


def _owned(operation, certificate_id: int) -> Certificate:
    """Run a teacher operation on one certificate: 404 for an unknown id, 403 for another roster's."""
    try:
        return operation(current_user, certificate_id)
    except LookupError:
        raise NotFound() from None
    except PermissionError:
        raise Forbidden() from None


@teacher_bp.route("/certificates/<int:certificate_id>")
def teacher_certificate(certificate_id):
    certificate = _owned(teacher_ops.owned_certificate, certificate_id)
    if certificate.revoked_at is not None:
        raise NotFound()
    capture_event(str(current_user.id), "page_viewed", properties={"page": "certificate"})
    return certificate_page([certificate], url_for("teacher.teacher_certificates", school_year=certificate.school_year))


@teacher_bp.route("/certificates/<int:certificate_id>/revoke", methods=["POST"])
def teacher_revoke_certificate(certificate_id):
    certificate = _owned(teacher_ops.revoke_certificate, certificate_id)
    capture_event(
        str(current_user.id),
        "certificate_revoked",
        properties={"role": certificate.role, "school_year": certificate.school_year},
    )
    flash("Certificate revoked. Its code now shows as revoked.", "success")
    return redirect(url_for("teacher.teacher_certificates", school_year=certificate.school_year))
