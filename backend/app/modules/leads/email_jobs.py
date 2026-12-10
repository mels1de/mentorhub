import uuid

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.emails import render
from app.integrations.ports import EmailSender
from app.modules.leads.repository import LeadRepository
from app.modules.leads.service import unsubscribe_token
from app.modules.mentors.repository import MentorRepository
from app.modules.mentors.schemas import MentorSearchParams, MentorSort

SUBJECTS = (
    "Welcome to MentorHub: let's find your mentor",
    "Mentors other learners rate highly",
    "Still looking for a mentor?",
)

logger = structlog.stdlib.get_logger(__name__)


async def deliver_followup(
    lead_id: uuid.UUID, step: int, *, session: AsyncSession, sender: EmailSender, settings: Settings
) -> bool:
    """False when the lead is gone or has unsubscribed since the email was claimed."""
    lead = await LeadRepository(session).get(lead_id)
    if lead is None or lead.unsubscribed_at is not None:
        return False
    app_url = settings.frontend_url.rstrip("/")
    top, _ = await MentorRepository(session).search(
        MentorSearchParams(sort=MentorSort.RATING, size=3)
    )
    await sender.send(
        render(
            f"lead_followup_{step}",
            to=lead.email,
            subject=SUBJECTS[step],
            settings=settings,
            name=lead.name,
            goal=lead.goal,
            catalog_url=f"{app_url}/mentors",
            register_url=f"{app_url}/register",
            mentors=[
                {"name": m.display_name, "headline": m.headline, "url": f"{app_url}/mentors/{m.id}"}
                for m in top
            ],
            unsubscribe_url=(
                f"{app_url}/unsubscribe?lead={lead.id}&token={unsubscribe_token(lead.id, settings)}"
            ),
        )
    )
    logger.info("lead_followup_sent", lead_id=str(lead.id), step=step)
    return True
