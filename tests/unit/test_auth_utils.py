import pytest

pytestmark = pytest.mark.unit


@pytest.fixture
def gated(app):
    """A throwaway blueprint gated to teachers, with one exempt route; `use` signs a user in."""
    from flask import Blueprint, Flask
    from flask_login import LoginManager, login_user

    from helpers.auth_utils import require_role

    gated_app = Flask(__name__)
    gated_app.config.update(SECRET_KEY="x", TESTING=True)
    manager = LoginManager(gated_app)
    users = {}
    manager.user_loader(lambda user_id: users.get(user_id))
    # The app's own login endpoint name, which the shared login manager redirects to.
    gated_app.add_url_rule("/login", "auth.login", lambda: "login")

    blueprint = Blueprint("area", __name__)
    blueprint.add_url_rule("/inside", "inside", lambda: "inside")
    blueprint.add_url_rule("/open", "open", lambda: "open")
    require_role(blueprint, "teacher", exempt={"area.open"})
    gated_app.register_blueprint(blueprint)

    @gated_app.route("/as/<user_id>")
    def sign_in_as(user_id):
        login_user(users[user_id])
        return "ok"

    client = gated_app.test_client()

    def use(user):
        users[str(user.id)] = user
        client.get(f"/as/{user.id}")
        return client

    return client, use


def test_require_role_lets_the_role_through(gated, teacher):
    _client, use = gated

    assert use(teacher).get("/inside").get_data(as_text=True) == "inside"


def test_require_role_refuses_another_role(gated, learner):
    _client, use = gated

    assert use(learner).get("/inside").status_code == 403


def test_require_role_sends_a_signed_out_visitor_to_login(gated):
    client, _use = gated

    response = client.get("/inside")

    assert response.status_code == 302
    assert response.headers["Location"].startswith("/login?next=")


def test_require_role_leaves_an_exempt_route_open(gated):
    client, _use = gated

    assert client.get("/open").get_data(as_text=True) == "open"


# ── usernames are one namespace across every role that signs in with one ─────


@pytest.mark.parametrize("role", ["learner", "administrator", "school_admin"])
def test_a_username_held_by_any_role_is_taken(db_session, role):
    from helpers.auth_utils import username_taken
    from tests.support import factories

    school = factories.make_school(db_session)
    make = {
        "learner": lambda: factories.make_learner(db_session, school, username="shared"),
        "administrator": lambda: factories.make_admin(db_session, username="shared"),
        "school_admin": lambda: factories.make_school_admin(db_session, school, username="shared"),
    }[role]
    holder = make()

    assert username_taken("shared")
    assert not username_taken("shared", exclude_id=holder.id)
    assert not username_taken("free")


@pytest.mark.parametrize("value", ["a b", " ab", "ab ", "a\tb", "a\nb", "a\u00a0b", "a\u3000b"])
def test_has_whitespace_spots_every_kind_of_space(value):
    from helpers.auth_utils import has_whitespace

    assert has_whitespace(value)


@pytest.mark.parametrize("value", ["", "ab", "Password1!", "a_b-c.d"])
def test_has_whitespace_is_false_without_spaces(value):
    from helpers.auth_utils import has_whitespace

    assert not has_whitespace(value)


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        ("staff.example.com", True),
        ("acs-athens.edu.gr", True),
        ("example", False),
        ("-bad.example.com", False),
        ("bad-.example.com", False),
        ("two..dots.com", False),
        ("example.c0m", False),
        ("ex ample.com", False),
        ("schoöl.com", False),
        ("0." * 5000 + "com", False),
    ],
)
def test_a_school_domain_must_look_like_one(value, ok):
    from helpers.auth_utils import _looks_like_domain

    assert _looks_like_domain(value) is ok
