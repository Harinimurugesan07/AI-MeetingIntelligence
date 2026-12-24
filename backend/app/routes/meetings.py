from datetime import datetime, timezone
from io import BytesIO
import re

from flask import Blueprint, jsonify, request, send_file
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from app.database import db
from app.models.transcription import ActionItem, Meeting


meetings_bp = Blueprint("meetings", __name__)

VALID_STATUSES = {"Pending", "In Progress", "Completed"}


def parse_datetime(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


@meetings_bp.route("/meetings", methods=["GET"])
def list_meetings():
    query = Meeting.query

    search = request.args.get("q", "").strip()
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            db.or_(
                Meeting.title.ilike(pattern),
                Meeting.transcript.ilike(pattern),
                Meeting.summary.ilike(pattern),
            )
        )

    date_from = parse_datetime(request.args.get("date_from"))
    date_to = parse_datetime(request.args.get("date_to"))
    if date_from:
        query = query.filter(Meeting.meeting_date >= date_from)
    if date_to:
        query = query.filter(Meeting.meeting_date <= date_to)

    status = request.args.get("status")
    if status:
        if status not in VALID_STATUSES:
            return jsonify({"success": False, "error": "Invalid meeting status filter."}), 400
        query = query.filter(Meeting.action_items.any(ActionItem.status == status))

    page = max(request.args.get("page", 1, type=int), 1)
    per_page = min(max(request.args.get("per_page", 20, type=int), 1), 100)
    pagination = query.order_by(Meeting.meeting_date.desc()).paginate(
        page=page,
        per_page=per_page,
        error_out=False,
    )

    return jsonify({
        "success": True,
        "meetings": [meeting.to_dict(include_actions=False) for meeting in pagination.items],
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total": pagination.total,
        "pages": pagination.pages,
    })


@meetings_bp.route("/meetings/<int:meeting_id>", methods=["GET"])
def get_meeting(meeting_id):
    meeting = db.session.get(Meeting, meeting_id)
    if not meeting:
        return jsonify({"success": False, "error": "Meeting not found."}), 404
    return jsonify({"success": True, "meeting": meeting.to_dict()})


@meetings_bp.route("/meetings", methods=["POST"])
def create_meeting():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"success": False, "error": "JSON body required."}), 400

    title = str(payload.get("title", "Untitled Meeting")).strip()
    transcript = str(payload.get("transcript", "")).strip()
    meeting_date = parse_datetime(payload.get("meeting_date")) or datetime.now(timezone.utc)

    meeting = Meeting(
        title=title or "Untitled Meeting",
        meeting_date=meeting_date,
        filename=payload.get("filename"),
        transcript=transcript,
        formatted_speaker_transcript=str(payload.get("formatted_speaker_transcript", "")),
        cleaned_transcript=str(payload.get("cleaned_transcript", transcript)),
        summary=str(payload.get("summary", "")),
        keywords=payload.get("keywords") if isinstance(payload.get("keywords"), list) else [],
        decisions=payload.get("decisions") if isinstance(payload.get("decisions"), list) else [],
        key_points=payload.get("key_points") if isinstance(payload.get("key_points"), list) else [],
        speaker_analytics=payload.get("speaker_analytics") if isinstance(payload.get("speaker_analytics"), list) else [],
    )

    action_items = payload.get("action_items")
    if isinstance(action_items, list):
        for item in action_items:
            if not isinstance(item, dict) or not str(item.get("task", "")).strip():
                continue
            status = item.get("status", "Pending")
            if status not in VALID_STATUSES:
                status = "Pending"
            meeting.action_items.append(ActionItem(
                task=str(item["task"]).strip(),
                person=str(item.get("person") or "Team").strip(),
                deadline=str(item.get("deadline")).strip() if item.get("deadline") else None,
                status=status,
            ))

    db.session.add(meeting)
    db.session.commit()
    return jsonify({"success": True, "meeting": meeting.to_dict()}), 201


@meetings_bp.route("/meetings/<int:meeting_id>/report.pdf", methods=["GET"])
def download_meeting_report(meeting_id):
    meeting = db.session.get(Meeting, meeting_id)
    if not meeting:
        return jsonify({"success": False, "error": "Meeting not found."}), 404

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"Meeting Report - {meeting.title}",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], textColor=colors.HexColor("#1E3A8A"), spaceBefore=12, spaceAfter=6))
    styles.add(ParagraphStyle(name="BodyClean", parent=styles["BodyText"], alignment=TA_LEFT, leading=14, textColor=colors.HexColor("#334155")))

    story = [
        Paragraph("AI Meeting Intelligence Report", styles["Title"]),
        Spacer(1, 8),
        Paragraph(meeting.title, styles["Heading1"]),
        Paragraph(
            f"Date: {meeting.meeting_date.strftime('%B %d, %Y at %I:%M %p') if meeting.meeting_date else 'Not specified'}",
            styles["BodyClean"],
        ),
    ]

    def add_list_section(title, items, empty_text):
        story.append(Paragraph(title, styles["Section"]))
        if not items:
            story.append(Paragraph(empty_text, styles["BodyClean"]))
            return
        for item in items:
            story.append(Paragraph(f"• {item}", styles["BodyClean"]))

    story.append(Paragraph("Meeting Summary", styles["Section"]))
    story.append(Paragraph(meeting.summary or "No summary available.", styles["BodyClean"]))

    add_list_section("Key Discussion Points", meeting.key_points or [], "No key discussion points were extracted.")

    story.append(Paragraph("Meeting Decisions", styles["Section"]))
    if meeting.decisions:
        for decision in meeting.decisions:
            decision_text = decision.get("decision", "") if isinstance(decision, dict) else str(decision)
            made_by = decision.get("made_by", "Team") if isinstance(decision, dict) else "Team"
            story.append(Paragraph(f"• {decision_text} — {made_by}", styles["BodyClean"]))
    else:
        story.append(Paragraph("No confirmed decisions were extracted.", styles["BodyClean"]))

    story.append(Paragraph("Action Items", styles["Section"]))
    if meeting.action_items:
        table_data = [["Task", "Assigned To", "Deadline", "Status"]]
        for item in meeting.action_items:
            table_data.append([
                Paragraph(item.task, styles["BodyClean"]),
                Paragraph(item.person or "Team", styles["BodyClean"]),
                Paragraph(item.deadline or "Not specified", styles["BodyClean"]),
                Paragraph(item.status, styles["BodyClean"]),
            ])
        table = Table(table_data, colWidths=[3.2 * inch, 1.25 * inch, 1.15 * inch, 0.95 * inch], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ]))
        story.append(table)
    else:
        story.append(Paragraph("No action items were extracted.", styles["BodyClean"]))

    story.append(Paragraph("Transcript", styles["Section"]))
    transcript = meeting.formatted_speaker_transcript or meeting.transcript or "No transcript available."
    story.append(Paragraph(transcript.replace("\n", "<br/>"), styles["BodyClean"]))

    document.build(story)
    buffer.seek(0)
    safe_title = re.sub(r"[^A-Za-z0-9]+", "-", meeting.title).strip("-").lower() or "meeting"

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"{safe_title}-report.pdf",
        mimetype="application/pdf",
    )


@meetings_bp.route("/meetings/<int:meeting_id>", methods=["PATCH", "PUT"])
def update_meeting(meeting_id):
    meeting = db.session.get(Meeting, meeting_id)
    if not meeting:
        return jsonify({"success": False, "error": "Meeting not found."}), 404

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"success": False, "error": "JSON body required."}), 400

    if "title" in payload:
        title = str(payload["title"]).strip()
        if not title:
            return jsonify({"success": False, "error": "Meeting title cannot be empty."}), 400
        meeting.title = title
    if "meeting_date" in payload:
        meeting_date = parse_datetime(payload["meeting_date"])
        if not meeting_date:
            return jsonify({"success": False, "error": "Invalid meeting date."}), 400
        meeting.meeting_date = meeting_date

    for field in (
        "filename", "transcript", "formatted_speaker_transcript",
        "cleaned_transcript", "summary"
    ):
        if field in payload:
            setattr(meeting, field, str(payload[field] or ""))

    for field in ("keywords", "decisions", "key_points", "speaker_analytics"):
        if field in payload:
            if not isinstance(payload[field], list):
                return jsonify({"success": False, "error": f"{field} must be an array."}), 400
            setattr(meeting, field, payload[field])

    db.session.commit()
    return jsonify({"success": True, "meeting": meeting.to_dict()})


@meetings_bp.route("/meetings/<int:meeting_id>", methods=["DELETE"])
def delete_meeting(meeting_id):
    meeting = db.session.get(Meeting, meeting_id)
    if not meeting:
        return jsonify({"success": False, "error": "Meeting not found."}), 404
    db.session.delete(meeting)
    db.session.commit()
    return jsonify({"success": True, "deleted_id": meeting_id})


@meetings_bp.route("/meetings/<int:meeting_id>/action-items/<int:item_id>", methods=["PATCH", "PUT"])
def update_action_item(meeting_id, item_id):
    item = db.session.get(ActionItem, item_id)
    if not item or item.meeting_id != meeting_id:
        return jsonify({"success": False, "error": "Action item not found."}), 404

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"success": False, "error": "JSON body required."}), 400

    if "task" in payload:
        task = str(payload["task"] or "").strip()
        if not task:
            return jsonify({"success": False, "error": "Task description cannot be empty."}), 400
        item.task = task
    if "person" in payload:
        item.person = str(payload["person"] or "Team").strip() or "Team"
    if "deadline" in payload:
        item.deadline = str(payload["deadline"]).strip() if payload["deadline"] else None
    if "status" in payload:
        if payload["status"] not in VALID_STATUSES:
            return jsonify({"success": False, "error": "Status must be Pending, In Progress, or Completed."}), 400
        item.status = payload["status"]

    db.session.commit()
    return jsonify({"success": True, "action_item": item.to_dict()})
