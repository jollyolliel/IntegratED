"""Teacher blueprint.

Layout:
  dashboard.py   dashboard, people/roster, default capacity, learner/volunteer detail
  attendance.py  marking, history, CRUD
  worksheets.py  browse/assign/upload/print
  worksheet_assignments.py  the assigned-worksheets tracker, batch print/complete
  matching.py    pair/unmatch/capacity

`teacher_bp` is created here first; each submodule does
`from routes.teacher import teacher_bp` and that succeeds even though this
module is still initializing, because `teacher_bp` is already bound in
`routes.teacher`'s namespace by the time the bottom-of-file imports run.
"""
from flask import Blueprint

from extensions import limiter
from helpers.auth_utils import require_role

teacher_bp = Blueprint("teacher", __name__, url_prefix="/teacher")
limiter.limit("120 per minute")(teacher_bp)
require_role(teacher_bp, "teacher")


# Imported at the bottom so each submodule's `@teacher_bp.route(...)`
# decorators run and register against the already-created `teacher_bp`.
from routes.teacher import (  # noqa: F401
    attendance,
    dashboard,
    matching,
    worksheet_assignments,
    worksheets,
)

# Kept importable at the package root for backward compatibility — tests
# exercise the worksheet-extension allowlist directly via
# `from routes.teacher import _allowed_worksheet_file`.
from routes.teacher.worksheets import _allowed_worksheet_file  # noqa: F401
