from flask import request

from extensions import db, limiter
from helpers.analytics import capture_event
from helpers.certificates import normalize_code
from helpers.render import render_template
from models import Certificate
from routes.base import base_bp


@base_bp.route("/verify")
@base_bp.route("/verify/<code>")
@limiter.limit("20 per minute")
def verify_certificate(code=None):
    """Public check of a certificate code, from the address or the form's `?code=`; 404 for an unknown one."""
    typed = (code or request.args.get("code", "")).strip()
    certificate, result = None, None
    if typed:
        stored = normalize_code(typed)
        certificate = db.session.scalar(db.select(Certificate).filter_by(code=stored)) if stored else None
        if certificate is None:
            result = "not_found"
        else:
            result = "valid" if certificate.revoked_at is None else "revoked"
        # `path` would otherwise be the request's, which holds the code.
        capture_event(None, "certificate_checked", {"result": result, "path": "/verify"})
    return (
        render_template("pages/verify_certificate.jx", certificate=certificate, result=result, typed=typed[:40]),
        404 if result == "not_found" else 200,
        # A code in the address stays out of search results, caches and the Referer header.
        {"X-Robots-Tag": "noindex", "Cache-Control": "no-store", "Referrer-Policy": "strict-origin"},
    )
