"""The public demo's contract: anyone can try every role without a code or a password, each visitor
plays in a sandbox of their own that no other visitor can reach, nothing real is reachable, and
none of it exists outside demo mode."""

from __future__ import annotations

from typing import Any

import pytest

pytestmark = pytest.mark.web

STARTS = [
    ("learner", "signup"),
    ("learner", "survey"),
    ("learner", "map"),
    ("learner", "dashboard"),
    ("volunteer", "signup"),
    ("volunteer", "survey"),
    ("volunteer", "dashboard"),
    ("teacher", "signup"),
    ("teacher", "dashboard"),
]


def _user_id(client) -> int | None:
    with client.session_transaction() as session:
        value = session.get("_user_id")
    return int(value) if value else None


def _sandbox(client) -> dict[str, Any]:
    """This browser's sandbox ids; `{}` when it has none."""
    with client.session_transaction() as session:
        return session.get("demo_sandbox") or {}


def _with_settings(demo_app, monkeypatch, **changes) -> None:
    from dataclasses import replace

    monkeypatch.setitem(demo_app.config, "SETTINGS", replace(demo_app.config["SETTINGS"], **changes))


def _start(client, role: str, mode: str = "dashboard"):
    return client.post("/demo/start", data={"role": role, "mode": mode})


def _get(demo_app, model, row_id) -> Any:
    from extensions import db

    with demo_app.app_context():
        row = db.session.get(model, row_id)
        if row is not None:
            db.session.expunge(row)
        return row


# --- Only in demo mode -------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/demo/", "/demo/google"])
def test_the_demo_pages_do_not_exist_outside_the_demo(client, path):
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("path", ["/demo/start", "/demo/skip", "/demo/pair", "/demo/google", "/demo/exit"])
def test_the_demo_actions_do_not_exist_outside_the_demo(client, path):
    assert client.post(path, data={"role": "teacher", "mode": "dashboard"}).status_code == 404


def test_a_normal_app_has_no_demo_dock(client):
    response = client.get("/about")
    assert b"demo-dock" not in response.data
    assert "X-Robots-Tag" not in response.headers


def test_seeding_the_demo_refuses_outside_the_demo(app):
    from helpers.demo.sandbox import seed_demo

    with app.app_context(), pytest.raises(RuntimeError):
        seed_demo()


# --- The hub and the dock ----------------------------------------------------------------------


def test_the_hub_offers_every_role_and_needs_no_sign_in(demo_client):
    response = demo_client.get("/demo/")
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    for role, mode in STARTS:
        assert f'value="{role}"' in page
        assert f'value="{mode}"' in page


def test_every_page_carries_the_dock_and_is_hidden_from_search(demo_client):
    response = demo_client.get("/about")
    page = response.get_data(as_text=True)
    assert page.count('id="demo-dock"') == 1
    assert response.headers["X-Robots-Tag"] == "noindex"


def test_the_preview_and_dev_sign_ins_stay_closed(demo_client):
    assert demo_client.get("/_preview/").status_code == 404
    assert demo_client.get("/_preview/enter?as=admin").status_code == 404
    assert demo_client.get("/dev/login-as?type=administrator").status_code == 404
    assert demo_client.get("/dev/google-sign-in").status_code == 404


# --- Starting as each role ---------------------------------------------------------------------


@pytest.mark.parametrize(("role", "mode"), STARTS)
def test_every_start_lands_on_a_working_page(demo_client, role, mode):
    response = _start(demo_client, role, mode)
    assert response.status_code == 302

    landed = demo_client.get(response.headers["Location"], follow_redirects=True)

    assert landed.status_code == 200
    assert _sandbox(demo_client)


@pytest.mark.parametrize(("role", "mode"), [("teacher", "survey"), ("admin", "dashboard"),
                                            ("administrator", "dashboard"), ("school_admin", "dashboard"),
                                            ("learner", "admin"), ("", "")])
def test_only_the_offered_starts_are_accepted(demo_client, role, mode):
    assert _start(demo_client, role, mode).status_code == 400
    assert _user_id(demo_client) is None


def test_start_is_post_only_and_same_site(demo_client):
    assert demo_client.get("/demo/start?role=teacher&mode=dashboard").status_code == 405
    response = demo_client.post("/demo/start", data={"role": "teacher", "mode": "dashboard"},
                                headers={"Origin": "https://evil.example"})
    assert response.status_code == 403


def test_switching_role_stays_in_the_same_sandbox(demo_app, demo_client):
    from models import Learner, Teacher, Volunteer

    _start(demo_client, "learner")
    learner = _get(demo_app, Learner, _user_id(demo_client))
    _start(demo_client, "volunteer")
    volunteer = _get(demo_app, Volunteer, _user_id(demo_client))
    _start(demo_client, "teacher")
    teacher = _get(demo_app, Teacher, _user_id(demo_client))

    assert learner.school_id == volunteer.school_id == teacher.school_id == _sandbox(demo_client)["school"]
    assert learner.teacher_id == volunteer.teacher_id == teacher.id


def test_the_sandbox_teacher_has_people_to_match(demo_app, demo_client):
    from extensions import db
    from models import Learner, Volunteer

    _start(demo_client, "teacher")
    school_id = _sandbox(demo_client)["school"]
    with demo_app.app_context():
        unmatched = db.session.scalar(
            db.select(db.func.count()).select_from(Learner).where(Learner.school_id == school_id,
                                                                  Learner.volunteer_id.is_(None)))
        free = db.session.scalars(db.select(Volunteer).where(Volunteer.school_id == school_id)).all()
    assert unmatched >= 3
    assert any(volunteer.open_slots for volunteer in free)
    assert demo_client.get("/teacher/people").status_code == 200


def test_the_dock_shows_the_sandbox_invite_code(demo_app, demo_client):
    from models import School

    _start(demo_client, "learner", "signup")
    school = _get(demo_app, School, _sandbox(demo_client)["school"])

    page = demo_client.get("/register").get_data(as_text=True)

    assert school.invite_code and school.invite_code in page


def test_a_fresh_visitor_gets_a_sandbox_and_its_code_for_the_sign_up_form(demo_app, demo_client):
    from models import School

    first = demo_client.post("/demo/sandbox")
    again = demo_client.post("/demo/sandbox")

    school = _get(demo_app, School, _sandbox(demo_client)["school"])
    assert first.status_code == 200
    assert first.get_json() == {"code": school.invite_code}
    assert again.get_json() == first.get_json()


def test_the_sandbox_route_is_post_only(demo_client):
    assert demo_client.get("/demo/sandbox").status_code == 405


def test_the_sign_up_form_takes_the_sandbox_code(demo_app, demo_client):
    code = demo_client.post("/demo/sandbox").get_json()["code"]

    response = demo_client.post("/validate-invite", json={"invite_code": code})

    assert response.status_code == 200
    assert response.get_json().get("valid") is True


def test_the_demo_shows_its_source_code_and_contact_address(demo_app, demo_client, monkeypatch):
    # A developer's .env may set its own CONTACT_EMAIL / GITHUB_REPO_URL; the deploy sets neither.
    _with_settings(demo_app, monkeypatch, contact_email="", github_repo_url="")
    for path in ("/demo/", "/register"):
        page = demo_client.get(path).get_data(as_text=True)
        assert "https://github.com/jollyolliel/IntegratED" in page
        assert "mailto:contact@integratedlearning.gr" in page


def test_every_public_demo_school_has_a_picture(demo_app):
    from pathlib import Path

    from extensions import db
    from helpers.demo.sandbox import public_school_filters
    from models import School

    with demo_app.app_context():
        schools = db.session.scalars(db.select(School).where(*public_school_filters())).all()
        assert len(schools) >= 3
        static = Path(demo_app.static_folder or "")
        for school in schools:
            assert school.image_path and (static / school.image_path).is_file(), school.name


# --- Each visitor is walled off from every other ------------------------------------------------


def test_two_visitors_get_two_sandboxes(demo_client, other_demo_client):
    _start(demo_client, "teacher")
    _start(other_demo_client, "teacher")
    assert _sandbox(demo_client)["school"] != _sandbox(other_demo_client)["school"]
    assert _user_id(demo_client) != _user_id(other_demo_client)


def test_a_teacher_cannot_open_another_visitors_learner(demo_client, other_demo_client):
    _start(other_demo_client, "learner")
    their_learner = _user_id(other_demo_client)
    _start(demo_client, "teacher")

    assert demo_client.get(f"/teacher/learners/{their_learner}").status_code in (403, 404)


def test_the_dock_actions_refuse_a_user_outside_the_visitors_sandbox(demo_client, other_demo_client):
    _start(demo_client, "learner", "survey")
    _start(other_demo_client, "learner", "survey")
    theirs = _user_id(other_demo_client)
    # Sign this browser in as the other visitor's learner, as a guessed password would.
    with demo_client.session_transaction() as session:
        session["_user_id"] = str(theirs)
        session["_fresh"] = True

    assert demo_client.post("/demo/skip", data={"to": "dashboard"}).status_code == 403


def test_the_dock_actions_need_a_sandbox_user(demo_client):
    response = demo_client.post("/demo/skip", data={"to": "dashboard"})
    assert response.status_code in (302, 401, 403)
    assert demo_client.post("/demo/pair").status_code in (302, 401, 403)


def test_no_administrator_or_school_admin_is_ever_made(demo_app, demo_client, other_demo_client):
    from extensions import db
    from models import Administrator, SchoolAdmin

    for client in (demo_client, other_demo_client):
        for role, mode in STARTS:
            _start(client, role, mode)
    with demo_app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Administrator)) == 0
        assert db.session.scalar(db.select(db.func.count()).select_from(SchoolAdmin)) == 0


def test_the_public_school_list_hides_sandboxes(demo_app, demo_client):
    from models import School

    _start(demo_client, "teacher")
    school = _get(demo_app, School, _sandbox(demo_client)["school"])

    assert school.name not in demo_client.get("/schools").get_data(as_text=True)


def test_the_donations_page_lists_no_visitors_sandbox(demo_app, demo_client, other_demo_client):
    from models import School

    _start(other_demo_client, "teacher")
    theirs = _get(demo_app, School, _sandbox(other_demo_client)["school"])

    page = demo_client.get("/donations").get_data(as_text=True)

    assert theirs.name not in page
    assert "IntegratED Demo School" in page


def test_another_visitors_school_page_is_not_found(demo_app, demo_client, other_demo_client):
    _start(other_demo_client, "teacher")
    _start(demo_client, "teacher")

    assert demo_client.get(f"/schools/{_sandbox(other_demo_client)['school']}").status_code == 404
    assert demo_client.get(f"/schools/{_sandbox(demo_client)['school']}").status_code == 200


def test_new_sandboxes_stop_at_the_cap(demo_app, other_demo_client, monkeypatch):
    from helpers.demo import sandbox

    monkeypatch.setattr(sandbox, "MAX_SANDBOXES", 0)

    response = _start(other_demo_client, "teacher")

    assert response.status_code == 302
    assert _user_id(other_demo_client) is None
    assert not _sandbox(other_demo_client)


# --- Skipping onboarding and pairing -----------------------------------------------------------


def test_a_learner_can_skip_the_survey_to_the_placement_map(demo_app, demo_client):
    from models import Learner

    _start(demo_client, "learner", "survey")

    response = demo_client.post("/demo/skip", data={"to": "map"})

    assert response.headers["Location"].endswith("/learner/map-intro")
    learner = _get(demo_app, Learner, _user_id(demo_client))
    assert learner.completed_survey and learner.survey_data and learner.name
    assert learner.onboarding_step == "placement"


def test_a_learner_can_skip_straight_to_their_page(demo_app, demo_client):
    from models import Learner

    _start(demo_client, "learner", "survey")

    response = demo_client.post("/demo/skip", data={"to": "dashboard"})

    assert response.headers["Location"].endswith("/learner/")
    assert _get(demo_app, Learner, _user_id(demo_client)).onboarding_step is None
    assert demo_client.get("/learner/").status_code == 200


def test_a_volunteer_can_skip_the_survey(demo_app, demo_client):
    from models import Volunteer

    _start(demo_client, "volunteer", "survey")

    response = demo_client.post("/demo/skip", data={"to": "dashboard"})

    assert response.headers["Location"].endswith("/volunteer/")
    assert _get(demo_app, Volunteer, _user_id(demo_client)).completed_survey


@pytest.mark.parametrize("to", ["", "admin", "https://evil.example"])
def test_skip_only_goes_where_it_is_told(demo_client, to):
    _start(demo_client, "learner", "survey")
    assert demo_client.post("/demo/skip", data={"to": to}).status_code == 400


def test_a_volunteer_can_pair_themselves_with_a_learner(demo_app, demo_client):
    from extensions import db
    from models import Volunteer

    _start(demo_client, "volunteer", "survey")
    demo_client.post("/demo/skip", data={"to": "dashboard"})

    response = demo_client.post("/demo/pair")

    assert response.status_code == 302
    with demo_app.app_context():
        volunteer = db.session.get(Volunteer, _user_id(demo_client))
        assert volunteer is not None
        assert len(volunteer.learner_matches) == 1
        assert volunteer.learner_matches[0].school_id == volunteer.school_id


def test_a_learner_can_pair_themselves_with_a_volunteer(demo_app, demo_client):
    from extensions import db
    from models import Learner

    _start(demo_client, "learner", "survey")
    demo_client.post("/demo/skip", data={"to": "dashboard"})

    demo_client.post("/demo/pair")

    with demo_app.app_context():
        learner = db.session.get(Learner, _user_id(demo_client))
        assert learner is not None and learner.volunteer_match is not None
        assert learner.volunteer_match.school_id == learner.school_id


def test_a_teacher_has_nobody_to_pair_with(demo_client):
    _start(demo_client, "teacher")
    assert demo_client.post("/demo/pair").status_code == 400


# --- Signing up without a code or Google -------------------------------------------------------


def test_a_learner_signs_up_into_the_sandbox(demo_app, demo_client):
    from models import Learner, School

    _start(demo_client, "learner", "signup")
    assert _user_id(demo_client) is None
    code = _get(demo_app, School, _sandbox(demo_client)["school"]).invite_code

    response = demo_client.post("/register", json={"username": "demo-signup-amal", "password": "Password1",
                                                   "invite_code": code})

    assert response.headers["Location"].endswith("/learner/survey")
    learner = _get(demo_app, Learner, _user_id(demo_client))
    assert learner.school_id == _sandbox(demo_client)["school"]


def test_google_sign_in_opens_the_demo_stand_in(demo_client):
    response = demo_client.get("/login/google")
    assert response.headers["Location"].endswith("/demo/google")
    assert demo_client.get("/demo/google").status_code == 200


def test_a_volunteer_signs_up_through_the_stand_in(demo_app, demo_client):
    from models import School, Volunteer

    _start(demo_client, "volunteer", "signup")
    code = _get(demo_app, School, _sandbox(demo_client)["school"]).invite_code
    demo_client.post("/start-volunteer-register", data={"invite_code": code})

    response = demo_client.post("/demo/google", data={"role": "volunteer", "name": "Maya Tester"})

    assert response.headers["Location"].endswith("/volunteer/survey")
    volunteer = _get(demo_app, Volunteer, _user_id(demo_client))
    assert volunteer.name == "Maya Tester"
    assert volunteer.school_id == _sandbox(demo_client)["school"]


def test_a_teacher_signs_up_through_the_stand_in(demo_app, demo_client):
    from models import Teacher

    _start(demo_client, "teacher", "signup")

    response = demo_client.post("/demo/google", data={"role": "teacher", "name": "Mr Tester"})

    assert response.headers["Location"].endswith("/teacher/")
    teacher = _get(demo_app, Teacher, _user_id(demo_client))
    assert teacher.school_id == _sandbox(demo_client)["school"]


def test_the_stand_in_never_signs_in_as_an_email_the_browser_names(demo_app, demo_client, other_demo_client):
    from models import Teacher

    _start(other_demo_client, "teacher")
    theirs = _get(demo_app, Teacher, _user_id(other_demo_client))

    demo_client.post("/demo/google", data={"role": "teacher", "name": "x", "email": theirs.email})

    assert _user_id(demo_client) != theirs.id


@pytest.mark.parametrize("role", ["", "administrator", "learner"])
def test_the_stand_in_only_makes_teachers_and_volunteers(demo_client, role):
    assert demo_client.post("/demo/google", data={"role": role, "name": "x"}).status_code == 400


# --- Nothing real, nothing shared --------------------------------------------------------------


def test_worksheet_uploads_are_off(demo_client):
    import io

    _start(demo_client, "teacher")
    response = demo_client.post("/teacher/worksheets/upload", data={
        "file": (io.BytesIO(b"# hi"), "sheet.md"), "title": "Mine", "subject": "English",
    }, content_type="multipart/form-data")

    assert response.status_code in (302, 403)
    from extensions import db
    from models import Worksheet

    with demo_client.application.app_context():
        assert db.session.scalar(db.select(Worksheet).filter_by(title="Mine")) is None


def test_donating_says_unavailable_without_calling_stripe(demo_client, monkeypatch):
    import stripe

    def _fail(**kwargs):
        raise AssertionError("the demo must not call Stripe without a test key")

    monkeypatch.setattr(stripe.checkout.Session, "create", _fail)

    response = demo_client.post("/donations", data={"amount": "5", "school": "Anything"})

    assert response.status_code == 302


def test_donating_opens_stripe_test_checkout_when_the_demo_has_a_test_key(demo_app, demo_client, monkeypatch):
    from types import SimpleNamespace

    import stripe

    _with_settings(demo_app, monkeypatch, stripe_secret_key="sk_test_demo")
    calls = []

    def _create(**kwargs):
        calls.append((stripe.api_key, kwargs))
        return SimpleNamespace(url="https://checkout.stripe.com/c/pay/cs_test_123")

    monkeypatch.setattr(stripe.checkout.Session, "create", _create)

    response = demo_client.post("/donations", data={"amount": "5", "school": "IntegratED Demo School"})

    assert response.status_code == 303
    assert response.headers["Location"] == "https://checkout.stripe.com/c/pay/cs_test_123"
    assert calls and calls[0][0] == "sk_test_demo"


def test_the_donations_page_says_it_is_stripe_test_mode(demo_app, demo_client, monkeypatch):
    _with_settings(demo_app, monkeypatch, stripe_secret_key="sk_test_demo")

    page = demo_client.get("/donations").get_data(as_text=True)

    assert "4242 4242 4242 4242" in page


def test_the_assistant_answers_from_a_script_without_a_key(demo_client):
    _start(demo_client, "teacher")

    stream = demo_client.post("/assistant/message", data={"message": "who could I match?"}).get_data(as_text=True)

    assert "scripted" in stream
    assert '"type": "error"' not in stream


def test_the_assistant_is_the_real_model_when_the_demo_has_a_key(demo_app, monkeypatch):
    from helpers.ai.registry import get_provider
    from helpers.ai.scripted import ScriptedProvider

    _with_settings(demo_app, monkeypatch, gemini_api_key="g")
    with demo_app.app_context():
        assert not isinstance(get_provider(), ScriptedProvider)


def test_each_visitor_gets_a_ration_of_assistant_messages(demo_app, demo_client, other_demo_client, monkeypatch):
    from helpers.demo import quota
    from routes import assistant

    turns = []

    def _turn(teacher_id, conversation_id, text, lang):
        turns.append(text)
        yield {"type": "text", "text": "ok"}
        yield {"type": "done"}

    monkeypatch.setattr(assistant.loop, "run_turn", _turn)
    monkeypatch.setattr(quota, "PER_SANDBOX", 2)
    quota.reset()
    _start(demo_client, "teacher")
    _start(other_demo_client, "teacher")

    for _ in range(2):
        demo_client.post("/assistant/message", data={"message": "hi"}).get_data()
    refused = demo_client.post("/assistant/message", data={"message": "one more"}).get_data(as_text=True)
    theirs = other_demo_client.post("/assistant/message", data={"message": "hi"}).get_data(as_text=True)

    assert turns == ["hi", "hi", "hi"]
    assert '"type": "error"' in refused and '"type": "done"' in refused
    assert '"type": "error"' not in theirs


def test_the_whole_demo_shares_a_daily_assistant_cap(demo_app, demo_client, other_demo_client, monkeypatch):
    from helpers.demo import quota
    from routes import assistant

    monkeypatch.setattr(assistant.loop, "run_turn", lambda *args: iter([{"type": "done"}]))
    monkeypatch.setattr(quota, "PER_DAY", 1)
    quota.reset()
    _start(demo_client, "teacher")
    _start(other_demo_client, "teacher")

    demo_client.post("/assistant/message", data={"message": "hi"}).get_data()
    refused = other_demo_client.post("/assistant/message", data={"message": "hi"}).get_data(as_text=True)

    assert '"type": "error"' in refused


def test_exit_signs_out_and_forgets_the_sandbox(demo_client):
    _start(demo_client, "teacher")

    response = demo_client.post("/demo/exit")

    assert response.status_code == 302
    assert _user_id(demo_client) is None
    assert not _sandbox(demo_client)
