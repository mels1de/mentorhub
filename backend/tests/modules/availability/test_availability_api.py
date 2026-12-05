from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User, UserRole
from app.modules.users.service import UserService
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.mentors.test_mentors_api import create_skill, profile_body

pytestmark = pytest.mark.integration

ME = "/api/v1/mentors/me"
OWN = f"{ME}/availability"
OVERRIDES = f"{OWN}/overrides"
KYIV = ZoneInfo("Europe/Kyiv")

type Headers = dict[str, str]


@pytest.fixture
async def mentor(db_session: AsyncSession) -> User:
    return await create_user(db_session, "mentor@example.com", role=UserRole.MENTOR)


@pytest.fixture
async def headers(api: AsyncClient, mentor: User) -> Headers:
    return bearer(await login(api, "mentor@example.com"))


@pytest.fixture
async def profile(api: AsyncClient, db_session: AsyncSession, headers: Headers) -> str:
    skill = await create_skill(db_session, "Python")
    response = await api.put(ME, json=profile_body(skill), headers=headers)
    assert response.status_code == 200, response.text
    mentor_id: str = response.json()["id"]
    return mentor_id


@pytest.fixture
async def published(
    api: AsyncClient, db_session: AsyncSession, mentor: User, headers: Headers, profile: str
) -> str:
    await UserService(db_session).mark_email_verified(mentor)
    response = await api.post(f"{ME}/publish", headers=headers)
    assert response.status_code == 200, response.text
    return profile


def weekly(*windows: tuple[int, str, str], timezone: str = "Europe/Kyiv") -> dict[str, Any]:
    return {
        "timezone": timezone,
        "weekly": [{"weekday": d, "start": s, "end": e} for d, s, e in windows],
    }


async def save_weekly(api: AsyncClient, headers: Headers, body: dict[str, Any]) -> Any:
    response = await api.put(OWN, json=body, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def set_overrides(
    api: AsyncClient, headers: Headers, start: date, end: date, *windows: tuple[str, str]
) -> Any:
    body = {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "windows": [{"start": s, "end": e} for s, e in windows],
    }
    response = await api.put(OVERRIDES, json=body, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def today_in_kyiv() -> date:
    return datetime.now(KYIV).date()


def next_monday() -> date:
    today = today_in_kyiv()
    return today + timedelta(days=7 - today.weekday())


def kyiv(day: date, hour: int) -> str:
    """A Kyiv wall time as the API returns it: UTC, ISO 8601 with Z."""
    instant = datetime.combine(day, time(hour), tzinfo=KYIV).astimezone(UTC)
    return instant.isoformat().replace("+00:00", "Z")


async def free_windows(api: AsyncClient, mentor_id: str, start: date, days: int) -> Any:
    params = {
        "start": f"{start.isoformat()}T00:00:00+02:00",
        "end": f"{(start + timedelta(days)).isoformat()}T00:00:00+02:00",
    }
    response = await api.get(f"/api/v1/mentors/{mentor_id}/availability", params=params)
    assert response.status_code == 200, response.text
    return response.json()


# --- own schedule ----------------------------------------------------------------------


async def test_new_profile_has_an_empty_schedule_in_utc(
    api: AsyncClient, headers: Headers, profile: str
) -> None:
    response = await api.get(OWN, headers=headers)

    assert response.status_code == 200
    assert response.json() == {"timezone": "UTC", "weekly": [], "overrides": []}


async def test_weekly_schedule_is_replaced_and_sorted(
    api: AsyncClient, headers: Headers, profile: str
) -> None:
    await save_weekly(api, headers, weekly((0, "09:00", "10:00"), (4, "10:00", "11:00")))

    saved = await save_weekly(
        api, headers, weekly((2, "22:00", "24:00"), (2, "08:30", "12:00"), (0, "18:00", "21:00"))
    )

    assert saved["timezone"] == "Europe/Kyiv"
    assert saved["weekly"] == [
        {"weekday": 0, "start": "18:00", "end": "21:00"},
        {"weekday": 2, "start": "08:30", "end": "12:00"},
        {"weekday": 2, "start": "22:00", "end": "24:00"},
    ]
    assert (await api.get(OWN, headers=headers)).json() == saved


@pytest.mark.parametrize(
    "body",
    [
        weekly(timezone="Mars/Olympus"),
        weekly(timezone="kyiv"),
        weekly((0, "10:00", "10:00")),
        weekly((0, "11:00", "10:00")),
        weekly((0, "10:00", "12:00"), (0, "11:00", "13:00")),
        weekly((0, "10:10", "11:00")),
        weekly((0, "10:00", "24:15")),
        weekly((0, "25:00", "26:00")),
        weekly((0, "1000", "1100")),
        weekly((7, "10:00", "11:00")),
        weekly(*[(0, f"{h:02}:00", f"{h:02}:30") for h in range(7)]),
    ],
)
async def test_invalid_weekly_schedule_is_422(
    api: AsyncClient, headers: Headers, profile: str, body: dict[str, Any]
) -> None:
    response = await api.put(OWN, json=body, headers=headers)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_own_schedule_needs_a_mentor_with_a_profile(
    api: AsyncClient, db_session: AsyncSession, headers: Headers
) -> None:
    assert (await api.get(OWN)).status_code == 401

    response = await api.get(OWN, headers=headers)
    assert response.status_code == 404
    assert response.json()["code"] == "mentor_not_found"

    await create_user(db_session, "mentee@example.com")
    mentee = bearer(await login(api, "mentee@example.com"))
    assert (await api.put(OWN, json=weekly(), headers=mentee)).status_code == 403


# --- overrides -------------------------------------------------------------------------


async def test_overrides_replace_dates_and_can_be_cleared(
    api: AsyncClient, headers: Headers, profile: str
) -> None:
    await save_weekly(api, headers, weekly(timezone="Europe/Kyiv"))
    day = today_in_kyiv() + timedelta(days=10)

    await set_overrides(api, headers, day, day + timedelta(days=2))
    result = await set_overrides(api, headers, day, day, ("14:00", "16:00"), ("10:00", "12:00"))

    assert result["overrides"] == [
        {
            "date": day.isoformat(),
            "windows": [{"start": "10:00", "end": "12:00"}, {"start": "14:00", "end": "16:00"}],
        },
        {"date": (day + timedelta(days=1)).isoformat(), "windows": []},
        {"date": (day + timedelta(days=2)).isoformat(), "windows": []},
    ]

    params = {"start_date": day.isoformat(), "end_date": (day + timedelta(days=1)).isoformat()}
    response = await api.delete(OVERRIDES, params=params, headers=headers)

    assert response.status_code == 200
    assert [o["date"] for o in response.json()["overrides"]] == [
        (day + timedelta(days=2)).isoformat()
    ]


@pytest.mark.parametrize("offset", [-1, 366])
async def test_override_outside_the_horizon_is_rejected(
    api: AsyncClient, headers: Headers, profile: str, offset: int
) -> None:
    await save_weekly(api, headers, weekly(timezone="Europe/Kyiv"))
    day = (today_in_kyiv() + timedelta(days=offset)).isoformat()
    body = {"start_date": day, "end_date": day, "windows": []}

    response = await api.put(OVERRIDES, json=body, headers=headers)

    assert response.status_code == 422
    assert response.json()["code"] == "override_out_of_range"


@pytest.mark.parametrize(("start", "end"), [(5, 4), (1, 63)])
async def test_invalid_override_range_is_422(
    api: AsyncClient, headers: Headers, profile: str, start: int, end: int
) -> None:
    today = today_in_kyiv()
    body = {
        "start_date": (today + timedelta(days=start)).isoformat(),
        "end_date": (today + timedelta(days=end)).isoformat(),
        "windows": [],
    }

    response = await api.put(OVERRIDES, json=body, headers=headers)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


# --- public free time ------------------------------------------------------------------


async def test_free_time_follows_the_weekly_rules_and_overrides(
    api: AsyncClient, headers: Headers, published: str
) -> None:
    monday = next_monday()
    await save_weekly(api, headers, weekly((0, "18:00", "21:00"), (1, "09:00", "10:00")))
    tuesday, wednesday = monday + timedelta(days=1), monday + timedelta(days=2)
    await set_overrides(api, headers, tuesday, tuesday)
    await set_overrides(api, headers, wednesday, wednesday, ("12:00", "13:00"))

    result = await free_windows(api, published, monday, days=3)

    assert result == {
        "timezone": "Europe/Kyiv",
        "windows": [
            {"start": kyiv(monday, 18), "end": kyiv(monday, 21)},
            {"start": kyiv(wednesday, 12), "end": kyiv(wednesday, 13)},
        ],
    }


async def test_changing_the_time_zone_moves_the_windows(
    api: AsyncClient, headers: Headers, published: str
) -> None:
    monday = next_monday()
    await save_weekly(api, headers, weekly((0, "18:00", "21:00"), timezone="UTC"))

    [window] = (await free_windows(api, published, monday, days=1))["windows"]

    assert window == {
        "start": f"{monday.isoformat()}T18:00:00Z",
        "end": f"{monday.isoformat()}T21:00:00Z",
    }


async def test_past_time_is_not_free(api: AsyncClient, headers: Headers, published: str) -> None:
    await save_weekly(api, headers, weekly(*[(d, "00:00", "24:00") for d in range(7)]))

    result = await free_windows(api, published, date(2020, 1, 1), days=2)

    assert result["windows"] == []


async def test_free_time_of_a_draft_profile_is_404(
    api: AsyncClient, headers: Headers, profile: str
) -> None:
    response = await api.get(
        f"/api/v1/mentors/{profile}/availability",
        params={"start": "2027-01-04T00:00:00Z", "end": "2027-01-05T00:00:00Z"},
    )

    assert response.status_code == 404
    assert response.json()["code"] == "mentor_not_found"


@pytest.mark.parametrize(
    "params",
    [
        {"start": "2027-01-04T00:00:00", "end": "2027-01-05T00:00:00"},
        {"start": "2027-01-05T00:00:00Z", "end": "2027-01-04T00:00:00Z"},
        {"start": "2027-01-01T00:00:00Z", "end": "2027-03-05T00:00:00Z"},
        {"start": "2027-01-04T00:00:00Z"},
    ],
)
async def test_invalid_free_time_range_is_422(
    api: AsyncClient, published: str, params: dict[str, str]
) -> None:
    response = await api.get(f"/api/v1/mentors/{published}/availability", params=params)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
