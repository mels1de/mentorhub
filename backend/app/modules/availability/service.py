import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionDep
from app.modules.availability.exceptions import OverrideOutOfRangeError
from app.modules.availability.models import AvailabilityOverride, AvailabilityRule
from app.modules.availability.repository import AvailabilityRepository
from app.modules.availability.schemas import (
    OVERRIDE_HORIZON_DAYS,
    AvailabilityRead,
    AvailableWindow,
    DateRange,
    MentorAvailability,
    OverrideRead,
    OverrideWrite,
    TimeWindow,
    WeeklyScheduleWrite,
    WeeklyWindow,
    WindowsQuery,
)
from app.modules.availability.slots import Window, expand
from app.modules.mentors.models import MentorProfile
from app.modules.mentors.service import MentorService, MentorServiceDep
from app.modules.users.models import User


class AvailabilityService:
    def __init__(self, session: AsyncSession, mentors: MentorService) -> None:
        self.session = session
        self.repo = AvailabilityRepository(session)
        self.mentors = mentors

    async def get_own(self, user: User) -> AvailabilityRead:
        return await self._read(await self.mentors.get_own(user))

    async def save_weekly(self, user: User, data: WeeklyScheduleWrite) -> AvailabilityRead:
        # The row lock serialises concurrent saves of the same schedule.
        profile = await self.mentors.get_own(user, for_update=True)
        profile.timezone = data.timezone
        await self.repo.delete_rules(profile.id)
        self.repo.add_all(
            AvailabilityRule(
                mentor_id=profile.id, weekday=w.weekday, start_minute=w.start, end_minute=w.end
            )
            for w in data.weekly
        )
        await self.session.commit()
        return await self._read(profile)

    async def set_overrides(self, user: User, data: OverrideWrite) -> AvailabilityRead:
        profile = await self.mentors.get_own(user, for_update=True)
        today = _today(profile)
        if data.start_date < today or data.end_date > today + timedelta(OVERRIDE_HORIZON_DAYS):
            raise OverrideOutOfRangeError(
                f"Dates must be between today and {OVERRIDE_HORIZON_DAYS} days ahead."
            )
        # A day off is stored as one row without minutes.
        windows: list[TimeWindow | None] = [*data.windows] or [None]
        await self.repo.delete_overrides(profile.id, data.start_date, data.end_date)
        self.repo.add_all(
            AvailabilityOverride(
                mentor_id=profile.id,
                date=day,
                start_minute=w.start if w else None,
                end_minute=w.end if w else None,
            )
            for day in _dates(data)
            for w in windows
        )
        await self.session.commit()
        return await self._read(profile)

    async def clear_overrides(self, user: User, dates: DateRange) -> AvailabilityRead:
        profile = await self.mentors.get_own(user, for_update=True)
        await self.repo.delete_overrides(profile.id, dates.start_date, dates.end_date)
        await self.session.commit()
        return await self._read(profile)

    async def windows(self, mentor_id: uuid.UUID, query: WindowsQuery) -> MentorAvailability:
        profile = await self.mentors.get_published(mentor_id)
        tz = ZoneInfo(profile.timezone)
        start, end = max(query.start, datetime.now(UTC)), query.end
        if start >= end:
            return MentorAvailability(timezone=profile.timezone, windows=[])

        weekly: defaultdict[int, list[Window]] = defaultdict(list)
        for rule in await self.repo.rules(profile.id):
            weekly[rule.weekday].append((rule.start_minute, rule.end_minute))
        rows = await self.repo.overrides(
            profile.id, start.astimezone(tz).date(), end.astimezone(tz).date()
        )
        intervals = expand(
            tz=tz, weekly=weekly, overrides=_override_windows(rows), start=start, end=end
        )
        return MentorAvailability(
            timezone=profile.timezone,
            windows=[AvailableWindow(start=i.start, end=i.end) for i in intervals],
        )

    async def _read(self, profile: MentorProfile) -> AvailabilityRead:
        today = _today(profile)
        rules = await self.repo.rules(profile.id)
        rows = await self.repo.overrides(
            profile.id, today, today + timedelta(OVERRIDE_HORIZON_DAYS)
        )
        return AvailabilityRead(
            timezone=profile.timezone,
            # model_construct: trusted rows hold minutes, validation would expect "HH:MM".
            weekly=[
                WeeklyWindow.model_construct(
                    weekday=r.weekday, start=r.start_minute, end=r.end_minute
                )
                for r in rules
            ],
            overrides=[
                OverrideRead(
                    date=day,
                    windows=[TimeWindow.model_construct(start=s, end=e) for s, e in windows],
                )
                for day, windows in _override_windows(rows).items()
            ],
        )


def _today(profile: MentorProfile) -> date:
    return datetime.now(ZoneInfo(profile.timezone)).date()


def _dates(dates: DateRange) -> list[date]:
    days = (dates.end_date - dates.start_date).days
    return [dates.start_date + timedelta(n) for n in range(days + 1)]


def _override_windows(rows: Sequence[AvailabilityOverride]) -> dict[date, list[Window]]:
    """Rows sorted by date → windows per date; a day-off row gives an empty list."""
    by_date: dict[date, list[Window]] = {}
    for row in rows:
        windows = by_date.setdefault(row.date, [])
        if row.start_minute is not None and row.end_minute is not None:
            windows.append((row.start_minute, row.end_minute))
    return by_date


def get_availability_service(session: SessionDep, mentors: MentorServiceDep) -> AvailabilityService:
    return AvailabilityService(session, mentors)


AvailabilityServiceDep = Annotated[AvailabilityService, Depends(get_availability_service)]
