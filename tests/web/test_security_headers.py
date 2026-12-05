"""Headers every response carries, and the cookie flags production needs."""

import pytest

from tests.support.app import use_environment

pytestmark = pytest.mark.web


def test_every_response_refuses_framing_and_content_sniffing(client, db_session):
    response = client.get("/about")

    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert "frame-ancestors 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_development_sends_no_https_only_header(client, db_session):
    assert "Strict-Transport-Security" not in client.get("/about").headers


def test_production_tells_browsers_to_use_https_only(app, client, db_session, monkeypatch):
    use_environment(app, monkeypatch, "production")

    assert client.get("/about").headers["Strict-Transport-Security"].startswith("max-age=")


@pytest.mark.parametrize(("env", "secure"), [("production", True), ("development", False), ("preview", False)])
def test_session_cookies_are_https_only_in_production(env, secure):
    from helpers.security_headers import cookie_config
    from settings import Settings

    environ = {"APP_ENV": env} if env == "preview" else {"APP_ENV": env, "SECRET_KEY": "x"}
    if env == "production":
        environ |= {"GOOGLE_CLIENT_ID": "id", "GOOGLE_CLIENT_SECRET": "secret",
                    "DATABASE_URL": "postgresql://db/x", "GCS_BUCKET_NAME": "bucket"}
    settings = Settings.from_env(environ)

    assert cookie_config(settings) == {"SESSION_COOKIE_SECURE": secure, "REMEMBER_COOKIE_SECURE": secure}
