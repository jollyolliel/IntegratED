"""robots.txt and sitemap.xml: search engines get the public pages and nothing behind a login."""

from xml.etree import ElementTree

import pytest

from tests.support.app import use_environment
from tests.support.factories import make_admin, make_article, make_school

pytestmark = pytest.mark.web

_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def _sitemap_locs(client) -> list[str]:
    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    assert response.mimetype == "application/xml"
    root = ElementTree.fromstring(response.data)
    return [loc.text or "" for loc in root.findall("sm:url/sm:loc", _NS)]


def test_the_sitemap_lists_the_public_pages_as_absolute_urls(client, db_session):
    locs = _sitemap_locs(client)

    paths = {loc.removeprefix("http://localhost") for loc in locs}
    assert {"/", "/about", "/schools", "/news", "/donations", "/terms", "/privacy"} <= paths
    assert all(loc.startswith("http://localhost/") for loc in locs)


def test_the_sitemap_lists_every_school_and_article(client, db_session):
    school = make_school(db_session)
    article = make_article(db_session, make_admin(db_session))

    paths = {loc.removeprefix("http://localhost") for loc in _sitemap_locs(client)}

    assert f"/schools/{school.id}" in paths
    assert f"/news/{article.id}" in paths


def test_the_sitemap_leaves_out_signed_in_and_dev_pages(client, db_session):
    locs = _sitemap_locs(client)

    for prefix in ("/learner", "/teacher", "/volunteer", "/school/", "/admin", "/assistant", "/api", "/dev", "/settings"):
        assert not any(loc.removeprefix("http://localhost").startswith(prefix) for loc in locs), prefix


def test_the_sitemap_uses_https_outside_development(client, db_session, app, monkeypatch):
    use_environment(app, monkeypatch, "production")

    locs = _sitemap_locs(client)

    assert locs and all(loc.startswith("https://") for loc in locs)


def test_robots_points_at_the_sitemap_and_keeps_crawlers_out_of_signed_in_areas(client, db_session):
    response = client.get("/robots.txt")

    assert response.status_code == 200
    assert response.mimetype == "text/plain"
    body = response.get_data(as_text=True)
    assert "Sitemap: http://localhost/sitemap.xml" in body
    for path in ("/learner/", "/teacher/", "/volunteer/", "/school/", "/admin/", "/assistant/", "/api/", "/dev/", "/settings"):
        assert f"Disallow: {path}" in body
    assert "Disallow: /\n" not in body


def test_robots_and_sitemap_are_cacheable(client, db_session):
    for path in ("/robots.txt", "/sitemap.xml"):
        assert client.get(path).headers["Cache-Control"].startswith("public")


def test_a_preview_asks_crawlers_to_stay_out_entirely(client, db_session, app, monkeypatch):
    use_environment(app, monkeypatch, "preview")

    body = client.get("/robots.txt").get_data(as_text=True)

    assert "Disallow: /\n" in body
    assert "Sitemap:" not in body
