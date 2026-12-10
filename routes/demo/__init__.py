"""The public demo only (ADR 0018): try every role without a code, a password or Google.

  GET  /demo/                     the start page: pick a role and where to begin
  POST /demo/sandbox              this browser's sandbox, made now if it has none: its invite code
  POST /demo/start  role, mode    sign in (or out, for a sign-up) in this browser's sandbox
  POST /demo/skip   to=map|dashboard   skip the survey (and, to the dashboard, the placement test)
  POST /demo/pair                 match the signed-in learner or volunteer with someone
  GET  /demo/google               the stand-in for "Sign in with Google": a made-up account
  POST /demo/google role, name    create that teacher or volunteer in the sandbox
  POST /demo/exit                 sign out and forget the sandbox

`main.py` imports this only under `APP_ENV=demo`, so in any other environment these routes do not
exist. Unlike a preview, the demo is public, so nothing here takes an account id or an email from
the browser: every account it signs in as is either one it has just made or a persona of the
sandbox named in the browser's signed session (`helpers/demo/sandbox.py`). The dock on every page
(`templates/components/demo_dock.jx`) is how a visitor reaches these. With a model key, the
assistant is the real one, rationed per sandbox and per day (`helpers/demo/quota.py`).
"""

from __future__ import annotations

import re
import secrets

from flask import (
    Blueprint,
    Flask,
    Response,
    abort,
    flash,
    jsonify,
    redirect,
    request,
    session,
    url_for,
)
from flask.typing import ResponseReturnValue
from flask_login import logout_user

from extensions import db, limiter
from helpers.analytics import capture_event
from helpers.auth_utils import dashboard_url, get_or_create_invite_code, sign_in
from helpers.current_user import current_user
from helpers.demo import quota
from helpers.demo.sandbox import (
    SESSION_KEY,
    SandboxFull,
    create_sandbox,
    current_sandbox,
    ensure_sandbox,
    fresh_learner,
    fresh_volunteer,
    persona,
    sandbox_survey,
)
from helpers.i18n import get_current_lang, make_translator
from helpers.render import render_template
from models import Learner, School, Teacher, User, Volunteer
from settings import get_settings

__all__ = ["init_demo"]

demo_bp = Blueprint("demo", __name__, url_prefix="/demo")
limiter.limit("60 per minute")(demo_bp)

#: Every role a visitor may start as, and where each may begin. Nothing else is accepted.
STARTS: dict[str, tuple[str, ...]] = {
    "learner": ("signup", "survey", "map", "dashboard"),
    "volunteer": ("signup", "survey", "dashboard"),
    "teacher": ("signup", "dashboard"),
}
#: Pages that would let one visitor put something in front of every other, or fill the
#: container's memory: off in the demo, with a note why.
OFF_IN_DEMO = {"teacher.teacher_upload_worksheet": "teacher.teacher_worksheets"}
#: Shown in the dock and on the start page when the deploy sets no CONTACT_EMAIL / GITHUB_REPO_URL.
DEMO_CONTACT_EMAIL = "contact@integratedlearning.gr"
DEMO_REPO_URL = "https://github.com/jollyolliel/IntegratED"


def _t(key: str, **kwargs: str) -> str:
    return make_translator(get_current_lang())(key, **kwargs)


def _has_sandbox() -> bool:
    return current_sandbox() is not None


def _sandbox_or_new() -> School | None:
    """This browser's sandbox, made now if it has none; None (and a flash) when the demo is full."""
    school = current_sandbox()
    if school is not None:
        return school
    try:
        create_sandbox()
    except SandboxFull:
        flash(_t("demo.full"), "error")
        return None
    return current_sandbox()


def _sandbox_user() -> User:
    """The signed-in user, who must belong to this browser's own sandbox (403 otherwise)."""
    school = current_sandbox()
    if not current_user.is_authenticated or school is None or getattr(current_user, "school_id", None) != school.id:
        abort(403)
    # The proxy passes isinstance() checks as the model it stands for, so callers can branch on it.
    return current_user


@demo_bp.route("/")
def hub():
    school = current_sandbox()
    return render_template("@pages/demo/hub.jx", starts=STARTS, school=school)


@demo_bp.route("/sandbox", methods=["POST"])
@limiter.limit("10 per hour", exempt_when=_has_sandbox)
def sandbox() -> ResponseReturnValue:
    """This browser's sandbox, made now if it has none: what "Fill this in for me" asks for on a
    sign-up form opened in a fresh browser, which has no invite code to fill in yet."""
    try:
        school = ensure_sandbox()
    except SandboxFull:
        return jsonify(error=_t("demo.full")), 503
    return jsonify(code=get_or_create_invite_code(school))


# A new sandbox is the costly part, so new ones are rationed per address; switching within one is not.
@demo_bp.route("/start", methods=["POST"])
@limiter.limit("30 per minute")
@limiter.limit("10 per hour", exempt_when=_has_sandbox)
def start() -> ResponseReturnValue:
    role = request.form.get("role", "")
    mode = request.form.get("mode", "")
    if mode not in STARTS.get(role, ()):
        abort(400)
    school = _sandbox_or_new()
    if school is None:
        return redirect(url_for("demo.hub"))
    capture_event(None, "demo_started", properties={"role": role, "mode": mode})

    if mode == "signup":
        logout_user()
        if role == "teacher":
            return redirect(url_for("demo.google", role="teacher"))
        return redirect(url_for("auth.register", role=role))

    user: User
    if mode == "dashboard":
        user = persona(school, role)
    elif role == "learner":
        user = fresh_learner(school, survey=mode == "map", placement=False)
    else:
        user = fresh_volunteer(school, onboarded=False)
    db.session.commit()
    sign_in(user)
    return redirect(dashboard_url(user))


@demo_bp.route("/skip", methods=["POST"])
def skip() -> ResponseReturnValue:
    user = _sandbox_user()
    to = request.form.get("to", "")
    if isinstance(user, Learner) and to in ("map", "dashboard"):
        if not user.completed_survey:
            user.name = user.name or user.username
            user.survey_data = sandbox_survey(name=user.name)
            user.completed_survey = True
        if to == "dashboard" and user.onboarding_step:
            # The app's own "I'll do it later": the learner can still take the test from the map.
            user.completed_map_test = True
            user.map_test_deferred = True
        db.session.commit()
        capture_event(str(user.id), "demo_onboarding_skipped", properties={"role": "learner", "to": to})
        return redirect(url_for("learner.learner_map_intro" if to == "map" else "learner.learner_dashboard"))
    if isinstance(user, Volunteer) and to == "dashboard":
        if not user.completed_survey:
            user.survey_data = sandbox_survey(name=user.name)
            user.completed_survey = True
            db.session.commit()
        capture_event(str(user.id), "demo_onboarding_skipped", properties={"role": "volunteer", "to": to})
        return redirect(url_for("volunteer.volunteer_dashboard"))
    abort(400)


def _owning_teacher(school: School, person: Learner | Volunteer) -> Teacher:
    """The teacher a pair is made under: the person's own, else the sandbox's (who claims them)."""
    teacher = person.teacher or persona(school, "teacher")
    if not isinstance(teacher, Teacher):  # persona("teacher") only ever returns one
        abort(500)
    person.teacher_id = teacher.id
    return teacher


@demo_bp.route("/pair", methods=["POST"])
def pair() -> ResponseReturnValue:
    """Match the signed-in learner or volunteer with someone free in the sandbox, making a new
    partner when nobody is, through the same `match_pair` a teacher's Match button uses."""
    from helpers.teacher_ops import match_pair

    user = _sandbox_user()
    school = current_sandbox()
    assert school is not None  # _sandbox_user checked it
    if isinstance(user, Volunteer):
        if not user.open_slots:
            flash(_t("demo.pair_full"), "info")
            return redirect(url_for("volunteer.volunteer_dashboard"))
        teacher = _owning_teacher(school, user)
        learner = db.session.scalars(
            db.select(Learner).where(
                Learner.school_id == school.id, Learner.volunteer_id.is_(None),
                Learner.completed_survey.is_(True), Learner.completed_map_test.is_(True),
            ).order_by(Learner.id)
        ).first() or fresh_learner(school, survey=True, placement=True)
        learner.teacher_id = teacher.id
        volunteer = user
        landing = url_for("volunteer.volunteer_my_partner")
    elif isinstance(user, Learner):
        teacher = _owning_teacher(school, user)
        candidates = db.session.scalars(
            db.select(Volunteer).where(Volunteer.school_id == school.id, Volunteer.completed_survey.is_(True))
            .order_by(Volunteer.id)
        ).all()
        volunteer = next((v for v in candidates if v.open_slots), None) or fresh_volunteer(school, onboarded=True)
        volunteer.teacher_id = teacher.id
        learner = user
        landing = url_for("learner.learner_dashboard")
    else:
        abort(400)
    db.session.flush()
    match_pair(teacher, learner.id, volunteer.id)
    capture_event(str(user.id), "demo_paired", properties={"role": user.user_type})
    flash(_t("demo.paired", name=(volunteer.name if user is learner else learner.name) or ""), "success")
    return redirect(landing)


def _email_part(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", ".", name.lower()).strip(".")[:30] or "demo"


@demo_bp.route("/google", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"], exempt_when=_has_sandbox)
def google() -> ResponseReturnValue:
    """Stand-in for Google's account chooser. The email is always a new one, made here on the
    sandbox's own domain, so a browser can never name an existing account and sign in as it."""
    from routes.auth._oauth import _sign_in_with_google_account

    if request.method == "GET":
        role = request.args.get("role")
        if role not in ("teacher", "volunteer"):
            role = "volunteer" if session.get("pending_invite_code") else "teacher"
        return render_template("@pages/demo/google.jx", role=role, school=current_sandbox())

    role = request.form.get("role", "")
    if role not in ("teacher", "volunteer"):
        abort(400)
    school = _sandbox_or_new()
    if school is None:
        return redirect(url_for("demo.hub"))
    name = " ".join(request.form.get("name", "").split())[:80] or _t("demo.google_default_name")
    domain = school.teacher_domain if role == "teacher" else school.volunteer_domain
    if role == "volunteer" and not session.get("pending_invite_code"):
        # The real flow asks for the code first; the demo needs none, so it brings the sandbox's.
        session["pending_invite_code"] = get_or_create_invite_code(school)
    email = f"{_email_part(name)}.{secrets.token_hex(3)}@{domain}"
    return _sign_in_with_google_account({"email": email, "name": name, "picture": "", "sub": f"demo:{email}"})


@demo_bp.route("/exit", methods=["POST"])
def exit_demo() -> ResponseReturnValue:
    logout_user()
    session.pop(SESSION_KEY, None)
    session.pop("pending_invite_code", None)
    return redirect(url_for("base.home"))


def _refuse_switched_off_pages() -> ResponseReturnValue | None:
    back = OFF_IN_DEMO.get(request.endpoint or "")
    if back is None:
        return None
    flash(_t("demo.upload_off"), "info")
    return redirect(url_for(back))


def _ration_the_assistant() -> ResponseReturnValue | None:
    """Answer an assistant message from a spent ration with a message instead of the model."""
    if request.endpoint != "assistant.assistant_message" or not current_user.is_authenticated:
        return None
    school = current_sandbox()
    if school is None or quota.take(school.id):
        return None  # no sandbox: the assistant's own guard refuses the request
    from routes.assistant import _frame

    body = _frame({"type": "error", "message": _t("demo.assistant_limit")}) + _frame({"type": "done"})
    return Response(body, mimetype="text/event-stream", headers={"Cache-Control": "no-store"})


def _dock_context() -> dict[str, object]:
    """What the dock on every page needs: the sandbox, its code, and who is signed in."""
    school = current_sandbox()
    role = None
    in_sandbox = False
    step = None
    can_pair = False
    if current_user.is_authenticated:
        role = current_user.user_type
        in_sandbox = school is not None and getattr(current_user, "school_id", None) == school.id
        if isinstance(current_user, Learner):
            step = current_user.onboarding_step
            can_pair = current_user.volunteer_id is None
        elif isinstance(current_user, Volunteer):
            step = None if current_user.completed_survey else "survey"
            can_pair = current_user.open_slots > 0
    settings = get_settings()
    return {
        "demo_mode": True,
        "demo_contact_email": settings.contact_email or DEMO_CONTACT_EMAIL,
        "demo_repo_url": (settings.github_repo_url or DEMO_REPO_URL).rstrip("/"),
        "demo_dock": {
            "school": school.name if school else None,
            "code": school.invite_code if school else None,
            "role": role,
            "in_sandbox": in_sandbox,
            "step": step,
            "can_pair": in_sandbox and step is None and can_pair,
        },
    }


def _mark_response(response: Response) -> Response:
    response.headers["X-Robots-Tag"] = "noindex"
    return response


def init_demo(app: Flask) -> None:
    """Register `/demo/*`, the dock's context, the switched-off pages, the assistant's ration and
    the response mark.

    Args:
        app (Flask): An app running with `APP_ENV=demo`.
    """
    app.register_blueprint(demo_bp)
    app.before_request(_refuse_switched_off_pages)
    app.before_request(_ration_the_assistant)
    app.context_processor(_dock_context)
    app.after_request(_mark_response)
