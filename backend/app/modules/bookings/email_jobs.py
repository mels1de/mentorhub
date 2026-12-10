"""What the booking email task does, written against ports so tests run it without Celery."""

import uuid
from zoneinfo import ZoneInfo

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.emails import render
from app.integrations.ports import EmailMessage, EmailSender
from app.modules.bookings.events import BookingEvent
from app.modules.bookings.models import Booking, Party
from app.modules.bookings.repository import BookingRepository
from app.modules.users.models import User

logger = structlog.stdlib.get_logger(__name__)

SUBJECTS = {
    BookingEvent.REQUESTED: "New session request",
    BookingEvent.CONFIRMED: "Your session is confirmed",
    BookingEvent.DECLINED: "Your session request was declined",
    BookingEvent.CANCELLED: "A session was cancelled",
    BookingEvent.COMPLETED: "How was your session?",
    BookingEvent.EXPIRED: "Your session request expired",
    BookingEvent.REMINDER_24H: "Reminder: your session is coming up",
    BookingEvent.REMINDER_1H: "Reminder: your session starts soon",
}
TEMPLATES = {
    BookingEvent.REMINDER_24H: "booking_reminder",
    BookingEvent.REMINDER_1H: "booking_reminder",
}


async def send_booking_email(
    booking_id: uuid.UUID,
    event: BookingEvent,
    *,
    session: AsyncSession,
    sender: EmailSender,
    settings: Settings,
) -> bool:
    """Return False when there is nobody to tell (booking or recipients gone, inactive)."""
    booking = await BookingRepository(session).get(booking_id)
    if booking is None:
        return False
    sent = False
    for user_id in _recipient_ids(booking, event):
        recipient = await session.get(User, user_id)
        if recipient is None or not recipient.is_active:
            continue
        await sender.send(_message(booking, event, recipient.email, settings))
        sent = True
    if sent:
        logger.info("booking_email_sent", booking_id=str(booking.id), booking_event=event.value)
    return sent


def _recipient_ids(booking: Booking, event: BookingEvent) -> list[uuid.UUID]:
    mentor_user, mentee = booking.mentor.user_id, booking.mentee_id
    match event:
        case BookingEvent.REQUESTED:
            return [mentor_user]
        case BookingEvent.CANCELLED:
            return [mentor_user if booking.cancelled_by is Party.MENTEE else mentee]
        case BookingEvent.REMINDER_24H | BookingEvent.REMINDER_1H:
            return [mentee, mentor_user]
        case _:
            return [mentee]


def _message(booking: Booking, event: BookingEvent, to: str, settings: Settings) -> EmailMessage:
    app_url = settings.frontend_url.rstrip("/")
    # The mentor's zone is the only one we store; the app shows each viewer their own.
    tz = ZoneInfo(booking.mentor.timezone)
    start, end = booking.start.astimezone(tz), booking.end.astimezone(tz)
    when = f"{start:%a %d %b %Y, %H:%M}-{end:%H:%M} ({booking.mentor.timezone} time)"
    return render(
        TEMPLATES.get(event, f"booking_{event.value}"),
        to=to,
        subject=SUBJECTS[event],
        settings=settings,
        when=when,
        mentor_name=booking.mentor.display_name,
        duration=int((booking.end - booking.start).total_seconds() // 60),
        price=booking.price,
        note=booking.note,
        reason=booking.cancel_reason,
        cancelled_by=booking.cancelled_by.value if booking.cancelled_by else "",
        bookings_url=f"{app_url}/bookings",
        mentor_url=f"{app_url}/mentors/{booking.mentor_id}",
        review_url=f"{app_url}/bookings?period=past",
    )
