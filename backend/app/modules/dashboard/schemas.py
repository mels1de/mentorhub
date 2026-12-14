import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.bookings.models import BookingStatus
from app.modules.users.models import UserRole


class WeekStats(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    start: date = Field(description="Monday, in UTC.")
    sessions: int
    amount: Decimal


class SessionStats(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    by_status: dict[BookingStatus, int]
    upcoming: int = Field(description="Confirmed and not over yet.")
    minutes: int = Field(description="Length of all completed sessions.")
    amount: Decimal = Field(description="Agreed price of all completed sessions, in USD.")
    people: int = Field(description="Different people met: mentors of a mentee, else mentees.")
    weeks: list[WeekStats] = Field(description="Completed sessions, last 12 weeks, oldest first.")


class SkillCount(BaseModel):
    id: uuid.UUID
    name: str
    mentors: int


class PlatformStats(BaseModel):
    mentors: int
    sessions: int = Field(description="Completed so far.")
    reviews: int
    rating_avg: Decimal | None
    top_skills: list[SkillCount]


class MentorDashboard(BaseModel):
    sessions: SessionStats
    rating_avg: Decimal | None
    reviews_count: int
    ratings: dict[int, int] = Field(description="Number of reviews per star, 1 to 5.")
    is_published: bool


class AdminDashboard(BaseModel):
    users: dict[UserRole, int]
    published_mentors: int
    leads_30_days: int
    sessions: SessionStats
    top_skills: list[SkillCount]
