from xml.sax.saxutils import escape

from flask import current_app, make_response, url_for

from extensions import db
from models import Article, School
from routes.base import base_bp

# Every area that needs a login, plus the dev tools. Crawlers would only hit a
# login redirect there; the sitemap leaves them out too.
_DISALLOWED = (
    "/learner/", "/teacher/", "/volunteer/", "/school/", "/admin/",
    "/assistant/", "/api/", "/dev/", "/settings", "/_preview/",
)

# Public pages with no id in the URL, in sitemap order.
_STATIC_ENDPOINTS = (
    "base.home", "base.about", "base.schools", "base.articles_list",
    "base.donations", "base.terms", "base.privacy",
)

_CACHE_CONTROL = "public, max-age=3600"


def _absolute(endpoint: str, **values) -> str:
    """An absolute URL. Cloud Run's proxy is trusted only for the client
    address, so outside development the scheme is set to https by hand."""
    scheme = "http" if current_app.config["SETTINGS"].is_development else "https"
    return url_for(endpoint, _external=True, _scheme=scheme, **values)


@base_bp.route("/robots.txt")
def robots_txt():
    """Points crawlers at the sitemap and away from signed-in areas; a preview turns them all away."""
    if current_app.config["SETTINGS"].is_preview:
        lines = ["User-agent: *", "Disallow: /"]
    else:
        lines = ["User-agent: *", *(f"Disallow: {path}" for path in _DISALLOWED), "",
                 f"Sitemap: {_absolute('base.sitemap_xml')}"]
    response = make_response("\n".join(lines) + "\n")
    response.mimetype = "text/plain"
    response.headers["Cache-Control"] = _CACHE_CONTROL
    return response


@base_bp.route("/sitemap.xml")
def sitemap_xml():
    """Every public page: the fixed ones, each school's page and each News article."""
    entries = [(_absolute(endpoint), None) for endpoint in _STATIC_ENDPOINTS]
    school_ids = db.session.scalars(db.select(School.id).order_by(School.id)).all()
    entries += [(_absolute("base.school_detail", id=school_id), None) for school_id in school_ids]
    articles = db.session.execute(db.select(Article.id, Article.created_at).order_by(Article.id)).all()
    entries += [(_absolute("base.article_detail", id=article_id), created_at.date().isoformat())
                for article_id, created_at in articles]

    urls = "".join(
        f"<url><loc>{escape(loc)}</loc>{f'<lastmod>{lastmod}</lastmod>' if lastmod else ''}</url>"
        for loc, lastmod in entries
    )
    body = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    response = make_response(body)
    response.mimetype = "application/xml"
    response.headers["Cache-Control"] = _CACHE_CONTROL
    return response
