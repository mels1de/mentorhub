from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import StringConstraints

from app.core.rate_limit import rate_limit
from app.modules.geo.schemas import PlaceRead
from app.modules.geo.service import GeoServiceDep

router = APIRouter(prefix="/geo", tags=["geo"])

LIMIT_PLACES = Depends(rate_limit("places", limit=30, window=timedelta(minutes=1)))
PlaceQuery = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=2, max_length=100, pattern=r"^[^\x00-\x1f\x7f]+$"
    ),
    Query(description="A town or district."),
]


@router.get("/places", dependencies=[LIMIT_PLACES])
async def search_places(q: PlaceQuery, geo: GeoServiceDep) -> list[PlaceRead]:
    """Towns and districts by name. Goes through us, so the geocoder never sees the visitor."""
    return await geo.search(q)
