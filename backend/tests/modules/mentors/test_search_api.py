from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.mentors.models import MentorProfile
from app.modules.skills.models import Skill
from app.modules.users.models import UserRole
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.mentors.test_mentors_api import create_skill, profile_body

pytestmark = pytest.mark.integration

MENTORS = "/api/v1/mentors"
START = datetime(2026, 1, 1, tzinfo=UTC)


class Catalog:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.count = 0

    async def add(
        self,
        name: str,
        *,
        headline: str = "Software engineer",
        rate: str = "50",
        skills: tuple[Skill, ...] = (),
        rating: str | None = None,
        reviews: int = 0,
        published: bool = True,
        active: bool = True,
    ) -> MentorProfile:
        self.count += 1
        user = await create_user(self.session, f"m{self.count}@example.com", role=UserRole.MENTOR)
        user.is_active = active
        profile = MentorProfile(
            user_id=user.id,
            display_name=name,
            headline=headline,
            bio="Bio",
            hourly_rate=Decimal(rate).quantize(Decimal("0.01")),
            years_of_experience=5,
            is_published=published,
            skills=list(skills),
            rating_avg=Decimal(rating) if rating else None,
            reviews_count=reviews if rating else 0,
            # Every row in one transaction would get the same now().
            created_at=START + timedelta(days=self.count),
        )
        self.session.add(profile)
        await self.session.flush()
        return profile


@pytest.fixture
def catalog(db_session: AsyncSession) -> Catalog:
    return Catalog(db_session)


async def search(api: AsyncClient, **params: Any) -> Any:
    response = await api.get(MENTORS, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def names(page: Any) -> list[str]:
    return [item["display_name"] for item in page["items"]]


async def test_lists_only_published_mentors_of_active_accounts(
    api: AsyncClient, catalog: Catalog
) -> None:
    await catalog.add("Olena")
    await catalog.add("Draft", published=False)
    await catalog.add("Blocked", active=False)

    page = await search(api)

    assert names(page) == ["Olena"]
    assert page["total"] == 1
    assert "bio" not in page["items"][0]


@pytest.mark.parametrize(
    ("q", "found"),
    [
        ("olena", ["Olena Kovalenko"]),
        ("olna", ["Olena Kovalenko"]),
        ("pyton", ["Olena Kovalenko"]),
        ("vue lead", ["Taras Melnyk"]),
        ("melnik", ["Taras Melnyk"]),
        ("zzzz", []),
        ("50%", []),
    ],
)
async def test_search_matches_substrings_and_typos(
    api: AsyncClient, catalog: Catalog, q: str, found: list[str]
) -> None:
    await catalog.add("Olena Kovalenko", headline="Senior Python engineer")
    await catalog.add("Taras Melnyk", headline="Vue lead")

    assert names(await search(api, q=q)) == found


async def test_search_ranks_the_closest_match_first(api: AsyncClient, catalog: Catalog) -> None:
    await catalog.add("Olga", headline="Python developer")
    await catalog.add("Olena", headline="Data engineer")

    assert names(await search(api, q="olena")) == ["Olena"]
    assert names(await search(api, q="olen", sort="newest"))[0] == "Olena"


async def test_skills_filter_matches_any_or_all(
    api: AsyncClient, db_session: AsyncSession, catalog: Catalog
) -> None:
    python, vue, go = [await create_skill(db_session, n) for n in ("Python", "Vue", "Go")]
    await catalog.add("Both", skills=(python, vue))
    await catalog.add("Python only", skills=(python,))
    await catalog.add("Go only", skills=(go,))
    wanted = [str(python.id), str(vue.id)]

    assert names(await search(api, skill_ids=wanted, sort="newest")) == ["Python only", "Both"]
    assert names(await search(api, skill_ids=wanted, skills_mode="all")) == ["Both"]
    assert names(await search(api, skill_ids=[*wanted, str(python.id)], skills_mode="all")) == [
        "Both"
    ]


async def test_price_and_rating_filters(api: AsyncClient, catalog: Catalog) -> None:
    await catalog.add("Cheap", rate="20", rating="4.90", reviews=10)
    await catalog.add("Middle", rate="50", rating="3.50", reviews=2)
    await catalog.add("Pricey", rate="120")

    assert names(await search(api, min_price="20", max_price="50", sort="price_asc")) == [
        "Cheap",
        "Middle",
    ]
    assert names(await search(api, min_price="50.01")) == ["Pricey"]
    assert names(await search(api, min_rating="4")) == ["Cheap"]


async def test_sort_orders(api: AsyncClient, catalog: Catalog) -> None:
    await catalog.add("A", rate="30", rating="4.00", reviews=1)
    await catalog.add("B", rate="10")
    await catalog.add("C", rate="20", rating="4.00", reviews=9)

    assert names(await search(api)) == ["C", "B", "A"]
    assert names(await search(api, sort="price_asc")) == ["B", "C", "A"]
    assert names(await search(api, sort="price_desc")) == ["A", "C", "B"]
    assert names(await search(api, sort="rating")) == ["C", "A", "B"]


async def test_pagination(api: AsyncClient, catalog: Catalog) -> None:
    for name in "ABCDE":
        await catalog.add(name)

    page = await search(api, page=2, size=2, sort="newest")

    assert names(page) == ["C", "B"]
    assert (page["total"], page["page"], page["size"], page["pages"]) == (5, 2, 2, 3)


@pytest.mark.parametrize(
    "params",
    [
        {"min_price": "50", "max_price": "10"},
        {"sort": "relevance"},
        {"q": "a"},
        {"min_rating": "6"},
        {"size": 101},
        {"skill_ids": "not-a-uuid"},
        {"skill_ids": [f"00000000-0000-0000-0000-{i:012}" for i in range(11)]},
    ],
)
async def test_invalid_search_is_422(api: AsyncClient, params: dict[str, Any]) -> None:
    response = await api.get(MENTORS, params=params)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_results_are_cached_until_a_profile_changes(
    api: AsyncClient, db_session: AsyncSession, catalog: Catalog
) -> None:
    python = await create_skill(db_session, "Python")
    await create_user(db_session, "olena@example.com", role=UserRole.MENTOR)
    headers = bearer(await login(api, "olena@example.com"))
    mentor = await catalog.add("Taras", rate="40")
    assert names(await search(api)) == ["Taras"]

    # A change that bypasses the service is not seen: the page comes from Redis.
    await db_session.execute(
        update(MentorProfile)
        .where(MentorProfile.id == mentor.id)
        .values(hourly_rate=Decimal("99.00"))
    )
    assert (await search(api))["items"][0]["hourly_rate"] == "40.00"

    # Any change through the service bumps the cache version.
    response = await api.put(f"{MENTORS}/me", json=profile_body(python), headers=headers)
    assert response.status_code == 200
    assert (await search(api))["items"][0]["hourly_rate"] == "99.00"
