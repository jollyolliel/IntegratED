"""The public demo's data: the shared sample curriculum, loaded once at boot, and one **sandbox** per
visitor, built the first time they pick a role.

A sandbox is a made-up school with its own teacher, volunteers and learners, some already matched
and part way along the path, so every screen has something on it. Every role a visitor switches to
is a person in *their* sandbox: the browser's signed session cookie names it (`SESSION_KEY`), and
the app's own scoping (a teacher sees their roster, a volunteer their learners) keeps one
sandbox's people out of another's pages. No administrator or school admin is ever made.

A sandbox is marked by its email domains (`SANDBOX_DOMAIN_SUFFIX`), which nothing else uses, so
the marker needs no column. Sandboxes are never deleted one by one: the demo runs on SQLite in the
container, which an idle scale-to-zero or a deploy wipes, and `MAX_SANDBOXES` bounds the rest.
Nothing here runs outside `APP_ENV=demo`.
"""

from __future__ import annotations

import random
import secrets
import threading
from typing import TYPE_CHECKING, Any

from flask import session
from sqlalchemy import ColumnElement

from extensions import db
from settings import get_settings

if TYPE_CHECKING:
    from models import Learner, School, Teacher, User, Volunteer

__all__ = [
    "MAX_SANDBOXES",
    "SANDBOX_DOMAIN_SUFFIX",
    "SESSION_KEY",
    "SandboxFull",
    "create_sandbox",
    "current_sandbox",
    "ensure_sandbox",
    "fresh_learner",
    "fresh_volunteer",
    "is_other_visitors_school",
    "is_sandbox_school",
    "persona",
    "public_school_filters",
    "sandbox_survey",
    "seed_demo",
]

#: Where the browser's session keeps its sandbox: `{"school": id, "teacher": id, ...}`.
SESSION_KEY = "demo_sandbox"
#: Every sandbox school's teacher and volunteer domains end with this. `.invalid` never resolves.
SANDBOX_DOMAIN_SUFFIX = ".demo-sandbox.invalid"
#: New sandboxes stop here until the next restart: about 15 people each, so memory stays bounded.
MAX_SANDBOXES = 2000
#: The public schools the demo's own pages show, each with a picture under static/ (the first is
#: `/donations?school=1`); sandboxes are hidden from every public list.
SHOWCASE_SCHOOLS = (
    ("IntegratED Demo School", "img/photo-session.jpg",
     "A made-up school for the public demo. Every person here is fake."),
    ("Hillside Demo Academy", "img/photo-reading-together.jpg",
     "Another made-up school: students here read with a learner every week."),
    ("Riverside Demo College", "img/photo-students-collaborating.jpg",
     "Made up too: a college whose volunteers run games and homework clubs."),
)
#: A sandbox school's picture, picked per sandbox.
_SANDBOX_PHOTOS = ("img/photo-tablet-pair.jpg", "img/photo-homework-help.jpg", "img/photo-session.jpg")

#: A sandbox's teacher is one of these, so two visitors comparing screens see different people.
_TEACHERS = (
    "Eleni Papadaki", "Maria Georgiou", "Katerina Nikolaou", "Ioanna Vlachou", "Anna Christou",
    "Giorgos Ioannou", "Kostas Dimitriou", "Petros Alexiou", "Sofia Markou", "Thanos Pappas",
)
_VOLUNTEERS = (("Nikos Andreou", 2), ("Sofia Karra", 2), ("Dimitris Lekkas", 1))
#: (name, placed part way along the path, matched with the first volunteer)
_LEARNERS = (
    ("Yusuf Haddad", True, False),
    ("Zahra Rahimi", True, True),
    ("Amira Saleh", True, False),
    ("Omid Karimi", False, False),
    ("Layla Hassan", True, False),
    ("Samir Nouri", False, False),
)
_NEW_NAMES = ("Maya", "Ali", "Hana", "Karim", "Noor", "Sami", "Lina", "Tariq", "Rania", "Jonas")

_lock = threading.Lock()


class SandboxFull(RuntimeError):
    """`MAX_SANDBOXES` are in use; no new visitor gets one until the demo restarts."""


def _require_demo() -> None:
    if not get_settings().is_demo:
        raise RuntimeError("Only an APP_ENV=demo app has sandboxes.")


def seed_demo() -> list[str]:
    """Wipe everything and load the shared sample curriculum, worksheets and the showcase school.

    Returns:
        list[str]: Summary lines.

    Raises:
        RuntimeError: The app is not the demo; nothing was touched.
    """
    from helpers.preview.seed import empty_database_and_bucket, load_content
    from models import School

    _require_demo()
    with _lock:
        empty_database_and_bucket()
        load_content()
        for name, picture, mission in SHOWCASE_SCHOOLS:
            db.session.add(School(name=name, location="Athens", image_path=picture, mission_statement=mission))
        db.session.commit()
    return ["Seeded the demo's sample content. Sandboxes are made per visitor."]


def _sandbox_condition() -> ColumnElement[bool]:
    from models import School

    return db.func.coalesce(School.teacher_domain, "").like(f"%{SANDBOX_DOMAIN_SUFFIX}")


def public_school_filters() -> list[ColumnElement[bool]]:
    """Conditions that keep the demo's sandboxes out of a public list of schools; none elsewhere.

    Returns:
        list[ColumnElement[bool]]: `[]` outside the demo, else one condition to `where(*...)`.
    """
    return [~_sandbox_condition()] if get_settings().is_demo else []


def is_sandbox_school(school: School | None) -> bool:
    """Whether `school` is one of the demo's sandboxes.

    Args:
        school (School | None): Any school.

    Returns:
        bool: True for a sandbox.
    """
    return bool(school and (school.teacher_domain or "").endswith(SANDBOX_DOMAIN_SUFFIX))


def is_other_visitors_school(school: School | None) -> bool:
    """Whether `school` is a sandbox that is not this browser's own: hidden as if it did not exist.

    Args:
        school (School | None): Any school.

    Returns:
        bool: True for someone else's sandbox; always False outside the demo.
    """
    if school is None or not get_settings().is_demo or not is_sandbox_school(school):
        return False
    own = current_sandbox()
    return own is None or own.id != school.id


def sandbox_survey(rng: random.Random | None = None, name: str | None = None) -> dict[str, Any]:
    """A filled-in matching survey, as the survey form would save it.

    Args:
        rng (random.Random | None): Source of the choices; a fresh one when omitted.
        name (str | None): The name to record, if any.

    Returns:
        dict[str, Any]: Survey answers.
    """
    from helpers.preview.seed import sample_survey

    answers: dict[str, Any] = sample_survey(rng or random.Random())
    if name:
        answers["name"] = name
    return answers


def _email_part(name: str) -> str:
    return ".".join(name.lower().split())


def _username(name: str) -> str:
    # 32 random bits: no clash with another visitor's, or with any of the other tables' usernames.
    return f"demo-{name.split()[0].lower()}-{secrets.token_hex(4)}"


def _with_password(user: User) -> User:
    # Told to nobody: a sandbox's people are reached through the demo's own starts.
    user.set_password(secrets.token_urlsafe(16))
    return user


def create_sandbox() -> dict[str, int]:
    """Build a new sandbox and remember it in this browser's session.

    Returns:
        dict[str, int]: Ids of its `school`, `teacher`, `volunteer` and `learner` personas.

    Raises:
        SandboxFull: `MAX_SANDBOXES` already exist.
    """
    from helpers.auth_utils import get_or_create_invite_code
    from helpers.preview.seed import give_the_pair_a_history, place_part_way
    from models import Learner, School, Teacher, Volunteer

    _require_demo()
    with _lock:
        count = db.session.scalar(db.select(db.func.count()).select_from(School).where(_sandbox_condition()))
        if count >= MAX_SANDBOXES:
            raise SandboxFull
        tag = secrets.token_hex(4)
        rng = random.Random(tag)
        school = School(
            name=f"Demo School {tag.upper()}", image_path=rng.choice(_SANDBOX_PHOTOS),
            mission_statement="Your own corner of the IntegratED demo. Everyone here is made up.",
            location="Athens",
            teacher_domain=f"staff-{tag}{SANDBOX_DOMAIN_SUFFIX}",
            volunteer_domain=f"volunteers-{tag}{SANDBOX_DOMAIN_SUFFIX}",
        )
        db.session.add(school)
        db.session.flush()

        teacher_name = rng.choice(_TEACHERS)
        teacher = Teacher(
            name=teacher_name, email=f"{_email_part(teacher_name)}@{school.teacher_domain}",
            google_sub=f"demo:{tag}:teacher",
            school_id=school.id, default_match_capacity=2,
        )
        db.session.add(teacher)
        db.session.flush()

        volunteers = []
        for name, capacity in _VOLUNTEERS:
            volunteer = Volunteer(
                name=name, email=f"{name.split()[0].lower()}@{school.volunteer_domain}",
                google_sub=f"demo:{tag}:{name.split()[0].lower()}", school_id=school.id,
                teacher_id=teacher.id, match_capacity=capacity, completed_survey=True,
                survey_data=sandbox_survey(rng, name),
            )
            db.session.add(volunteer)
            volunteers.append(volunteer)

        learners = []
        for name, placed, matched in _LEARNERS:
            learner = _with_password(Learner(
                username=_username(name), name=name, school_id=school.id, teacher_id=teacher.id,
                completed_survey=True, completed_map_test=True, map_test_deferred=not placed,
                survey_data=sandbox_survey(rng, name),
            ))
            db.session.add(learner)
            learners.append((learner, placed, matched))
        db.session.flush()

        for learner, placed, matched in learners:
            if placed:
                place_part_way(learner)
            if matched:
                learner.volunteer_match = volunteers[0]
                learner.is_matched = True
                volunteers[0].is_matched = True
                give_the_pair_a_history(teacher, volunteers[0], learner)
        get_or_create_invite_code(school)  # commits
        ids = {
            "school": school.id, "teacher": teacher.id, "volunteer": volunteers[0].id,
            "learner": learners[0][0].id,
        }
    session[SESSION_KEY] = ids
    return ids


def ensure_sandbox() -> School:
    """This browser's sandbox, made now if it has none.

    Returns:
        School: The visitor's own sandbox school.

    Raises:
        SandboxFull: It has none and `MAX_SANDBOXES` already exist.
    """
    school = current_sandbox()
    if school is None:
        create_sandbox()
        school = current_sandbox()
    assert school is not None  # create_sandbox just stored it in the session
    return school


def current_sandbox() -> School | None:
    """This browser's sandbox school, or None if it has none (or it is gone after a restart)."""
    from models import School

    ids = session.get(SESSION_KEY)
    if not isinstance(ids, dict) or not isinstance(ids.get("school"), int):
        return None
    school = db.session.get(School, ids["school"])
    if not is_sandbox_school(school):
        session.pop(SESSION_KEY, None)
        return None
    return school


def _sandbox_teacher(school: School) -> Teacher | None:
    from models import Teacher

    preferred_id = session.get(SESSION_KEY, {}).get("teacher")
    preferred = db.session.get(Teacher, preferred_id) if isinstance(preferred_id, int) else None
    if preferred is not None and preferred.school_id == school.id:
        return preferred
    return db.session.scalars(db.select(Teacher).filter_by(school_id=school.id).order_by(Teacher.id)).first()


def persona(school: School, role: str) -> User:
    """The sandbox's ready-made `learner`, `volunteer` or `teacher`, rebuilt if someone deleted it.

    Args:
        school (School): The visitor's sandbox.
        role (str): `learner`, `volunteer` or `teacher`.

    Returns:
        User: An onboarded account of that role in `school`.
    """
    from models import Learner, Teacher, Volunteer

    model = {"learner": Learner, "volunteer": Volunteer, "teacher": Teacher}[role]
    ids = session.get(SESSION_KEY, {})
    found = db.session.get(model, ids[role]) if isinstance(ids.get(role), int) else None
    if found is not None and found.school_id == school.id:
        return found
    if role == "teacher":
        found = _sandbox_teacher(school)
        if found is None:
            tag = secrets.token_hex(3)
            name = random.choice(_TEACHERS)
            found = Teacher(name=name, email=f"{_email_part(name)}-{tag}@{school.teacher_domain}",
                            google_sub=f"demo:teacher:{tag}", school_id=school.id)
            db.session.add(found)
    elif role == "volunteer":
        found = fresh_volunteer(school, onboarded=True)
    else:
        found = fresh_learner(school, survey=True, placement=True)
    db.session.commit()
    session[SESSION_KEY] = {**ids, role: found.id}
    return found


def fresh_learner(school: School, *, survey: bool, placement: bool) -> Learner:
    """A brand-new learner in `school`, on its teacher's roster, at the onboarding step asked for.

    Args:
        school (School): The visitor's sandbox.
        survey (bool): Whether the survey is already filled in.
        placement (bool): Whether the placement test is out of the way ("do it later").

    Returns:
        Learner: The new learner, added and flushed but not committed.
    """
    from models import Learner

    teacher = _sandbox_teacher(school)
    name = f"{random.choice(_NEW_NAMES)} {secrets.token_hex(1).upper()}"
    learner = _with_password(Learner(
        username=_username(name),
        name=name if survey else None, school_id=school.id, teacher_id=teacher.id if teacher else None,
        completed_survey=survey, survey_data=sandbox_survey(name=name) if survey else None,
        completed_map_test=placement, map_test_deferred=placement,
    ))
    db.session.add(learner)
    db.session.flush()
    return learner


def fresh_volunteer(school: School, *, onboarded: bool) -> Volunteer:
    """A brand-new volunteer in `school`, attached to its teacher.

    Args:
        school (School): The visitor's sandbox.
        onboarded (bool): Whether the survey is already filled in.

    Returns:
        Volunteer: The new volunteer, added and flushed but not committed.
    """
    from models import Volunteer

    teacher = _sandbox_teacher(school)
    tag = secrets.token_hex(3)
    name = f"{random.choice(_NEW_NAMES)} {tag[:2].upper()}"
    volunteer = Volunteer(
        name=name, email=f"volunteer-{tag}@{school.volunteer_domain}", google_sub=f"demo:volunteer:{tag}",
        school_id=school.id, teacher_id=teacher.id if teacher else None, match_capacity=2,
        completed_survey=onboarded, survey_data=sandbox_survey(name=name) if onboarded else None,
    )
    db.session.add(volunteer)
    db.session.flush()
    return volunteer
