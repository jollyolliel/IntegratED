"""End-of-year certificates: their codes, the school years they are for, and the page itself.

Issuing and revoking are teacher actions: `helpers/teacher_ops/_certificates.py`.
"""

from __future__ import annotations

import re
import secrets
from datetime import date

from flask import abort

from extensions import db
from helpers.render import render_template
from helpers.utils import absolute_url, utcnow_naive
from models import CERTIFICATE_CODE_LENGTH, Certificate, User

__all__ = ["certificate_page", "holder_certificate", "new_code", "normalize_code", "school_years", "valid_certificates"]

# No vowels (a code never spells a word) and nothing easily misread: 0 O, 1 I L, 2 Z, 5 S, 8 B, U V.
_ALPHABET = "CDFGHJKMNPQRTVWXY34679"
_FIRST_MONTH = 9  # the school year starts in September


def new_code() -> str:
    """A random certificate code (22^12, about 53 bits)."""
    return "".join(secrets.choice(_ALPHABET) for _ in range(CERTIFICATE_CODE_LENGTH))


def normalize_code(typed: str | None) -> str | None:
    """A typed code as it is stored, or None when it cannot be one."""
    code = re.sub(r"[^A-Z0-9]", "", (typed or "").upper())
    return code if len(code) == CERTIFICATE_CODE_LENGTH else None


def school_years(today: date | None = None) -> list[int]:
    """The years a certificate can be issued for, by starting year: this school year, then the last."""
    today = today or utcnow_naive().date()
    current = today.year if today.month >= _FIRST_MONTH else today.year - 1
    return [current, current - 1]


def valid_certificates(holder: User) -> list[Certificate]:
    """The holder's certificates that have not been revoked, newest school year first."""
    return list(db.session.scalars(
        db.select(Certificate)
        .filter_by(holder_id=holder.id, revoked_at=None)
        .order_by(Certificate.school_year.desc())
    ))


def holder_certificate(holder: User, certificate_id: int) -> Certificate:
    """The holder's own valid certificate; 404 for a revoked one or anyone else's."""
    certificate = db.session.scalar(
        db.select(Certificate).filter_by(id=certificate_id, holder_id=holder.id, revoked_at=None)
    )
    return certificate or abort(404)


def certificate_page(certificates: list[Certificate], back_url: str) -> str:
    """The print-ready page, one sheet for each certificate."""
    return render_template(
        "pages/certificate.jx",
        sheets=[
            (certificate, absolute_url("base.verify_certificate", code=certificate.display_code))
            for certificate in certificates
        ],
        back_url=back_url,
    )
