"""`APP_ENV=demo` is public and signs people in without a password, so like a preview it must
refuse to start beside anything real, and only as the `demo` Cloud Run service."""

import pytest

from settings import (
    ALLOWED_IN_DEMO,
    REFUSED_IN_PREVIEW,
    Environment,
    Settings,
    SettingsError,
)

pytestmark = pytest.mark.unit


def _demo(**extra):
    return Settings.from_env({"APP_ENV": "demo", **extra})


def test_a_bare_demo_starts_with_nothing_configured():
    settings = _demo()
    assert settings.env is Environment.DEMO
    assert settings.is_demo and settings.is_sandboxed
    assert not (settings.is_preview or settings.is_production or settings.is_development)
    assert not settings.analytics_enabled
    assert not settings.tts_enabled


def test_a_preview_is_sandboxed_too_but_not_a_demo():
    settings = Settings.from_env({"APP_ENV": "preview"})
    assert settings.is_sandboxed and not settings.is_demo


@pytest.mark.parametrize("env", ["development", "production"])
def test_real_environments_are_not_sandboxed(env):
    environ = {"APP_ENV": env, "SECRET_KEY": "k"}
    if env == "production":
        environ |= {
            "GOOGLE_CLIENT_ID": "i", "GOOGLE_CLIENT_SECRET": "s", "DATABASE_URL": "postgresql://x/y",
            "GCS_BUCKET_NAME": "b",
        }
    settings = Settings.from_env(environ)
    assert not settings.is_sandboxed and not settings.is_demo


def test_each_demo_boot_makes_its_own_secret_key():
    assert _demo().secret_key != _demo().secret_key


@pytest.mark.parametrize("name", [name for name in REFUSED_IN_PREVIEW if name not in ALLOWED_IN_DEMO])
def test_any_real_credential_stops_the_demo(name):
    with pytest.raises(SettingsError, match=name) as error:
        _demo(**{name: "leak-me-not"})
    assert "leak-me-not" not in str(error.value)


@pytest.mark.parametrize("service", ["integrated", "main", "pr-1", "demo-2", "demo\n"])
def test_only_the_demo_service_may_run_the_demo(service):
    with pytest.raises(SettingsError, match="K_SERVICE"):
        _demo(K_SERVICE=service)


@pytest.mark.parametrize("service", ["demo", ""])
def test_the_demo_service_starts(service):
    assert _demo(K_SERVICE=service).is_demo


def test_a_preview_service_name_cannot_run_the_demo_and_vice_versa():
    with pytest.raises(SettingsError):
        Settings.from_env({"APP_ENV": "preview", "K_SERVICE": "demo"})


def test_the_demo_entrypoint_refuses_any_other_environment():
    from pathlib import Path

    script = (Path(__file__).resolve().parents[2] / "entrypoint-demo.sh").read_text(encoding="utf-8")
    guard = script.split("flask db upgrade")[0]
    assert 'if [ "$APP_ENV" != "demo" ]' in guard and "exit 1" in guard
    assert "flask seed-demo" in script


def test_the_demo_takes_its_own_ai_voice_and_stripe_test_keys():
    settings = _demo(
        GEMINI_AISTUDIO_API_KEY="g", ELEVEN_API_KEY="e", STRIPE_SECRET_KEY="sk_test_abc", TTS_ENABLED="true",
    )
    assert settings.gemini_api_key == "g"
    assert settings.eleven_api_key == "e"
    assert settings.stripe_secret_key == "sk_test_abc"
    assert settings.tts_enabled


def test_the_demo_voices_nothing_without_an_elevenlabs_key():
    assert not _demo(TTS_ENABLED="true").tts_enabled


@pytest.mark.parametrize("key", ["sk_live_abc", "rk_live_abc", "whatever"])
def test_the_demo_refuses_a_stripe_key_that_is_not_a_test_key(key):
    with pytest.raises(SettingsError, match="STRIPE_SECRET_KEY") as error:
        _demo(STRIPE_SECRET_KEY=key)
    assert key not in str(error.value)


@pytest.mark.parametrize("name", ALLOWED_IN_DEMO)
def test_a_preview_still_refuses_the_keys_the_demo_takes(name):
    with pytest.raises(SettingsError, match=name):
        Settings.from_env({"APP_ENV": "preview", name: "sk_test_x"})
