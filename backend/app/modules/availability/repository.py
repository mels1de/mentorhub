import uuid
from collections.abc import Iterable, Sequence
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.availability.models import AvailabilityOverride, AvailabilityRule


class AvailabilityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def rules(self, mentor_id: uuid.UUID) -> Sequence[AvailabilityRule]:
        stmt = (
            select(AvailabilityRule)
            .where(AvailabilityRule.mentor_id == mentor_id)
            .order_by(AvailabilityRule.weekday, AvailabilityRule.start_minute)
        )
        return (await self.session.scalars(stmt)).all()

    async def overrides(
        self, mentor_id: uuid.UUID, start: date, end: date
    ) -> Sequence[AvailabilityOverride]:
        stmt = (
            select(AvailabilityOverride)
            .where(
                AvailabilityOverride.mentor_id == mentor_id,
                AvailabilityOverride.date.between(start, end),
            )
            .order_by(AvailabilityOverride.date, AvailabilityOverride.start_minute)
        )
        return (await self.session.scalars(stmt)).all()

    async def delete_rules(self, mentor_id: uuid.UUID) -> None:
        await self.session.execute(
            delete(AvailabilityRule).where(AvailabilityRule.mentor_id == mentor_id)
        )

    async def delete_overrides(self, mentor_id: uuid.UUID, start: date, end: date) -> None:
        await self.session.execute(
            delete(AvailabilityOverride).where(
                AvailabilityOverride.mentor_id == mentor_id,
                AvailabilityOverride.date.between(start, end),
            )
        )

    def add_all(self, rows: Iterable[AvailabilityRule | AvailabilityOverride]) -> None:
        self.session.add_all(rows)
