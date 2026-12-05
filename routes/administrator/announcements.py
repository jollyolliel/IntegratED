"""The "what's new" popup authoring screen: list, create, schedule, edit, retire, delete a draft,
and the visual editor's image upload."""

import uuid

from flask import abort, flash, jsonify, redirect, request, url_for
from flask_login import login_required

from extensions import db
from helpers.analytics import capture_event
from helpers.announcements import (
    LAYOUTS,
    ROLES,
    AnnouncementForm,
    activate_due_announcements,
    go_live,
    local_time,
    make_uid,
    read_announcement_form,
)
from helpers.current_user import current_administrator as current_user
from helpers.images import IMAGE_TYPES, MAX_IMAGE_BYTES, image_key, sniff_image
from helpers.render import render_template
from helpers.utils import utcnow_naive, wants_json
from models import FeatureAnnouncement, School
from routes.administrator import admin_required, administrator_bp

#: List order: what is on screens or about to be first, retired last.
_STATUS_ORDER = {"live": 0, "scheduled": 1, "draft": 2, "retired": 3}


def _render_form(announcement: FeatureAnnouncement | None, form: AnnouncementForm | None = None, status: int = 200):
    """The editor, filled from the submitted `form` after a failed save, else from `announcement`."""
    if form is not None:
        content, when = form.content, form.when
        publish_date, publish_time = request.form.get("publish_date", ""), request.form.get("publish_time", "")
    elif announcement is not None:
        content = announcement.content or {}
        when = {"scheduled": "later", "draft": "draft"}.get(announcement.status, "now")
        local = local_time(announcement.publish_at) if announcement.status == "scheduled" else None
        publish_date = local.strftime("%Y-%m-%d") if local else ""
        publish_time = local.strftime("%H:%M") if local else ""
    else:
        content, when, publish_date, publish_time = {"roles": [], "school_ids": []}, "now", "", ""
    schools = db.session.scalars(db.select(School).order_by(School.name)).all()
    return render_template(
        "@pages/administrator/edit_announcement.jx",
        announcement=announcement,
        fields=content,
        when=when,
        publish_date=publish_date,
        publish_time=publish_time,
        schools=schools,
        layouts=LAYOUTS,
        roles=ROLES,
        errors=form.errors if form else [],
    ), status


def _apply_schedule(announcement: FeatureAnnouncement, form: AnnouncementForm) -> bool:
    """Act on the publish choice for an announcement not yet live, committing. True if it was published or scheduled."""
    if form.when == "draft":
        announcement.publish_at = None
        db.session.commit()
        return False
    if form.when == "later" and form.publish_at is not None and form.publish_at > utcnow_naive():
        announcement.publish_at = form.publish_at
        db.session.commit()
        return True
    # "now", or a scheduled time already past.
    if form.publish_at is not None:
        announcement.publish_at = form.publish_at
    go_live(announcement)
    return True


def _capture_published(announcement: FeatureAnnouncement) -> None:
    content = announcement.content or {}
    capture_event(str(current_user.id), "announcement_published", {
        "announcement_uid": announcement.uid,
        "scheduled": announcement.status == "scheduled",
        "roles": content.get("roles", []),
        "school_count": len(content.get("school_ids") or []),
    })


@administrator_bp.route("/announcements")
@login_required
@admin_required
def announcements():
    """Every announcement, live and scheduled first, with its status and actions."""
    activate_due_announcements()
    rows = db.session.scalars(
        db.select(FeatureAnnouncement).order_by(FeatureAnnouncement.id.desc())
    ).all()
    rows = sorted(rows, key=lambda row: _STATUS_ORDER[row.status])
    school_names = {school_id: name for school_id, name in db.session.execute(db.select(School.id, School.name))}
    return render_template(
        "@pages/administrator/announcements.jx",
        announcements=rows,
        school_names=school_names,
        local_time=local_time,
    )


@administrator_bp.route("/announcements/new", methods=["GET", "POST"])
@login_required
@admin_required
def create_announcement():
    """Write a new announcement and save it as a draft, publish it now or schedule it."""
    if request.method == "GET":
        return _render_form(None)

    form = read_announcement_form(request.form)
    if form.errors:
        return _render_form(None, form, status=400)

    announcement = FeatureAnnouncement(uid=make_uid(form.content["title"]), content=form.content)
    db.session.add(announcement)
    db.session.commit()
    capture_event(str(current_user.id), "announcement_created",
                  {"announcement_uid": announcement.uid, "layout": form.content["layout"]})
    if _apply_schedule(announcement, form):
        _capture_published(announcement)
    flash(_saved_message(announcement), "success")
    return redirect(url_for("administrator.announcements"))


@administrator_bp.route("/announcements/<int:announcement_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def edit_announcement(announcement_id):
    """Change an announcement's content, audience or schedule. A live one stays live in its place."""
    announcement = db.get_or_404(FeatureAnnouncement, announcement_id)
    if announcement.status == "retired":
        flash("A retired announcement can't be changed.", "error")
        return redirect(url_for("administrator.announcements"))
    if request.method == "GET":
        return _render_form(announcement)

    form = read_announcement_form(request.form)
    if form.errors:
        return _render_form(announcement, form, status=400)

    was_live = announcement.status == "live"
    announcement.content = form.content
    db.session.commit()
    capture_event(str(current_user.id), "announcement_updated",
                  {"announcement_uid": announcement.uid, "status": announcement.status})
    if not was_live and _apply_schedule(announcement, form):
        _capture_published(announcement)
    flash(_saved_message(announcement), "success")
    return redirect(url_for("administrator.announcements"))


def _saved_message(announcement: FeatureAnnouncement) -> str:
    if announcement.status == "live":
        return "Announcement saved. It is live now."
    if announcement.status == "scheduled":
        return "Announcement scheduled."
    return "Draft saved."


@administrator_bp.route("/announcements/<int:announcement_id>/retire", methods=["POST"])
@login_required
@admin_required
def retire_announcement(announcement_id):
    """Take an announcement off every dashboard for good. It stays in the list as history."""
    announcement = db.get_or_404(FeatureAnnouncement, announcement_id)
    if announcement.retired_at is None:
        announcement.retired_at = utcnow_naive()
        db.session.commit()
        capture_event(str(current_user.id), "announcement_retired", {"announcement_uid": announcement.uid})
    message = "Announcement retired. Nobody will see it again."
    if wants_json():
        return jsonify(success=True, message=message)
    flash(message, "success")
    return redirect(url_for("administrator.announcements"))


@administrator_bp.route("/announcements/<int:announcement_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_announcement(announcement_id):
    """Delete a draft or a scheduled announcement. One that has gone live is retired instead."""
    # A live one holds a place in go-live order that users' dismissal marks point at (ADR 0003).
    announcement = db.get_or_404(FeatureAnnouncement, announcement_id)
    if announcement.live_seq is not None:
        abort(400, description="An announcement that has been live can only be retired.")
    db.session.delete(announcement)
    db.session.commit()
    message = "Announcement deleted."
    if wants_json():
        return jsonify(success=True, message=message)
    flash(message, "success")
    return redirect(url_for("administrator.announcements"))


@administrator_bp.route("/announcements/image", methods=["POST"])
@login_required
@admin_required
def upload_announcement_image():
    """Store an image picked in the visual editor and answer with its public URL (JSON)."""
    from helpers.storage import get_bucket

    file = request.files.get("image")
    data = file.read(MAX_IMAGE_BYTES + 1) if file and file.filename else b""
    ext = sniff_image(data) if data else None
    if len(data) > MAX_IMAGE_BYTES:
        return jsonify(success=False, message="Images must be 5 MB or smaller."), 400
    if ext is None:
        return jsonify(success=False, message="Choose a PNG, JPEG, WebP or GIF image."), 400
    # Stored beside the article images and served by the same public, long-cached route.
    name = f"{uuid.uuid4().hex}.{ext}"
    get_bucket().write(image_key(name), data, IMAGE_TYPES[ext])
    capture_event(str(current_user.id), "announcement_image_uploaded", {"format": ext})
    return jsonify(success=True, url=url_for("base.article_image", filename=name))
