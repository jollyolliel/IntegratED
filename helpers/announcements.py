"""Feature announcement popups: reading the admin form, going live, and per-user targeting.

Administrators author announcements at /admin/announcements (`routes/administrator/announcements.py`).
An announcement goes live when it is given a `live_seq`, the next place in go-live order: at once
for "publish now", or on the first dashboard load after its `publish_at` for a scheduled one. See
`docs/ui-design/page-behaviour.md` for the popup itself and ADR 0003 for the dismissal mark.
"""

import html
import logging
import re
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import nh3
from markupsafe import Markup, escape
from sqlalchemy.exc import IntegrityError
from werkzeug.datastructures import MultiDict

from extensions import db
from helpers.analytics import capture_event
from helpers.utils import utcnow_naive
from models import FeatureAnnouncement, School, User

__all__ = [
    "BODY_TAGS",
    "LAYOUTS",
    "PROGRAMME_TZ",
    "ROLES",
    "AnnouncementForm",
    "activate_due_announcements",
    "announcement_body",
    "clean_body_html",
    "get_pending_announcement",
    "go_live",
    "local_time",
    "make_uid",
    "next_live_seq",
    "read_announcement_form",
]

logger = logging.getLogger(__name__)

#: The popup layouts `components/feature_announcement.jx` draws.
LAYOUTS = ("text_only", "text_image_top", "text_image_side")
#: Every user type an announcement can target.
ROLES = ("learner", "volunteer", "teacher", "school_admin", "administrator")
#: The programme runs from Athens, so the admin form reads and shows times in Athens time.
PROGRAMME_TZ = ZoneInfo("Europe/Athens")

TITLE_MAX = 120
BODY_MAX = 600
SHORT_MAX = 40
URL_MAX = 500
WHEN_CHOICES = ("draft", "now", "later")
#: What the visual editor's toolbar can produce in a message: bold, italic, underline, lists, links.
BODY_TAGS = frozenset({"p", "div", "br", "strong", "b", "em", "i", "u", "ul", "ol", "li", "a"})
BODY_HTML_MAX = 6000


@dataclass
class AnnouncementForm:
    """The admin form, read and checked. `errors` is empty when it can be saved."""

    content: dict[str, Any]
    when: str
    publish_at: datetime | None
    errors: list[str] = field(default_factory=list)


def _text(form: MultiDict, name: str) -> str:
    return (form.get(name) or "").strip()


def _is_safe_link(value: str) -> bool:
    """A same-site path or an https URL: never `javascript:`, `data:` or a `//host` path."""
    if value.startswith("/"):
        return not value.startswith("//") and "\\" not in value
    return value.startswith("https://") and len(value) > len("https://")


def _keep_attribute(tag: str, name: str, value: str) -> str | None:
    if tag == "a" and name == "href":
        return value if _is_safe_link(value) else None
    return value


def clean_body_html(value: str) -> str:
    """A message's HTML reduced to `BODY_TAGS`, with links only to a same-site path or https."""
    return nh3.clean(value, tags=set(BODY_TAGS), attributes={"a": {"href"}}, url_schemes={"https"},
                     attribute_filter=_keep_attribute)


def _plain_text(body_html: str) -> str:
    return html.unescape(nh3.clean(body_html, tags=set())).strip()


def announcement_body(content: dict[str, Any] | None) -> Markup:
    """The popup's message: its cleaned formatting, or an older plain-text message escaped."""
    content = content or {}
    if content.get("body_html"):
        return Markup(clean_body_html(content["body_html"]))
    return escape(content.get("body", ""))


def _read_body(form: MultiDict, content: dict[str, Any], errors: list[str]) -> None:
    """The visual editor sends `body_html`; a plain `body` (no script) is escaped into HTML."""
    raw_html = _text(form, "body_html")
    if raw_html:
        body_html = clean_body_html(raw_html)
        body = _plain_text(body_html)
    else:
        body = _text(form, "body")
        body_html = str(escape(body)).replace("\r\n", "\n").replace("\n", "<br>")
    if not body:
        errors.append("Write the message people will read.")
    elif len(body) > BODY_MAX or len(body_html) > BODY_HTML_MAX:
        errors.append(f"Keep the message under {BODY_MAX} characters.")
    content["body"] = body
    content["body_html"] = body_html


def _read_schedule(form: MultiDict, errors: list[str]) -> tuple[str, datetime | None]:
    when = _text(form, "when") or "draft"
    if when not in WHEN_CHOICES:
        errors.append("Choose whether to save a draft, publish now or schedule it.")
        return "draft", None
    if when != "later":
        return when, None
    raw = f"{_text(form, 'publish_date')} {_text(form, 'publish_time')}"
    try:
        local = datetime.strptime(raw, "%Y-%m-%d %H:%M")
    except ValueError:
        errors.append("Pick a date and time to publish it.")
        return when, None
    return when, local.replace(tzinfo=PROGRAMME_TZ).astimezone(UTC).replace(tzinfo=None)


def read_announcement_form(form: MultiDict) -> AnnouncementForm:
    """Read the admin form into an announcement's `content`, its publish choice and any errors.

    Args:
        form (MultiDict): The submitted form (`request.form`).

    Returns:
        AnnouncementForm: The content to store, `when` (`draft` | `now` | `later`), the scheduled
            time as naive UTC (only for `later`) and a list of errors in plain English.
    """
    errors: list[str] = []
    content: dict[str, Any] = {}

    title = _text(form, "title")
    if not title:
        errors.append("Give the announcement a title.")
    elif len(title) > TITLE_MAX:
        errors.append(f"Keep the title under {TITLE_MAX} characters.")
    content["title"] = title

    _read_body(form, content, errors)

    badge = _text(form, "badge")
    if len(badge) > SHORT_MAX:
        errors.append(f"Keep the badge under {SHORT_MAX} characters.")
    if badge:
        content["badge"] = badge

    layout = _text(form, "layout") or "text_only"
    if layout not in LAYOUTS:
        errors.append("Choose one of the layouts.")
    content["layout"] = layout

    image_url = _text(form, "image_url")
    if image_url and (len(image_url) > URL_MAX or not _is_safe_link(image_url)):
        errors.append("The image address must start with https:// or /.")
    elif layout != "text_only" and not image_url:
        errors.append("This layout needs an image address.")
    if image_url:
        content["image_url"] = image_url

    cta_label, cta_url = _text(form, "cta_label"), _text(form, "cta_url")
    if bool(cta_label) != bool(cta_url):
        errors.append("The green button needs both a label and a link.")
    elif cta_url and (len(cta_url) > URL_MAX or not _is_safe_link(cta_url)):
        errors.append("The button's link must start with https:// or /.")
    if len(cta_label) > SHORT_MAX:
        errors.append(f"Keep the button label under {SHORT_MAX} characters.")
    if cta_label and cta_url:
        content["cta_label"], content["cta_url"] = cta_label, cta_url

    secondary_label = _text(form, "secondary_label")
    if len(secondary_label) > SHORT_MAX:
        errors.append(f"Keep the dismiss button label under {SHORT_MAX} characters.")
    if secondary_label:
        content["secondary_label"] = secondary_label

    roles = [role for role in ROLES if role in form.getlist("roles")]
    if not roles or set(form.getlist("roles")) - set(ROLES):
        errors.append("Choose who sees it.")
    content["roles"] = roles

    content["school_ids"] = _read_school_ids(form, errors)

    when, publish_at = _read_schedule(form, errors)
    return AnnouncementForm(content=content, when=when, publish_at=publish_at, errors=errors)


def _read_school_ids(form: MultiDict, errors: list[str]) -> list[int]:
    raw = form.getlist("school_ids")
    try:
        wanted = sorted({int(value) for value in raw})
    except ValueError:
        errors.append("One of the chosen schools does not exist.")
        return []
    if not wanted:
        return []
    found = set(db.session.scalars(db.select(School.id).where(School.id.in_(wanted))).all())
    if found != set(wanted):
        errors.append("One of the chosen schools does not exist.")
    return [school_id for school_id in wanted if school_id in found]


def make_uid(title: str) -> str:
    """A stable analytics key from the title: `brand-new-garden-3f9a1c`."""
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "announcement"
    return f"{slug}-{secrets.token_hex(3)}"


def local_time(value: datetime | None) -> datetime | None:
    """A stored naive-UTC time as Athens time, for showing or refilling the form."""
    if value is None:
        return None
    return value.replace(tzinfo=UTC).astimezone(PROGRAMME_TZ)


def next_live_seq() -> int:
    """The next place in go-live order: past every announcement's place and every user's mark."""
    # A mark can name a place no surviving row holds (an announcement deleted before the admin
    # screen existed); reusing it would hide the new announcement from that user.
    top_seq = db.session.scalar(db.select(db.func.max(FeatureAnnouncement.live_seq))) or 0
    top_mark = db.session.scalar(db.select(db.func.max(User.last_seen_announcement_id))) or 0
    return max(top_seq, top_mark) + 1


def go_live(announcement: FeatureAnnouncement) -> None:
    """Give `announcement` its place in go-live order and commit. A live one keeps its place."""
    # Two requests can reach for the same place at once (two dashboards loading as a schedule
    # falls due); the unique constraint turns the loser into an IntegrityError, retried here.
    for _attempt in range(3):
        if announcement.live_seq is not None:
            return
        try:
            with db.session.begin_nested():
                announcement.live_seq = next_live_seq()
                if announcement.publish_at is None or announcement.publish_at > utcnow_naive():
                    announcement.publish_at = utcnow_naive()
            db.session.commit()
            return
        except IntegrityError:
            db.session.refresh(announcement)
    raise RuntimeError(f"Could not publish announcement {announcement.id}: go-live order kept colliding.")


def activate_due_announcements() -> None:
    """Put every scheduled announcement whose time has come live, oldest schedule first."""
    due = db.session.scalars(
        db.select(FeatureAnnouncement)
        .where(
            FeatureAnnouncement.live_seq.is_(None),
            FeatureAnnouncement.retired_at.is_(None),
            FeatureAnnouncement.publish_at.is_not(None),
            FeatureAnnouncement.publish_at <= utcnow_naive(),
        )
        .order_by(FeatureAnnouncement.publish_at, FeatureAnnouncement.id)
    ).all()
    for announcement in due:
        go_live(announcement)
        logger.info("Scheduled announcement went live: %s", announcement.uid)


def _targets(announcement: FeatureAnnouncement, role: str, school_id: int | None) -> bool:
    content = announcement.content or {}
    if role not in content.get("roles", []):
        return False
    schools = content.get("school_ids") or []
    return not schools or school_id in schools


def get_pending_announcement(user: Any) -> FeatureAnnouncement | None:
    """The newest live announcement targeted at `user`, or None. Newest-only: dismissing one clears every older one too.

    Args:
        user (Any): The current user (or None/anonymous).

    Returns:
        FeatureAnnouncement | None: The announcement to show, or None.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return None

    role = getattr(user, "user_type", None)
    if not role:
        return None

    activate_due_announcements()

    high_water = user.last_seen_announcement_id or 0
    # Role and school membership are matched in Python, not SQL — `content` is
    # a JSON blob and the "is this value in that array" operators differ
    # between SQLite (dev) and Postgres (prod). The table holds a handful of
    # rows, so the ordered scan below costs nothing.
    candidates = db.session.scalars(
        db.select(FeatureAnnouncement)
        .where(
            FeatureAnnouncement.live_seq > high_water,
            FeatureAnnouncement.retired_at.is_(None),
        )
        .order_by(FeatureAnnouncement.live_seq.desc())
    ).all()
    school_id = getattr(user, "school_id", None)
    for announcement in candidates:
        if _targets(announcement, role, school_id):
            # Impression, captured here rather than in each dashboard route so
            # the count can never drift from what was actually rendered.
            capture_event(
                str(user.id),
                "announcement_shown",
                properties={"announcement_uid": announcement.uid, "role": role},
            )
            return announcement
    return None
