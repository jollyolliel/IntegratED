from datetime import UTC, datetime
from io import BytesIO

from flask import abort, flash, jsonify, redirect, send_file, url_for

from extensions import db
from helpers.analytics import capture_event
from helpers.current_user import current_learner as current_user
from helpers.documents import render_worksheet_html, worksheet_markdown
from helpers.learning import complete_worksheet_step
from helpers.render import render_template
from helpers.utils import wants_json
from models import Lesson, Worksheet, WorksheetAssignment, WorksheetCompletion
from routes.learner import learner_bp


def _send_pdf(worksheet: Worksheet):
    """The uploaded file of a PDF worksheet; a 404 for any other sheet or a file that is not there."""
    from helpers.storage import get_bucket

    storage = get_bucket()
    if worksheet.file_type != "pdf" or not worksheet.filepath or not storage.exists(worksheet.filepath):
        abort(404)
    return storage.send(worksheet.filepath, "application/pdf")


@learner_bp.route("/worksheets/<int:assignment_id>")
def learner_worksheet_view(assignment_id):
    assignment = db.session.get(WorksheetAssignment, assignment_id)
    if not assignment or assignment.learner_id != current_user.id:
        abort(403)
    capture_event(
        str(current_user.id),
        "page_viewed",
        properties={"page": "learner_worksheet_view", "assignment_id": assignment_id},
    )
    return render_template(
        "pages/learner/worksheet_view.jx",
        worksheet=assignment.worksheet,
        worksheet_html=render_worksheet_html(assignment.worksheet),
        completed=assignment.completed,
        back_url=url_for("learner.learner_dashboard"),
        complete_url=url_for("learner.learner_complete_worksheet", assignment_id=assignment_id),
        file_url=url_for("learner.learner_worksheet_file", assignment_id=assignment_id)
        if assignment.worksheet.file_type == "pdf" else None,
        assigned_at=assignment.assigned_at,
    )


@learner_bp.route("/worksheets/<int:assignment_id>/file")
def learner_worksheet_file(assignment_id):
    assignment = db.session.get(WorksheetAssignment, assignment_id)
    if not assignment or assignment.learner_id != current_user.id:
        abort(403)
    return _send_pdf(assignment.worksheet)


@learner_bp.route("/worksheets/<int:assignment_id>/complete", methods=["POST"])
def learner_complete_worksheet(assignment_id):
    assignment = db.session.get(WorksheetAssignment, assignment_id)
    if not assignment or assignment.learner_id != current_user.id:
        abort(403)
    assignment.completed = True
    assignment.completed_at = datetime.now(UTC)
    db.session.commit()
    capture_event(
        str(current_user.id),
        "worksheet_completed",
        properties={"assignment_id": assignment_id, "worksheet_id": assignment.worksheet_id},
    )
    if wants_json():
        return jsonify(success=True)
    return redirect(url_for("learner.learner_worksheet_view", assignment_id=assignment_id))


def _worksheet_step_or_404(lesson_id: int) -> tuple[Lesson, Worksheet]:
    # Keyed on the lesson, never the sheet, so a learner can't open the rest of the library.
    lesson = db.session.get(Lesson, lesson_id)
    if lesson is None or lesson.worksheet is None:
        abort(404)
    return lesson, lesson.worksheet


@learner_bp.route("/learn/worksheet/<int:lesson_id>")
def learner_lesson_worksheet(lesson_id):
    lesson, worksheet = _worksheet_step_or_404(lesson_id)
    capture_event(
        str(current_user.id),
        "page_viewed",
        properties={"page": "learner_lesson_worksheet", "lesson_id": lesson_id, "worksheet_id": worksheet.id},
    )
    return render_template(
        "pages/learner/worksheet_view.jx",
        worksheet=worksheet,
        worksheet_html=render_worksheet_html(worksheet),
        completed=db.session.scalar(
            db.select(WorksheetCompletion.id).filter_by(learner_id=current_user.id, worksheet_id=worksheet.id)
        ) is not None,
        back_url=url_for("learner.learner_topic_lessons", topic_id=lesson.topic_id),
        complete_url=url_for("learner.learner_complete_lesson_worksheet", lesson_id=lesson_id),
        file_url=url_for("learner.learner_lesson_worksheet_file", lesson_id=lesson_id),
    )


@learner_bp.route("/learn/worksheet/<int:lesson_id>/file")
def learner_lesson_worksheet_file(lesson_id):
    """The sheet as a PDF to print: its own file, or a markdown sheet drawn as one."""
    from helpers.md_to_pdf import markdown_to_pdf_bytes

    _lesson, worksheet = _worksheet_step_or_404(lesson_id)
    if worksheet.file_type == "pdf":
        return _send_pdf(worksheet)
    pdf = markdown_to_pdf_bytes(worksheet_markdown(worksheet), worksheet.title)
    return send_file(BytesIO(pdf), mimetype="application/pdf", download_name="worksheet.pdf")


@learner_bp.route("/learn/worksheet/<int:lesson_id>/complete", methods=["POST"])
def learner_complete_lesson_worksheet(lesson_id):
    lesson, worksheet = _worksheet_step_or_404(lesson_id)
    xp_earned = complete_worksheet_step(current_user, lesson, worksheet)
    if xp_earned:
        flash(f"Well done! +{xp_earned} XP", "success")
    return redirect(url_for("learner.learner_lesson_worksheet", lesson_id=lesson_id))
