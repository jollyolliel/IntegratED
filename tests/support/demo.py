"""A third app booted as the public demo, on its own throwaway SQLite file and bucket."""

from __future__ import annotations

import pytest


@pytest.fixture(scope="module")
def demo_app(app, tmp_path_factory):
    """`create_app()` under `APP_ENV=demo`, with its schema created and the shared content loaded.

    The session `app` is requested first so it has already been built as development.
    """
    from extensions import db, limiter
    from helpers.demo.sandbox import seed_demo
    from main import create_app
    from settings import REFUSED_IN_PREVIEW

    patch = pytest.MonkeyPatch()
    patch.setenv("APP_ENV", "demo")
    patch.setenv("PREVIEW_DATA_DIR", str(tmp_path_factory.mktemp("demo")))
    # A developer's .env has been loaded into this process, and the demo refuses to start beside it.
    for name in (*REFUSED_IN_PREVIEW, "GOOGLE_CLIENT_ID", "K_SERVICE"):
        patch.delenv(name, raising=False)
    try:
        application = create_app()
        application.config.update(TESTING=True)
        # init_app on the shared limiter switched it back on; the suite runs with it off.
        limiter.enabled = False
        with application.app_context():
            db.create_all()
            seed_demo()
        yield application
    finally:
        patch.undo()
        limiter.enabled = False


@pytest.fixture
def demo_client(demo_app):
    return demo_app.test_client()


@pytest.fixture
def other_demo_client(demo_app):
    """A second visitor, with a browser (and so a sandbox) of their own."""
    return demo_app.test_client()
