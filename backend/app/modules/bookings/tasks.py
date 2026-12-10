import asyncio
import uuid

from app.core.config import Settings, get_settings
from app.integrations.email.smtp import SmtpEmailSender
from app.integrations.exceptions import IntegrationUnavailableError
from app.modules.bookings import email_jobs
from app.modules.bookings.events import BookingEvent
from app.modules.bookings.maintenance import BookingMaintenance
from app.realtime import RedisPublisher
from app.worker.celery_app import celery_app
from app.worker.runtime import task_resources


async def _run(booking_id: uuid.UUID, event: BookingEvent, settings: Settings) -> bool:
    async with task_resources(settings) as resources:
        return await email_jobs.deliver_booking_event(
            booking_id,
            event,
            session=resources.session,
            sender=SmtpEmailSender(settings),
            settings=settings,
            publisher=RedisPublisher(resources.redis),
        )


@celery_app.task(
    # On the emails queue: most of the work is SMTP, retried like the other emails.
    name="emails.booking_event",
    autoretry_for=(IntegrationUnavailableError,),
    retry_backoff=60,
    retry_backoff_max=1800,
    retry_jitter=True,
    max_retries=5,
)
def deliver_booking_event(booking_id: str, event: str) -> bool:
    return asyncio.run(_run(uuid.UUID(booking_id), BookingEvent(event), get_settings()))


async def _maintain(step: str, settings: Settings) -> int:
    # Imported here: notifier -> outbox.tasks -> this module would be a cycle at import time.
    from app.modules.bookings.notifier import OutboxBookingNotifier

    async with task_resources(settings) as resources:
        session = resources.session
        maintenance = BookingMaintenance(session, OutboxBookingNotifier(session))
        count: int = await getattr(maintenance, step)()
        return count


# Periodic (see beat_schedule): no retries; the next run five minutes later picks up the rest.
@celery_app.task(name="bookings.expire_stale")
def expire_stale() -> int:
    return asyncio.run(_maintain("expire_stale", get_settings()))


@celery_app.task(name="bookings.complete_finished")
def complete_finished() -> int:
    return asyncio.run(_maintain("complete_finished", get_settings()))


@celery_app.task(name="bookings.send_reminders")
def send_reminders() -> int:
    return asyncio.run(_maintain("send_reminders", get_settings()))
