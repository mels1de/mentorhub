from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.mentors import service
from app.modules.mentors.models import MentorProfile
from app.modules.users.models import UserRole
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.mentors.test_mentors_api import create_skill, profile_body
from tests.modules.mentors.test_search_api import MENTORS, Catalog, names, search

pytestmark = pytest.mark.integration

KYIV = (50.45, 30.52)
BROVARY = (50.51, 30.79)  # about 20 km from Kyiv
LVIV = (49.84, 24.03)  # about 470 km from Kyiv


@pytest.fixture
def catalog(db_session: AsyncSession) -> Catalog:
    return Catalog(db_session)


async def add_at(
    catalog: Catalog, name: str, place: tuple[float, float] | None, **fields: Any
) -> MentorProfile:
    profile = await catalog.add(name, **fields)
    if place is not None:
        profile.city, (profile.latitude, profile.longitude) = name, place
        await catalog.session.flush()
    return profile


@pytest.fixture
async def three_cities(catalog: Catalog) -> None:
    await add_at(catalog, "Lviv", LVIV, rate="20")
    await add_at(catalog, "Brovary", BROVARY, rate="30")
    await add_at(catalog, "Kyiv", KYIV, rate="90")
    await add_at(catalog, "Online", None)


CENTRE = {"lat": KYIV[0], "lng": KYIV[1]}


@pytest.mark.usefixtures("three_cities")
async def test_radius_keeps_only_mentors_nearby(api: AsyncClient) -> None:
    assert set(names(await search(api, **CENTRE, radius_km=25))) == {"Kyiv", "Brovary"}
    assert names(await search(api, **CENTRE, radius_km=15)) == ["Kyiv"]


@pytest.mark.usefixtures("three_cities")
async def test_distance_sort_is_nearest_first_with_online_mentors_last(api: AsyncClient) -> None:
    page = await search(api, **CENTRE, sort="distance")

    assert names(page) == ["Kyiv", "Brovary", "Lviv", "Online"]
    distances = [item["distance_km"] for item in page["items"]]
    assert distances[0] == 0
    assert 18 < distances[1] < 22
    assert 455 < distances[2] < 480
    assert distances[3] is None


@pytest.mark.usefixtures("three_cities")
async def test_location_combines_with_other_filters_and_pages(api: AsyncClient) -> None:
    assert names(await search(api, **CENTRE, radius_km=25, max_price="50")) == ["Brovary"]

    second = await search(api, **CENTRE, sort="distance", size=1, page=2)
    assert names(second) == ["Brovary"]
    assert second["total"] == 4


@pytest.mark.usefixtures("three_cities")
async def test_bbox_is_the_visible_rectangle(api: AsyncClient) -> None:
    assert set(names(await search(api, bbox="30,50,31,51"))) == {"Kyiv", "Brovary"}
    assert names(await search(api, bbox="23,49,25,50")) == ["Lviv"]


async def test_wide_bbox_has_straight_edges(api: AsyncClient, catalog: Catalog) -> None:
    # On a geography box the north edge bulges to ~67 degrees here and would match this point.
    await add_at(catalog, "North", (62.0, 0.0))

    assert names(await search(api, bbox="-80,40,80,60")) == []


async def test_bbox_across_the_180_degree_line(api: AsyncClient, catalog: Catalog) -> None:
    await add_at(catalog, "Fiji", (-17.0, 178.0))
    await add_at(catalog, "Samoa", (-14.0, -172.0))
    await add_at(catalog, "London", (51.5, -0.1))

    assert set(names(await search(api, bbox="170,-30,-170,0"))) == {"Fiji", "Samoa"}


@pytest.mark.parametrize(
    "params",
    [
        {"lat": 50},
        {"radius_km": 10},
        {"sort": "distance"},
        {"lat": 91, "lng": 0},
        {"lat": "nan", "lng": 0},
        {**CENTRE, "radius_km": 0},
        {**CENTRE, "radius_km": 501},
        {"bbox": "1,2,3"},
        {"bbox": "a,b,c,d"},
        {"bbox": "0,50,10,40"},
        {"bbox": "nan,0,1,1"},
        {"bbox": "-200,0,10,10"},
    ],
)
async def test_invalid_location_filters_are_422(api: AsyncClient, params: dict[str, Any]) -> None:
    assert (await api.get(MENTORS, params=params)).status_code == 422


async def test_map_returns_located_published_matches(api: AsyncClient, catalog: Catalog) -> None:
    await add_at(catalog, "Kyiv", KYIV, rate="90")
    await add_at(catalog, "Lviv", LVIV, rate="20")
    await add_at(catalog, "Draft", KYIV, published=False)
    await add_at(catalog, "Online", None)

    everyone = (await api.get(f"{MENTORS}/map")).json()
    cheap = (await api.get(f"{MENTORS}/map", params={"max_price": "50"})).json()

    assert {p["display_name"] for p in everyone["points"]} == {"Kyiv", "Lviv"}
    assert everyone["truncated"] is False
    assert [(p["lat"], p["lng"]) for p in cheap["points"]] == [LVIV]


async def test_map_is_capped_and_says_so(
    api: AsyncClient, catalog: Catalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "MAX_MAP_POINTS", 1)
    await add_at(catalog, "Good", KYIV, rating="4.00", reviews=1)
    await add_at(catalog, "Best", LVIV, rating="5.00", reviews=1)

    body = (await api.get(f"{MENTORS}/map")).json()

    assert [p["display_name"] for p in body["points"]] == ["Best"]
    assert body["truncated"] is True


async def test_saved_location_is_rounded_and_can_be_removed(
    api: AsyncClient, db_session: AsyncSession
) -> None:
    user = await create_user(db_session, "mentor@example.com", role=UserRole.MENTOR)
    headers = bearer(await login(api, user.email))
    skill = await create_skill(db_session, "Python")
    body = profile_body(skill)
    exact = {"city": "Kyiv", "country": "Ukraine", "lat": 50.450123, "lng": 30.523456}

    saved = await api.put(f"{MENTORS}/me", json={**body, "location": exact}, headers=headers)
    assert saved.status_code == 200, saved.text
    assert saved.json()["location"] == {**exact, "lat": 50.45, "lng": 30.52}

    removed = await api.put(f"{MENTORS}/me", json=body, headers=headers)
    assert removed.json()["location"] is None
    assert removed.json()["city"] is None
