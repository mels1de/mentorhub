"""Delivering a booking event: an in-app notification and an email for each recipient.

Written against ports so tests run it without Celery or SMTP.
"""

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
from app.modules.notifications.schemas import NewNotification
from app.modules.notifications.service import NotificationService
from app.modules.users.models import User
from app.realtime import RealtimePublisher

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


async def deliver_booking_event(
    booking_id: uuid.UUID,
    event: BookingEvent,
    *,
    session: AsyncSession,
    sender: EmailSender,
    settings: Settings,
    publisher: RealtimePublisher,
) -> bool:
    """Return False when there is nobody to tell (booking or recipients gone, inactive)."""
    booking = await BookingRepository(session).get(booking_id)
    if booking is None:
        return False
    recipients = [
        user
        for user_id in _recipient_ids(booking, event)
        if (user := await session.get(User, user_id)) is not None and user.is_active
    ]
    notifications = NotificationService(session)
    for user in recipients:
        await notifications.add(_notification(booking, event, user))
    # In-app first and committed: a retry after an SMTP failure finds them by dedupe_key.
    await session.commit()
    for user in recipients:
        # Open tabs refresh their badge and bookings now instead of at the next poll.
        await publisher.publish(user.id, {"type": "notification", "kind": f"booking_{event.value}"})
    for user in recipients:
        await sender.send(_message(booking, event, user.email, settings))
    if recipients:
        logger.info(
            "booking_event_delivered", booking_id=str(booking.id), booking_event=event.value
        )
    return bool(recipients)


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


def _when(booking: Booking) -> str:
    # The mentor's zone is the only one we store; the app shows each viewer their own.
    tz = ZoneInfo(booking.mentor.timezone)
    start, end = booking.start.astimezone(tz), booking.end.astimezone(tz)
    return f"{start:%a %d %b %Y, %H:%M}-{end:%H:%M} ({booking.mentor.timezone} time)"


def _notification(booking: Booking, event: BookingEvent, user: User) -> NewNotification:
    name = booking.mentor.display_name
    for_mentor = user.id == booking.mentor.user_id
    titles = {
        BookingEvent.REQUESTED: "New session request",
        BookingEvent.CONFIRMED: f"{name} confirmed your session",
        BookingEvent.DECLINED: f"{name} declined your request",
        BookingEvent.CANCELLED: f"The {booking.cancelled_by} cancelled a session"
        if booking.cancelled_by
        else "A session was cancelled",
        BookingEvent.COMPLETED: f"How was your session with {name}?",
        BookingEvent.EXPIRED: f"Your request to {name} expired",
        BookingEvent.REMINDER_24H: "Session tomorrow"
        if for_mentor
        else f"Session with {name} soon",
        BookingEvent.REMINDER_1H: "Session in an hour"
        if for_mentor
        else f"Session with {name} in an hour",
    }
    links = {
        BookingEvent.COMPLETED: "/bookings?period=past",
        BookingEvent.EXPIRED: f"/mentors/{booking.mentor_id}",
    }
    return NewNotification(
        user_id=user.id,
        kind=f"booking_{event.value}",
        title=titles[event],
        body=_when(booking),
        link=links.get(event, "/bookings"),
        dedupe_key=f"booking:{booking.id}:{event.value}",
    )


def _message(booking: Booking, event: BookingEvent, to: str, settings: Settings) -> EmailMessage:
    app_url = settings.frontend_url.rstrip("/")
    when = _when(booking)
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
