import hashlib
import hmac
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.dependencies import SettingsDep
from app.core.pagination import Page
from app.db.session import SessionDep
from app.modules.leads.exceptions import InvalidUnsubscribeLinkError
from app.modules.leads.models import FOLLOWUP_DAYS, Lead
from app.modules.leads.repository import LeadRepository
from app.modules.leads.schemas import CONSENT_VERSION, LeadCreate, LeadListParams, LeadRead
from app.outbox import relay as outbox

TOPIC = "lead_followup"
SAVED_TOPIC = "lead_saved"


def unsubscribe_token(lead_id: uuid.UUID, settings: Settings) -> str:
    """Stateless and per-lead: only someone with the email can unsubscribe that lead."""
    key = settings.secret_key.get_secret_value().encode()
    return hmac.new(key, f"lead-unsubscribe:{lead_id}".encode(), hashlib.sha256).hexdigest()[:40]


class LeadService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = LeadRepository(session)

    async def capture(self, data: LeadCreate) -> bool:
        """Store or refresh the lead; True when the first email was staged.

        The caller gets the same answer either way, so the form doesn't reveal who is known.
        """
        now = datetime.now(UTC)
        fields = data.model_dump(exclude={"consent", "email"})
        lead = await self.repo.by_email(data.email)
        if lead is not None:
            for name, value in fields.items():
                setattr(lead, name, value)
            lead.consent_at, lead.consent_version = now, CONSENT_VERSION
            lead.unsubscribed_at = None  # a fresh consent overrides an old opt-out
            lead.topic = lead.intent = None
            outbox.add(self.session, SAVED_TOPIC, {"lead_id": str(lead.id)})
            await self.session.commit()
            return False

        lead = Lead(
            id=uuid.uuid7(),
            email=data.email,
            consent_at=now,
            consent_version=CONSENT_VERSION,
            # The welcome email goes out now; the next ones are claimed by the periodic job.
            followups_sent=1,
            next_followup_at=now + timedelta(days=FOLLOWUP_DAYS[1]),
            **fields,
        )
        self.repo.add(lead)
        outbox.add(self.session, TOPIC, {"lead_id": str(lead.id), "step": 0})
        outbox.add(self.session, SAVED_TOPIC, {"lead_id": str(lead.id)})
        try:
            await self.session.commit()
        except IntegrityError:
            # The same email submitted twice at once: the other request won, that's fine.
            await self.session.rollback()
            return False
        return True

    async def unsubscribe(self, lead_id: uuid.UUID, token: str) -> None:
        expected = unsubscribe_token(lead_id, self.settings)
        lead = await self.repo.get(lead_id)
        if lead is None or not hmac.compare_digest(expected, token):
            raise InvalidUnsubscribeLinkError("This unsubscribe link is not valid.")
        if lead.unsubscribed_at is None:
            lead.unsubscribed_at = datetime.now(UTC)
            lead.next_followup_at = None
            await self.session.commit()

    async def count_since(self, moment: datetime) -> int:
        return await self.repo.count_since(moment)

    async def page(self, params: LeadListParams) -> Page[LeadRead]:
        items, total = await self.repo.page(params, params.q, params.intent)
        return Page.create([LeadRead.model_validate(lead) for lead in items], total, params)

    def stream(self) -> AsyncIterator[Lead]:
        return self.repo.stream_all()

    async def stage_due_followups(self) -> int:
        """Claim due follow-ups and stage one outbox event each, in one transaction."""
        claimed = await self.repo.claim_due_followups(datetime.now(UTC))
        for lead_id, step in claimed:
            outbox.add(self.session, TOPIC, {"lead_id": str(lead_id), "step": step})
        await self.session.commit()
        return len(claimed)


def get_lead_service(session: SessionDep, settings: SettingsDep) -> LeadService:
    return LeadService(session, settings)


LeadServiceDep = Annotated[LeadService, Depends(get_lead_service)]
