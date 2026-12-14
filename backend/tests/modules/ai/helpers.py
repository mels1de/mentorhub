import json
from decimal import Decimal
from typing import Any

from httpx import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.indexing import Indexer
from app.modules.mentors.models import MentorProfile
from app.modules.users.models import UserRole
from tests.fakes import FakeEmbeddings
from tests.modules.auth.helpers import create_user


def events(response: Response) -> list[dict[str, Any]]:
    """The JSON payloads of a server-sent events response."""
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    return [
        json.loads(line.removeprefix("data: "))
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]


async def add_mentor(
    session: AsyncSession,
    name: str,
    bio: str,
    *,
    rate: str = "50.00",
    published: bool = True,
    active: bool = True,
) -> MentorProfile:
    email = f"{name.lower().replace(' ', '.')}@example.com"
    user = await create_user(session, email, role=UserRole.MENTOR)
    user.is_active = active
    profile = MentorProfile(
        user_id=user.id,
        display_name=name,
        headline="Engineer",
        bio=bio,
        hourly_rate=Decimal(rate),
        years_of_experience=5,
        is_published=published,
        skills=[],
    )
    session.add(profile)
    await session.commit()
    return profile


async def index_mentors(session: AsyncSession) -> int:
    return await Indexer(session, FakeEmbeddings()).mentors()
