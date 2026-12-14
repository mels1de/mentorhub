import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.integrations.ports import GeoPoint, Place
from app.modules.geo.service import get_geocoder
from tests.fakes import FakeGeocoder

pytestmark = pytest.mark.integration

PLACES = "/api/v1/geo/places"


@pytest.fixture
def geocoder(app: FastAPI, api: AsyncClient) -> FakeGeocoder:
    kyiv = Place("Kyiv, Ukraine", GeoPoint(50.45, 30.52), "Kyiv", "Ukraine")
    fake = FakeGeocoder(places=[kyiv])
    app.dependency_overrides[get_geocoder] = lambda: fake
    return fake


async def test_finds_places_without_an_account(api: AsyncClient, geocoder: FakeGeocoder) -> None:
    response = await api.get(PLACES, params={"q": "Kyiv"})

    assert response.status_code == 200
    assert response.json() == [
        {"label": "Kyiv, Ukraine", "lat": 50.45, "lng": 30.52, "city": "Kyiv", "country": "Ukraine"}
    ]


async def test_same_query_is_answered_from_the_cache(
    api: AsyncClient, geocoder: FakeGeocoder
) -> None:
    await api.get(PLACES, params={"q": "Kyiv"})
    await api.get(PLACES, params={"q": "  kyiv "})

    assert geocoder.queries == ["kyiv"]


@pytest.mark.parametrize("q", ["", "k", "x" * 101, "a\x00b"])
async def test_bad_query_is_422(api: AsyncClient, geocoder: FakeGeocoder, q: str) -> None:
    assert (await api.get(PLACES, params={"q": q})).status_code == 422
    assert geocoder.queries == []
