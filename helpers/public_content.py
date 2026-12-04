"""Admin-edited copy for the public About page, cached per process (helpers/cache.py).

The admin routes that change it call `invalidate_about_content()`, so whoever
saved sees it at once; other instances catch up within `ABOUT_CONTENT_TTL`.
"""

from __future__ import annotations

from typing import Any, TypedDict

from extensions import db
from helpers.cache import cached, invalidate

__all__ = ["ABOUT_CONTENT_TTL", "AboutContent", "about_content", "invalidate_about_content"]

#: Seconds before a cached copy is read again — the same minute the page's own
#: `Cache-Control: max-age=60` already lets a browser keep it.
ABOUT_CONTENT_TTL = 60

_KEY = "about_content"


class AboutContent(TypedDict):
    """Team members as plain dicts (name, job, strengths, bio, image_url) and site copy by key."""

    team_members: list[dict[str, Any]]
    site_content: dict[str, str]


def about_content() -> AboutContent:
    """The About page's team roster and site copy.

    Returns:
        AboutContent: Plain data, never ORM rows, so it can outlive the request that loaded it.
    """
    return cached(_KEY, ABOUT_CONTENT_TTL, _load)


def invalidate_about_content() -> None:
    """Drop this process's copy after an admin changes a team member or the site copy."""
    invalidate(_KEY)


def _load() -> AboutContent:
    from models import SiteContent, TeamMember

    team = db.session.execute(
        db.select(TeamMember.name, TeamMember.job, TeamMember.strengths, TeamMember.bio, TeamMember.image_url)
        .order_by(TeamMember.id)
    ).mappings().all()
    copy = db.session.execute(db.select(SiteContent.key, SiteContent.value)).all()
    return AboutContent(team_members=[dict(member) for member in team], site_content=dict(copy))
