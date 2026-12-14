from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from pydantic import TypeAdapter

from app.core.cache import VersionedCache
from app.db.redis import RedisDep
from app.integrations.ports import Geocoder
from app.modules.geo.schemas import PlaceRead

PLACES_TTL = timedelta(days=7)
MAX_PLACES = 5
_PLACES = TypeAdapter(list[PlaceRead])


class GeoService:
    def __init__(self, geocoder: Geocoder, cache: VersionedCache) -> None:
        self.geocoder = geocoder
        self.cache = cache

    async def search(self, query: str) -> list[PlaceRead]:
        query = " ".join(query.lower().split())

        async def load() -> list[PlaceRead]:
            places = await self.geocoder.search(query, limit=MAX_PLACES)
            return [
                PlaceRead(
                    label=place.label,
                    lat=place.point.lat,
                    lng=place.point.lng,
                    city=place.city,
                    country=place.country,
                )
                for place in places
            ]

        return await self.cache.get_or_load("places", query, _PLACES, load)


def get_geocoder(request: Request) -> Geocoder:
    geocoder: Geocoder = request.app.state.geocoder
    return geocoder


def get_geo_service(
    geocoder: Annotated[Geocoder, Depends(get_geocoder)], redis: RedisDep
) -> GeoService:
    # Towns don't move: keep answers far longer than the default TTL.
    return GeoService(geocoder, VersionedCache(redis, ttl=PLACES_TTL))


GeoServiceDep = Annotated[GeoService, Depends(get_geo_service)]
