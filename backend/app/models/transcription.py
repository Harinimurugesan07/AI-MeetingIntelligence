from datetime import datetime, timezone

from sqlalchemy import CheckConstraint

from app.database import db


class Meeting(db.Model):
    __tablename__ = "meetings"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False, default="Untitled Meeting")
    meeting_date = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    filename = db.Column(db.String(255), nullable=True)
    transcript = db.Column(db.Text, nullable=False, default="")
    formatted_speaker_transcript = db.Column(db.Text, nullable=False, default="")
    cleaned_transcript = db.Column(db.Text, nullable=False, default="")
    summary = db.Column(db.Text, nullable=False, default="")
    keywords = db.Column(db.JSON, nullable=False, default=list)
    decisions = db.Column(db.JSON, nullable=False, default=list)
    key_points = db.Column(db.JSON, nullable=False, default=list)
    speaker_analytics = db.Column(db.JSON, nullable=False, default=list)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    action_items = db.relationship(
        "ActionItem",
        back_populates="meeting",
        cascade="all, delete-orphan",
        lazy="select"
    )

    def to_dict(self, include_actions=True):
        return {
            "id": self.id,
            "title": self.title,
            "meeting_date": self.meeting_date.isoformat() if self.meeting_date else None,
            "filename": self.filename,
            "transcript": self.transcript,
            "formatted_speaker_transcript": self.formatted_speaker_transcript,
            "meeting_intelligence": {
                "cleaned_transcript": self.cleaned_transcript,
                "summary": self.summary,
                "keywords": self.keywords or [],
                "action_items": [item.to_dict() for item in self.action_items] if include_actions else [],
                "decisions": self.decisions or [],
                "key_points": self.key_points or [],
            },
            "speaker_analytics": self.speaker_analytics or [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ActionItem(db.Model):
    __tablename__ = "meeting_action_items"

    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True)
    task = db.Column(db.String(500), nullable=False)
    person = db.Column(db.String(255), nullable=False, default="Team")
    deadline = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(32), nullable=False, default="Pending")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    meeting = db.relationship("Meeting", back_populates="action_items")

    __table_args__ = (
        CheckConstraint(
            "status IN ('Pending', 'In Progress', 'Completed')",
            name="ck_action_item_status"
        ),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "task": self.task,
            "person": self.person,
            "deadline": self.deadline,
            "status": self.status,
        }
