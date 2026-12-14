from typing import Any

import httpx
import pytest

from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.geo.photon import PhotonGeocoder


def feature(name: str, lng: float, lat: float, **properties: Any) -> dict[str, Any]:
    return {
        "properties": {"name": name, **properties},
        "geometry": {"type": "Point", "coordinates": [lng, lat]},
    }


def geocoder(status: int = 200, **body: Any) -> tuple[PhotonGeocoder, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, json=body)

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return PhotonGeocoder(http, "https://geo.test/"), seen


async def test_reads_places_and_swaps_geojson_coordinate_order() -> None:
    photon, seen = geocoder(
        features=[
            feature("Podil", 30.5166, 50.4691, city="Kyiv", country="Ukraine"),
            feature("Kyiv", 30.5241, 50.4500, country="Ukraine"),
        ]
    )

    podil, kyiv = await photon.search("podil", limit=5)

    assert (podil.label, podil.city, podil.country) == ("Podil, Kyiv, Ukraine", "Kyiv", "Ukraine")
    assert (podil.point.lat, podil.point.lng) == (50.4691, 30.5166)
    assert (kyiv.label, kyiv.city) == ("Kyiv, Ukraine", "Kyiv")
    # No street or house layers: only areas can become a mentor's location.
    assert seen[0].url.params.get_list("layer") == ["city", "district"]
    assert "httpx" not in seen[0].headers["User-Agent"]


async def test_same_place_twice_is_listed_once_keeping_the_best_match() -> None:
    photon, _ = geocoder(
        features=[
            feature("Lviv", 24.0, 49.8, country="Ukraine"),
            feature("Lviv", 24.9, 49.9, country="Ukraine"),
        ]
    )

    places = await photon.search("lviv", limit=5)

    assert [place.point.lng for place in places] == [24.0]


@pytest.mark.parametrize("status", [429, 502])
async def test_overload_is_unavailable(status: int) -> None:
    photon, _ = geocoder(status)
    with pytest.raises(IntegrationUnavailableError):
        await photon.search("kyiv", limit=5)


@pytest.mark.parametrize("body", [{}, {"features": [{"properties": {}}]}])
async def test_unexpected_answer_is_an_upstream_error(body: dict[str, Any]) -> None:
    photon, _ = geocoder(**body)
    with pytest.raises(IntegrationError):
        await photon.search("kyiv", limit=5)
