import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, Computed, Enum, ForeignKey, Index, Numeric, Text, text
from sqlalchemy.dialects.postgresql import TSTZRANGE, ExcludeConstraint, Range
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.mentors.models import MentorProfile


class BookingStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class Party(StrEnum):
    MENTEE = "mentee"
    MENTOR = "mentor"


# Only these hold the time; cancelled and expired bookings free it.
ACTIVE_STATUSES = (BookingStatus.PENDING, BookingStatus.CONFIRMED)
_ACTIVE_SQL = text("status IN ('pending', 'confirmed')")


def _enum[E: StrEnum](enum: type[E], name: str) -> Enum:
    # VARCHAR + CHECK, like users.role: adding a value is a plain constraint swap.
    return Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=16,
        values_callable=lambda members: [m.value for m in members],
    )


class Booking(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "bookings"
    __table_args__ = (
        # The database itself refuses overlapping sessions, even for concurrent requests.
        # btree_gist lets one GiST index combine "=" on the id with "&&" on the range.
        ExcludeConstraint(
            ("mentor_id", "="),
            ("slot", "&&"),
            name="ex_bookings_mentor_slot",
            using="gist",
            where=_ACTIVE_SQL,
        ),
        ExcludeConstraint(
            ("mentee_id", "="),
            ("slot", "&&"),
            name="ex_bookings_mentee_slot",
            using="gist",
            where=_ACTIVE_SQL,
        ),
        # [start, end): back-to-back sessions (10-11, 11-12) don't overlap.
        CheckConstraint(
            "NOT isempty(slot) AND lower_inc(slot) AND NOT upper_inc(slot)"
            " AND NOT lower_inf(slot) AND NOT upper_inf(slot)",
            name="slot_bounded",
        ),
        CheckConstraint("price >= 0", name="price_not_negative"),
        CheckConstraint(
            "(status = 'cancelled') = (cancelled_by IS NOT NULL)", name="cancelled_by_set"
        ),
        Index("ix_bookings_mentor_id_starts_at", "mentor_id", "starts_at"),
        Index("ix_bookings_mentee_id_starts_at", "mentee_id", "starts_at"),
        # The periodic jobs scan by status and start: due reminders, stale requests.
        Index("ix_bookings_status_starts_at", "status", "starts_at"),
    )

    # RESTRICT: booking history must outlive a profile or an account.
    mentor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mentor_profiles.id", ondelete="RESTRICT")
    )
    mentee_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    slot: Mapped[Range[datetime]] = mapped_column(TSTZRANGE)
    # Generated from the range for sorting and keyset pagination.
    starts_at: Mapped[datetime] = mapped_column(Computed("lower(slot)", persisted=True))
    status: Mapped[BookingStatus] = mapped_column(
        _enum(BookingStatus, "booking_status"), default=BookingStatus.PENDING
    )
    # Agreed price, fixed at booking time: a later rate change must not alter it.
    price: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    note: Mapped[str | None] = mapped_column(Text)
    cancelled_by: Mapped[Party | None] = mapped_column(_enum(Party, "booking_party"))
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    # Set when a reminder is claimed, so each one goes out once (see BookingMaintenance).
    reminded_24h_at: Mapped[datetime | None]
    reminded_1h_at: Mapped[datetime | None]

    mentor: Mapped[MentorProfile] = relationship(lazy="raise")

    @property
    def start(self) -> datetime:
        return _bound(self.slot.lower)

    @property
    def end(self) -> datetime:
        return _bound(self.slot.upper)


def _bound(value: datetime | None) -> datetime:
    if value is None:  # the slot_bounded CHECK rules this out
        raise ValueError("A booking slot must have both bounds.")
    return value
