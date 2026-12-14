from datetime import datetime

from sqlalchemy import CheckConstraint, Index, SmallInteger, String, Text, text
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

# Follow-up emails are sent this many days after the lead was captured.
FOLLOWUP_DAYS = (0, 3, 7)


class Lead(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Someone who asked to be matched with a mentor, without creating an account."""

    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint(
            f"followups_sent BETWEEN 0 AND {len(FOLLOWUP_DAYS)}", name="followups_sent_range"
        ),
        # The follow-up job reads only leads with an email due.
        Index(
            "ix_leads_next_followup_at",
            "next_followup_at",
            postgresql_where=text("next_followup_at IS NOT NULL AND unsubscribed_at IS NULL"),
        ),
        Index("ix_leads_created_at", "created_at"),
    )

    email: Mapped[str] = mapped_column(CITEXT, unique=True)
    name: Mapped[str] = mapped_column(String(80))
    goal: Mapped[str] = mapped_column(Text)
    utm_source: Mapped[str | None] = mapped_column(String(100))
    utm_medium: Mapped[str | None] = mapped_column(String(100))
    utm_campaign: Mapped[str | None] = mapped_column(String(100))
    # GDPR: when and to which wording the person agreed.
    consent_at: Mapped[datetime]
    consent_version: Mapped[str] = mapped_column(String(20))
    followups_sent: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    next_followup_at: Mapped[datetime | None]
    unsubscribed_at: Mapped[datetime | None]
    # Set by the AI from the goal; null until then, or when AI is off.
    topic: Mapped[str | None] = mapped_column(String(20))
    intent: Mapped[str | None] = mapped_column(String(20))
