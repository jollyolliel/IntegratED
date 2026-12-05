"""Administrator blueprint — org-wide admin panel.

Layout:
  people.py         school/user CRUD, org dashboard, donations view
  db_console.py      raw-SQL query/table browser/export/import tool
  impersonation.py   impersonate / impersonate_stop
  cms.py              site settings, team-member CMS, article CMS
  announcements.py   "what's new" popup authoring
"""

from flask import Blueprint

from extensions import limiter
from helpers.auth_utils import require_role

administrator_bp = Blueprint("administrator", __name__)
limiter.limit("120 per minute")(administrator_bp)


# Every route here is administrators-only, checked once for the whole blueprint. Another role is
# sent to the login page rather than refused, so the panel doesn't confirm it exists. The one
# exemption, `impersonate_stop`, is reached while signed in as the impersonated user: it only
# reads the session key that `impersonate` set.
require_role(administrator_bp, "administrator", exempt={"administrator.impersonate_stop"}, hide=True)


# Submodules register their routes onto `administrator_bp` at import time —
# each does `from routes.administrator import administrator_bp`,
# which works because both names already exist in this partially-initialized
# module's namespace by the time these imports run.
from routes.administrator import (  # noqa: F401
    announcements,
    cms,
    db_console,
    impersonation,
    people,
)

# Kept importable at the package root for backward compatibility — some
# callers (e.g. tests exercising the SQL-injection guard directly) do
# `from routes.administrator import _safe_is_select`.
from routes.administrator.db_console import _safe_is_select  # noqa: F401
