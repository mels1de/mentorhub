import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, NamedTuple, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.core.pagination import PageParams
from app.modules.mentors.images import ImageType
from app.modules.skills.schemas import SkillRead

MAX_SKILLS = 15
MAX_SKILL_FILTERS = 10
MAX_AVATAR_BYTES = 2 * 1024 * 1024

# Postgres text can't hold NUL; single-line fields take no control characters at all.
Line = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\x00-\x1f\x7f]+$"),
]
Paragraphs = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\x00]+$")
]

# Always two decimals, so a response right after saving equals a later read from the database.
Rate = Annotated[
    Decimal,
    Field(ge=0, max_digits=8, decimal_places=2),
    AfterValidator(lambda rate: rate.quantize(Decimal("0.01"))),
]


# About 1 km: enough to find someone nearby, not enough to find their home.
LOCATION_DECIMALS = 2
MAX_RADIUS_KM = 500
MAX_MAP_POINTS = 1000

Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
_round = AfterValidator(lambda degrees: round(degrees, LOCATION_DECIMALS))


class MentorLocation(BaseModel):
    """An area. Coordinates are rounded on input; the exact ones are never stored."""

    city: Annotated[Line, Field(max_length=100)]
    country: Annotated[Line, Field(max_length=100)] | None = None
    lat: Annotated[Latitude, _round]
    lng: Annotated[Longitude, _round]


class MentorProfileWrite(BaseModel):
    display_name: Annotated[Line, Field(max_length=80)]
    headline: Annotated[Line, Field(max_length=120)]
    bio: Annotated[Paragraphs, Field(max_length=4000)]
    hourly_rate: Rate = Field(description="USD per hour.")
    years_of_experience: int = Field(ge=0, le=60)
    skill_ids: set[uuid.UUID] = Field(min_length=1, max_length=MAX_SKILLS)
    location: MentorLocation | None = Field(None, description="null: online only.")


class MentorCard(BaseModel):
    """A catalog entry: the profile without the long text."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    display_name: str
    headline: str
    hourly_rate: Decimal
    years_of_experience: int
    rating_avg: Decimal | None = Field(description="1.00-5.00; null until the first review.")
    reviews_count: int
    skills: list[SkillRead]
    created_at: datetime
    city: str | None = None
    country: str | None = None
    distance_km: float | None = Field(None, description="From lat/lng of the search.")
    avatar_url: str | None = Field(None, description="Presigned, valid for a limited time.")


class MentorRead(MentorCard):
    bio: str


class MentorSort(StrEnum):
    RELEVANCE = "relevance"
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"
    RATING = "rating"
    NEWEST = "newest"
    DISTANCE = "distance"


class SkillsMode(StrEnum):
    ANY = "any"
    ALL = "all"


class Bounds(NamedTuple):
    west: float
    south: float
    east: float
    north: float


class MentorFilters(BaseModel):
    """What the list and the map have in common."""

    q: Annotated[Line, Field(min_length=2, max_length=100)] | None = Field(
        None, description="Name or headline; tolerates typos."
    )
    skill_ids: list[uuid.UUID] = Field([], max_length=MAX_SKILL_FILTERS)
    skills_mode: SkillsMode = Field(SkillsMode.ANY, description="Match any or all of skill_ids.")
    min_price: Rate | None = None
    max_price: Rate | None = None
    min_rating: Decimal | None = Field(None, ge=1, le=5, max_digits=3, decimal_places=2)
    lat: Latitude | None = Field(None, description="Centre point, together with lng.")
    lng: Longitude | None = None
    radius_km: float | None = Field(None, gt=0, le=MAX_RADIUS_KM, allow_inf_nan=False)
    bbox: str | None = Field(
        None,
        max_length=100,
        description="Visible area: west,south,east,north. west > east crosses the 180° line.",
    )

    @model_validator(mode="after")
    def _check_filters(self) -> Self:
        low, high = self.min_price, self.max_price
        if low is not None and high is not None and low > high:
            raise ValueError("min_price must not exceed max_price.")
        if (self.lat is None) != (self.lng is None):
            raise ValueError("lat and lng go together.")
        if self.radius_km is not None and self.lat is None:
            raise ValueError("radius_km needs lat and lng.")
        if self.bbox is not None:
            _parse_bbox(self.bbox)
        # Duplicates would break the "all skills" count.
        self.skill_ids = sorted(set(self.skill_ids))
        return self

    @property
    def bounds(self) -> Bounds | None:
        return None if self.bbox is None else _parse_bbox(self.bbox)


class MentorSearchParams(PageParams, MentorFilters):
    sort: MentorSort | None = Field(None, description="Default: relevance with q, else newest.")

    @model_validator(mode="after")
    def _check_sort(self) -> Self:
        if self.sort is MentorSort.RELEVANCE and self.q is None:
            raise ValueError("Sorting by relevance needs a search query.")
        if self.sort is MentorSort.DISTANCE and self.lat is None:
            raise ValueError("Sorting by distance needs lat and lng.")
        return self

    @property
    def order(self) -> MentorSort:
        if self.sort is not None:
            return self.sort
        return MentorSort.RELEVANCE if self.q else MentorSort.NEWEST


class MapPoint(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    display_name: str
    headline: str
    hourly_rate: Decimal
    rating_avg: Decimal | None
    reviews_count: int
    city: str
    lat: float
    lng: float


class MapPoints(BaseModel):
    points: list[MapPoint]
    truncated: bool = Field(description=f"More than {MAX_MAP_POINTS} match; best rated shown.")


class OwnMentorRead(MentorRead):
    is_published: bool
    location: MentorLocation | None = None


class AvatarUploadRequest(BaseModel):
    content_type: ImageType
    content_length: int = Field(ge=1, le=MAX_AVATAR_BYTES)


class AvatarUpload(BaseModel):
    upload_id: uuid.UUID
    url: str = Field(description="PUT the file here, with exactly these headers.")
    headers: dict[str, str]


class AvatarConfirm(BaseModel):
    upload_id: uuid.UUID


def _parse_bbox(value: str) -> Bounds:
    try:
        bounds = Bounds(*(float(part) for part in value.split(",")))
    except (TypeError, ValueError) as exc:
        raise ValueError("bbox must be west,south,east,north.") from exc
    # Comparisons with NaN are false, so NaN fails here too.
    if not (-90 <= bounds.south < bounds.north <= 90):
        raise ValueError("bbox latitudes must be within -90..90, south first.")
    if not (-180 <= bounds.west <= 180 and -180 <= bounds.east <= 180):
        raise ValueError("bbox longitudes must be within -180..180.")
    return bounds
