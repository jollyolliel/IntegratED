"""Static files: `url_for` adds the content's hash, and only a request carrying the current one is
cached for good. Everything else revalidates."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest
from flask import url_for

from tests.support.auth import login_as

pytestmark = pytest.mark.web

ROOT = Path(__file__).resolve().parents[2]
FOR_GOOD = "public, max-age=31536000, immutable"


def static_url(app, filename: str) -> str:
    with app.test_request_context():
        return url_for("static", filename=filename)


def test_a_static_url_carries_the_files_content_hash(app):
    content = (ROOT / "static/svg/book.svg").read_bytes()

    assert static_url(app, "svg/book.svg") == f"/static/svg/book.svg?v={hashlib.sha256(content).hexdigest()[:8]}"


@pytest.mark.parametrize("filename", [
    "svg/no-such-file.svg",
    "svg/",
    "../main.py",
    # The stylesheet's @font-face asks for a font by its bare path: a hashed preload would
    # download each font twice.
    "fonts/nunito-latin.woff2",
])
def test_no_hash_for_a_missing_file_a_folder_or_a_font(app, filename):
    assert "?v=" not in static_url(app, filename)


def test_the_current_hash_is_cached_for_good_without_touching_cookies(app, client, db_session, teacher):
    login_as(client, teacher)

    response = client.get(static_url(app, "svg/book.svg"))

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == FOR_GOOD
    # A browser keys its cache on what Vary names, and analytics cookies change constantly.
    assert "Cookie" not in response.headers.get("Vary", "")
    assert "Set-Cookie" not in response.headers


def test_revalidating_the_current_hash_keeps_it_cached_for_good(app, client):
    url = static_url(app, "svg/book.svg")
    etag = client.get(url).headers["ETag"]

    response = client.get(url, headers={"If-None-Match": etag})

    assert response.status_code == 304
    assert response.headers["Cache-Control"] == FOR_GOOD


@pytest.mark.parametrize("query", ["", "?v=", "?v=00000000"])
def test_no_hash_or_a_stale_one_revalidates(client, query):
    response = client.get(f"/static/svg/book.svg{query}")

    assert response.headers["Cache-Control"] == "no-cache"


def test_a_missing_file_is_not_cached_for_good(client):
    response = client.get("/static/svg/no-such-file.svg?v=00000000")

    assert response.status_code == 404
    assert "immutable" not in response.headers.get("Cache-Control", "")


def test_an_edited_file_gets_a_new_hash_without_a_restart(app, client, monkeypatch, tmp_path):
    monkeypatch.setattr(app, "static_folder", str(tmp_path))
    sheet = tmp_path / "a.css"
    sheet.write_text("a{}")
    old = static_url(app, "a.css")

    sheet.write_text("a{color:red}")

    assert static_url(app, "a.css") != old
    assert client.get(old).headers["Cache-Control"] == "no-cache"


@pytest.mark.parametrize("path", ["/", "/schools", "/about", "/donations", "/learner/"])
def test_every_static_file_a_page_names_is_hashed(client, db_session, learner, path):
    if path == "/learner/":
        learner.completed_survey = learner.completed_map_test = True
        db_session.commit()
        login_as(client, learner)
    response = client.get(path)
    assert response.status_code == 200

    urls = re.findall(r'="(/static/[^"#]*)', response.get_data(as_text=True))

    assert urls
    unhashed = {u for u in urls if "?v=" not in u and not u.startswith("/static/fonts/")}
    if not (ROOT / "static/css/tailwind.css").exists():
        unhashed.discard("/static/css/tailwind.css")  # built, not committed: CI has no file to hash
    assert unhashed == set()


def test_no_template_builds_a_static_url_from_a_folder():
    """A folder has no hash, so everything appended to it would be fetched again on every page."""
    bad = [
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "templates").rglob("*.jx")
        if re.search(r"""url_for\(\s*['"]static['"]\s*,\s*filename\s*=\s*['"][^'"]*/['"]\s*\)""", path.read_text("utf-8"))
    ]

    assert bad == []
