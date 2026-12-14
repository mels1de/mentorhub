import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Index, SmallInteger, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Moderation(StrEnum):
    PENDING = "pending"  # shown, not checked yet
    APPROVED = "approved"
    FLAGGED = "flagged"  # hidden by the AI, waits for an admin
    REJECTED = "rejected"  # hidden by an admin


HIDDEN = (Moderation.FLAGGED, Moderation.REJECTED)


class Review(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),
        Index("ix_reviews_mentor_id_created_at", "mentor_id", "created_at"),
        Index(
            "ix_reviews_flagged",
            "created_at",
            postgresql_where=text("moderation = 'flagged'"),
        ),
    )

    # UNIQUE: one review per booking, guaranteed by the database even under concurrency.
    booking_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bookings.id", ondelete="RESTRICT"), unique=True
    )
    # Copied from the booking so a mentor's reviews are one indexed range, without a join.
    mentor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mentor_profiles.id", ondelete="RESTRICT")
    )
    mentee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    rating: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str | None] = mapped_column(Text)
    moderation: Mapped[Moderation] = mapped_column(
        Enum(
            Moderation,
            name="review_moderation",
            native_enum=False,
            create_constraint=True,
            length=16,
            values_callable=lambda members: [m.value for m in members],
        ),
        default=Moderation.PENDING,
    )
    moderation_reason: Mapped[str | None] = mapped_column(String(20))

    @property
    def comment_hidden(self) -> bool:
        return self.moderation in HIDDEN
