import asyncio
import uuid

from app.core.config import Settings, get_settings
from app.integrations.email.smtp import SmtpEmailSender
from app.integrations.exceptions import IntegrationUnavailableError
from app.modules.bookings import email_jobs
from app.modules.bookings.events import BookingEvent
from app.worker.celery_app import celery_app
from app.worker.runtime import task_resources


async def _run(booking_id: uuid.UUID, event: BookingEvent, settings: Settings) -> bool:
    async with task_resources(settings) as resources:
        return await email_jobs.send_booking_email(
            booking_id,
            event,
            session=resources.session,
            sender=SmtpEmailSender(settings),
            settings=settings,
        )


@celery_app.task(
    name="emails.send_booking_email",
    autoretry_for=(IntegrationUnavailableError,),
    retry_backoff=60,
    retry_backoff_max=1800,
    retry_jitter=True,
    max_retries=5,
)
def send_booking_email(booking_id: str, event: str) -> bool:
    return asyncio.run(_run(uuid.UUID(booking_id), BookingEvent(event), get_settings()))
