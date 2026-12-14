from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import Depends
from pydantic import TypeAdapter

from app.core.cache import CacheDep, VersionedCache
from app.modules.bookings.models import BookingStatus
from app.modules.bookings.service import BookingService, BookingServiceDep
from app.modules.dashboard.schemas import (
    AdminDashboard,
    MentorDashboard,
    PlatformStats,
    SessionStats,
    SkillCount,
)
from app.modules.leads.service import LeadService, LeadServiceDep
from app.modules.mentors.service import MentorService, MentorServiceDep
from app.modules.reviews.service import ReviewService, ReviewServiceDep
from app.modules.users.models import User
from app.modules.users.service import UserService, UserServiceDep

PLATFORM_CACHE = "platform"
TOP_SKILLS = 8

_PLATFORM = TypeAdapter(PlatformStats)


class DashboardService:
    """Puts together numbers that the other modules count."""

    def __init__(
        self,
        bookings: BookingService,
        mentors: MentorService,
        reviews: ReviewService,
        users: UserService,
        leads: LeadService,
        cache: VersionedCache,
    ) -> None:
        self.bookings = bookings
        self.mentors = mentors
        self.reviews = reviews
        self.users = users
        self.leads = leads
        self.cache = cache

    async def platform(self) -> PlatformStats:
        # Open to everyone and the same for everyone; nobody minds numbers 5 minutes old.
        return await self.cache.get_or_load(PLATFORM_CACHE, None, _PLATFORM, self._platform)

    async def mentee(self, user: User) -> SessionStats:
        return SessionStats.model_validate(await self.bookings.stats(mentee_id=user.id))

    async def mentor(self, user: User) -> MentorDashboard:
        profile = await self.mentors.get_own(user)
        return MentorDashboard(
            sessions=SessionStats.model_validate(await self.bookings.stats(mentor_id=profile.id)),
            rating_avg=profile.rating_avg,
            reviews_count=profile.reviews_count,
            ratings=await self.reviews.distribution(profile.id),
            is_published=profile.is_published,
        )

    async def admin(self) -> AdminDashboard:
        mentors, _, _ = await self.mentors.totals()
        return AdminDashboard(
            users=await self.users.count_by_role(),
            published_mentors=mentors,
            leads_30_days=await self.leads.count_since(datetime.now(UTC) - timedelta(days=30)),
            sessions=SessionStats.model_validate(await self.bookings.stats()),
            top_skills=await self._top_skills(),
        )

    async def _platform(self) -> PlatformStats:
        mentors, reviews, average = await self.mentors.totals()
        sessions = await self.bookings.stats()
        return PlatformStats(
            mentors=mentors,
            sessions=sessions.by_status[BookingStatus.COMPLETED],
            reviews=reviews,
            rating_avg=None if average is None else average.quantize(Decimal("0.01")),
            top_skills=await self._top_skills(),
        )

    async def _top_skills(self) -> list[SkillCount]:
        return [
            SkillCount(id=skill.id, name=skill.name, mentors=count)
            for skill, count in await self.mentors.top_skills(TOP_SKILLS)
        ]


def get_dashboard_service(
    bookings: BookingServiceDep,
    mentors: MentorServiceDep,
    reviews: ReviewServiceDep,
    users: UserServiceDep,
    leads: LeadServiceDep,
    cache: CacheDep,
) -> DashboardService:
    return DashboardService(bookings, mentors, reviews, users, leads, cache)


DashboardServiceDep = Annotated[DashboardService, Depends(get_dashboard_service)]
