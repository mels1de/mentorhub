import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.modules.auth.dependencies import MentorUser
from app.modules.availability.schemas import (
    AvailabilityRead,
    DateRange,
    MentorAvailability,
    OverrideWrite,
    WeeklyScheduleWrite,
    WindowsQuery,
)
from app.modules.availability.service import AvailabilityServiceDep

router = APIRouter(prefix="/mentors", tags=["availability"])


@router.get("/me/availability")
async def read_own_availability(
    user: MentorUser, availability: AvailabilityServiceDep
) -> AvailabilityRead:
    return await availability.get_own(user)


@router.put("/me/availability")
async def save_weekly_schedule(
    user: MentorUser, data: WeeklyScheduleWrite, availability: AvailabilityServiceDep
) -> AvailabilityRead:
    """Replace the time zone and all weekly windows. Overrides keep their local times."""
    return await availability.save_weekly(user, data)


@router.put("/me/availability/overrides")
async def set_overrides(
    user: MentorUser, data: OverrideWrite, availability: AvailabilityServiceDep
) -> AvailabilityRead:
    """Replace the windows of every date in the range; no windows = days off."""
    return await availability.set_overrides(user, data)


@router.delete("/me/availability/overrides")
async def clear_overrides(
    user: MentorUser,
    dates: Annotated[DateRange, Query()],
    availability: AvailabilityServiceDep,
) -> AvailabilityRead:
    """Return the dates in the range to the weekly schedule."""
    return await availability.clear_overrides(user, dates)


@router.get("/{mentor_id}/availability")
async def read_mentor_availability(
    mentor_id: uuid.UUID,
    query: Annotated[WindowsQuery, Query()],
    availability: AvailabilityServiceDep,
) -> MentorAvailability:
    """Free time of a published mentor in [start, end), at most 62 days, past times cut off.

    Bounded by the range instead of paginated: one page per calendar view.
    """
    return await availability.windows(mentor_id, query)
