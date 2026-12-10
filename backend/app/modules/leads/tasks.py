import asyncio
import uuid

from app.core.config import Settings, get_settings
from app.integrations.email.smtp import SmtpEmailSender
from app.integrations.exceptions import IntegrationUnavailableError
from app.modules.leads import email_jobs
from app.modules.leads.service import LeadService
from app.worker.celery_app import celery_app
from app.worker.runtime import task_resources


async def _deliver(lead_id: uuid.UUID, step: int, settings: Settings) -> bool:
    async with task_resources(settings) as resources:
        return await email_jobs.deliver_followup(
            lead_id,
            step,
            session=resources.session,
            sender=SmtpEmailSender(settings),
            settings=settings,
        )


async def _stage(settings: Settings) -> int:
    async with task_resources(settings) as resources:
        return await LeadService(resources.session, settings).stage_due_followups()


@celery_app.task(
    name="emails.lead_followup",
    autoretry_for=(IntegrationUnavailableError,),
    retry_backoff=60,
    retry_backoff_max=1800,
    retry_jitter=True,
    max_retries=5,
)
def deliver_followup(lead_id: str, step: int) -> bool:
    return asyncio.run(_deliver(uuid.UUID(lead_id), step, get_settings()))


@celery_app.task(name="leads.stage_followups")
def stage_followups() -> int:
    """Periodic: claim due follow-ups into the outbox; the relay sends them."""
    return asyncio.run(_stage(get_settings()))
