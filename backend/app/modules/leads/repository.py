import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timedelta

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import PageParams
from app.db.pagination import paginate_offset
from app.modules.leads.models import FOLLOWUP_DAYS, Lead

CLAIM_BATCH = 200


class LeadRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def by_email(self, email: str) -> Lead | None:
        return await self.session.scalar(select(Lead).where(Lead.email == email))

    async def get(self, lead_id: uuid.UUID) -> Lead | None:
        return await self.session.get(Lead, lead_id)

    def add(self, lead: Lead) -> None:
        self.session.add(lead)

    async def page(
        self, params: PageParams, q: str | None, intent: str | None
    ) -> tuple[list[Lead], int]:
        stmt = select(Lead).order_by(Lead.created_at.desc(), Lead.id.desc())
        if q:
            pattern = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            stmt = stmt.where(
                or_(Lead.name.ilike(pattern, escape="\\"), Lead.email.ilike(pattern, escape="\\"))
            )
        if intent:
            stmt = stmt.where(Lead.intent == intent)
        return await paginate_offset(self.session, stmt, params)

    async def stream_all(self) -> AsyncIterator[Lead]:
        result = await self.session.stream_scalars(select(Lead).order_by(Lead.created_at))
        async for lead in result:
            yield lead

    async def claim_due_followups(self, now: datetime) -> list[tuple[uuid.UUID, int]]:
        """Advance every lead whose next email is due and return (lead id, step to send).

        One statement: the step counter moves and the next date is set in the same UPDATE,
        and SKIP LOCKED lets concurrent runs split the rows, so no email is sent twice.
        """
        due = (
            select(Lead.id)
            .where(Lead.next_followup_at <= now, Lead.unsubscribed_at.is_(None))
            .order_by(Lead.next_followup_at)
            .limit(CLAIM_BATCH)
            .with_for_update(skip_locked=True)
        )
        # CASE sees the old followups_sent: after step k the next one is FOLLOWUP_DAYS[k + 1].
        next_at = case(
            *[
                (Lead.followups_sent == k, Lead.created_at + timedelta(days=FOLLOWUP_DAYS[k + 1]))
                for k in range(len(FOLLOWUP_DAYS) - 1)
            ],
            else_=None,
        )
        stmt = (
            update(Lead)
            .where(Lead.id.in_(due))
            .values(followups_sent=Lead.followups_sent + 1, next_followup_at=next_at)
            .returning(Lead.id, Lead.followups_sent - 1)
            .execution_options(synchronize_session=False)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(lead_id, step) for lead_id, step in rows]

    async def count(self) -> int:
        return (await self.session.scalar(select(func.count()).select_from(Lead))) or 0

    async def count_since(self, moment: datetime) -> int:
        stmt = select(func.count()).select_from(Lead).where(Lead.created_at >= moment)
        return (await self.session.scalar(stmt)) or 0
