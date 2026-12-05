from __future__ import annotations

import secrets
import string
from collections.abc import Collection
from typing import TYPE_CHECKING, Any

from flask import abort, redirect, url_for

from helpers.current_user import current_user

if TYPE_CHECKING:
    from flask import Blueprint

    from models import School, User

__all__ = [
    "clean_credential",
    "dashboard_url",
    "find_by_email",
    "find_by_username",
    "get_or_create_invite_code",
    "has_whitespace",
    "password_matches",
    "regenerate_invite_code",
    "require_role",
    "school_domain_problem",
    "sign_in",
    "username_taken",
    "validate_invite_code",
]

_DASHBOARDS = {
    "learner": "learner.learner_dashboard",
    "volunteer": "volunteer.volunteer_dashboard",
    "teacher": "teacher.teacher_dashboard",
    "school_admin": "school_admin.dashboard",
    "administrator": "administrator.dashboard",
}


def clean_credential(value: object) -> str:
    """A typed username or password without surrounding whitespace; inner spaces stay.

    Args:
        value (object): The raw form or JSON value; None becomes "".

    Returns:
        str: The value without surrounding whitespace.
    """
    return "" if value is None else str(value).strip()


def has_whitespace(value: str) -> bool:
    """Whether a (trimmed) username or password contains any space, tab, newline or other Unicode space.

    New usernames and passwords may not (e.g. a learner types them in from a card, where a space is invisible).
    Login still accepts an older password that holds one, so only setters call this.

    Args:
        value (str): The credential after `clean_credential`.

    Returns:
        bool: True when any character is whitespace.
    """
    return any(char.isspace() for char in value)


def password_matches(user: User, typed: object) -> bool:
    """Whether `typed` is `user`'s password, trimmed, or exactly as typed for one saved before trimming.

    Args:
        user (User): The account whose password is checked.
        typed (object): The password as entered.

    Returns:
        bool: True when either form matches; never for a blank entry.
    """
    cleaned = clean_credential(typed)
    if not cleaned:
        return False
    if user.check_password(cleaned):
        return True
    return isinstance(typed, str) and typed != cleaned and user.check_password(typed)


def find_by_username(username: str, exclude_id: int | None = None) -> User | None:
    """The account holding `username`, trying roles in /login's order.

    A username is unique within a role's table, not across them, so the first match wins.

    Args:
        username (str): The username to look up; empty finds nothing.
        exclude_id (int | None): An account to ignore — the one being renamed.

    Returns:
        User | None: The first account with that username.
    """
    from extensions import db
    from models import Administrator, Learner, SchoolAdmin

    if not username:
        return None
    for model in (Learner, Administrator, SchoolAdmin):
        stmt = db.select(model).where(model.username == username)
        if exclude_id is not None:
            stmt = stmt.where(model.id != exclude_id)
        found = db.session.scalar(stmt.limit(1))
        if found is not None:
            return found
    return None


def find_by_email(email: str) -> User | None:
    """The teacher or volunteer with `email` (the roles that have one).

    Args:
        email (str): The email to look up; empty finds nothing.

    Returns:
        User | None: The account with that email.
    """
    from extensions import db
    from models import Teacher, Volunteer

    if not email:
        return None
    for model in (Teacher, Volunteer):
        found = db.session.scalar(db.select(model).where(model.email == email).limit(1))
        if found is not None:
            return found
    return None


def username_taken(username: str, exclude_id: int | None = None) -> bool:
    """Whether any role's account holds `username`.

    Args:
        username (str): The username to check.
        exclude_id (int | None): An account to ignore — the one being renamed.

    Returns:
        bool: True when another account already uses it.
    """
    return find_by_username(username, exclude_id) is not None


def sign_in(user: User) -> None:
    """Sign this browser in as `user`, once the user is settled — never before a failure branch.

    A fresh sign-in ends any impersonation, or /admin/impersonate/stop would later sign this
    browser back in as that administrator. Then Flask-Login's session and PostHog's identity.

    Args:
        user (User): The account to sign in as.
    """
    from flask import session
    from flask_login import login_user

    from helpers.analytics import identify_user

    session.pop("impersonating_admin_id", None)
    login_user(user)
    identify_user(user)


LOOPBACK = frozenset({"127.0.0.1", "::1"})


def is_local_dev_request() -> bool:
    """Whether the dev-only sign-ins (/dev/login-as, /dev/google-sign-in) may answer this request.

    Only on a development server and only from this machine, so a dev server bound to 0.0.0.0 on
    a shared network does not hand out logins.

    Returns:
        bool: True for a loopback client of a development server.
    """
    from flask import request

    from settings import get_settings

    return get_settings().is_development and request.remote_addr in LOOPBACK


def dashboard_url(user: User) -> str:
    """Where `user` lands after signing in (or being signed in as): their role's dashboard."""
    return url_for(_DASHBOARDS.get(user.user_type, "base.home"))


def require_role(
    blueprint: Blueprint, user_type: str, *, exempt: Collection[str] = (), hide: bool = False
) -> None:
    """Gate every route on `blueprint` to signed-in users of `user_type`, once, in `before_request`.

    A route added to the blueprint later is gated without anyone remembering a decorator.

    Args:
        blueprint (Blueprint): The blueprint to gate.
        user_type (str): The one role allowed through.
        exempt (Collection[str]): Endpoints left open to everyone.
        hide (bool): Send another role to the login page instead of a 403, so the area doesn't
            confirm it exists (the admin panel).
    """
    from flask import request

    from extensions import login_manager

    @blueprint.before_request
    def gate_role() -> Any:
        if request.endpoint in exempt:
            return None
        if not current_user.is_authenticated:
            return login_manager.unauthorized()
        if current_user.user_type != user_type:
            if hide:
                return redirect(url_for("auth.login"))
            abort(403)
        return None


#: Personal mail providers: a school claiming one would make every holder of such an address a
#: teacher or volunteer there, and gmail.com would bypass GMAIL_TEACHER_EMAILS.
PUBLIC_MAIL_DOMAINS = frozenset({
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "msn.com",
    "yahoo.com", "ymail.com", "icloud.com", "me.com", "mac.com", "aol.com", "proton.me",
    "protonmail.com", "gmx.com", "gmx.net", "mail.com", "yandex.com",
})
_LETTERS = frozenset("abcdefghijklmnopqrstuvwxyz")
_LABEL_CHARS = _LETTERS | frozenset("0123456789-")


def _looks_like_domain(value: str) -> bool:
    """Dot-separated labels of letters, digits and inner hyphens, ending in a letters-only TLD.

    Checked label by label rather than with one regex, which CodeQL rightly flags as able to
    backtrack for a long time on a crafted value.
    """
    labels = value.split(".")
    if len(value) > 253 or len(labels) < 2 or not (2 <= len(labels[-1]) <= 63 and set(labels[-1]) <= _LETTERS):
        return False
    return all(
        0 < len(label) <= 63 and set(label) <= _LABEL_CHARS and not label.startswith("-") and not label.endswith("-")
        for label in labels
    )


def school_domain_problem(domain: str | None, school_id: int | None = None) -> str | None:
    """Why `domain` can't be a school's teacher or volunteer sign-in domain, or None if it can.

    Sign-in looks a domain up in both columns of every school, so it must be free in both,
    not only in the column being set.

    Args:
        domain (str | None): The lowercased domain; None or "" (clearing it) is always fine.
        school_id (int | None): The school setting it, whose own domains don't count as taken.

    Returns:
        str | None: A message for the person setting it, or None.
    """
    from extensions import db
    from models import School

    if not domain:
        return None
    if not _looks_like_domain(domain):
        return f"{domain} is not a domain, like school.example.org."
    if domain in PUBLIC_MAIL_DOMAINS:
        return f"{domain} is a personal email provider, not a school's own domain."
    taken = db.select(School).where((School.volunteer_domain == domain) | (School.teacher_domain == domain))
    if school_id is not None:
        taken = taken.where(School.id != school_id)
    if db.session.scalar(taken.limit(1)) is not None:
        return f"{domain} is already used by another school."
    return None


def get_or_create_invite_code(school: School) -> str:
    """Return the school's invite code, creating one only if it has none.

    The code is stored on the school row, so it survives restarts, and it never
    expires or rotates on its own: only `regenerate_invite_code` changes it.

    Args:
        school (School): The school whose invite code to fetch.

    Returns:
        str: The school's current invite code.
    """
    if school.invite_code:
        return school.invite_code
    return regenerate_invite_code(school)


#: Draws before giving up. 36⁶ codes make even one collision rare; this many in a row means the
#: unique index is rejecting something other than a duplicate code.
INVITE_CODE_ATTEMPTS = 10


def regenerate_invite_code(school: School) -> str:
    """Replace the school's invite code with a fresh one and commit; the old code stops working.

    Each draw is tried in a savepoint, so a collision undoes only that draw — never anything
    else the caller has pending, which the final commit saves along with the code.

    Args:
        school (School): The school to give a new invite code.

    Returns:
        str: The new invite code.

    Raises:
        RuntimeError: `INVITE_CODE_ATTEMPTS` draws in a row were all taken.
    """
    from sqlalchemy.exc import IntegrityError

    from extensions import db

    previous = school.invite_code
    for _ in range(INVITE_CODE_ATTEMPTS):
        code = _random_code()
        if code == previous:
            continue
        try:
            with db.session.begin_nested():
                school.invite_code = code
        except IntegrityError:
            continue  # another school holds this code (unique index): draw again
        db.session.commit()
        return code
    raise RuntimeError(f"No free invite code after {INVITE_CODE_ATTEMPTS} draws.")


def _random_code() -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(6))


def validate_invite_code(code: str) -> School | None:
    """Return the School whose invite code this is, else None.

    Args:
        code (str): Invite code to validate (case-insensitive).

    Returns:
        School | None: The matching school, or None.
    """
    from extensions import db
    from models import School
    code = (code or "").upper().strip()
    if not code:
        return None
    return db.session.scalar(db.select(School).filter_by(invite_code=code))
