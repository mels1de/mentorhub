from typing import Any

import httpx

from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.ports import GeoPoint, Place

# Areas only: a mentor's public location must never be a street address.
LAYERS = ("city", "district")
# The public server answers 403 to the HTTP library's default name.
USER_AGENT = "geo-search-client/1.0"


class PhotonGeocoder:
    """Photon (OpenStreetMap data). The public server allows occasional searches only."""

    def __init__(self, http: httpx.AsyncClient, base_url: str) -> None:
        self.http = http
        self.url = f"{base_url.rstrip('/')}/api/"

    async def search(self, query: str, *, limit: int) -> list[Place]:
        params: dict[str, Any] = {"q": query, "limit": limit, "lang": "en", "layer": LAYERS}
        try:
            response = await self.http.get(
                self.url, params=params, headers={"User-Agent": USER_AGENT}
            )
        except httpx.HTTPError as exc:
            raise IntegrationUnavailableError("Place search is unavailable.") from exc
        if response.status_code == 429 or response.status_code >= 500:
            raise IntegrationUnavailableError("Place search is unavailable.")
        try:
            response.raise_for_status()
            places = [_place(feature) for feature in response.json()["features"]]
        except (httpx.HTTPStatusError, ValueError, KeyError, TypeError) as exc:
            raise IntegrationError("Place search sent an unusable answer.") from exc
        # OpenStreetMap often has the same town as a node and as an area.
        return list({place.label: place for place in reversed(places)}.values())[::-1]


def _place(feature: dict[str, Any]) -> Place:
    properties = feature["properties"]
    lng, lat = feature["geometry"]["coordinates"]
    name = str(properties["name"])
    city = str(properties.get("city") or name)
    parts = [name, properties.get("city"), properties.get("state"), properties.get("country")]
    return Place(
        label=", ".join(dict.fromkeys(str(part) for part in parts if part)),
        point=GeoPoint(lat=float(lat), lng=float(lng)),
        city=city,
        country=properties.get("country"),
    )
