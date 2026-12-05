import re
from datetime import date, datetime, timedelta
from functools import cache
from itertools import pairwise
from typing import Annotated, Self
from zoneinfo import available_timezones

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    Field,
    PlainSerializer,
    WithJsonSchema,
    model_validator,
)

MAX_WINDOWS_PER_DAY = 6
MAX_RANGE_DAYS = 62
OVERRIDE_HORIZON_DAYS = 365

_CLOCK = re.compile(r"([01]\d|2[0-4]):([0-5]\d)")


def _parse_clock(value: object) -> int:
    if not isinstance(value, str) or not (match := _CLOCK.fullmatch(value)):
        raise ValueError("Use the HH:MM format, from 00:00 to 24:00.")
    return int(match[1]) * 60 + int(match[2])


# "HH:MM" on the wire, minutes since midnight in Python and in the database.
ClockTime = Annotated[
    int,
    BeforeValidator(_parse_clock),
    Field(ge=0, le=1440, multiple_of=15),
    PlainSerializer(lambda minutes: f"{minutes // 60:02}:{minutes % 60:02}", return_type=str),
    WithJsonSchema({"type": "string", "pattern": r"^([01]\d|2[0-4]):[0-5]\d$", "example": "18:30"}),
]


@cache
def _zones() -> frozenset[str]:
    return frozenset(available_timezones())


def _known_zone(name: str) -> str:
    if name not in _zones():
        raise ValueError("Unknown time zone. Use an IANA name such as Europe/Kyiv.")
    return name


TimeZoneName = Annotated[
    str, Field(max_length=64, examples=["Europe/Kyiv"]), AfterValidator(_known_zone)
]


class TimeWindow(BaseModel):
    start: ClockTime
    end: ClockTime

    @model_validator(mode="after")
    def _start_before_end(self) -> Self:
        if self.start >= self.end:
            raise ValueError("A window must end after it starts.")
        return self


def _check_day(windows: list[TimeWindow]) -> list[TimeWindow]:
    windows = sorted(windows, key=lambda w: w.start)
    if len(windows) > MAX_WINDOWS_PER_DAY:
        raise ValueError(f"At most {MAX_WINDOWS_PER_DAY} windows per day.")
    for previous, current in pairwise(windows):
        if current.start < previous.end:
            raise ValueError("Windows of the same day must not overlap.")
    return windows


DayWindows = Annotated[list[TimeWindow], AfterValidator(_check_day)]


class WeeklyWindow(TimeWindow):
    weekday: int = Field(ge=0, le=6, description="0 = Monday … 6 = Sunday.")


class WeeklyScheduleWrite(BaseModel):
    timezone: TimeZoneName
    weekly: list[WeeklyWindow] = Field(max_length=7 * MAX_WINDOWS_PER_DAY)

    @model_validator(mode="after")
    def _check_days(self) -> Self:
        for weekday in range(7):
            _check_day([w for w in self.weekly if w.weekday == weekday])
        self.weekly.sort(key=lambda w: (w.weekday, w.start))
        return self


class DateRange(BaseModel):
    start_date: date
    end_date: date = Field(description="Inclusive.")

    @model_validator(mode="after")
    def _check_range(self) -> Self:
        if self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date.")
        if self.end_date - self.start_date >= timedelta(days=MAX_RANGE_DAYS):
            raise ValueError(f"At most {MAX_RANGE_DAYS} days at once.")
        return self


class OverrideWrite(DateRange):
    windows: DayWindows = Field(description="Applied to every date in the range; empty = day off.")


class OverrideRead(BaseModel):
    date: date
    windows: list[TimeWindow]


class AvailabilityRead(BaseModel):
    timezone: str
    weekly: list[WeeklyWindow]
    overrides: list[OverrideRead] = Field(description="From today on, in the mentor's zone.")


class WindowsQuery(BaseModel):
    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode="after")
    def _check_range(self) -> Self:
        if self.end <= self.start:
            raise ValueError("end must be after start.")
        if self.end - self.start > timedelta(days=MAX_RANGE_DAYS):
            raise ValueError(f"At most {MAX_RANGE_DAYS} days at once.")
        return self


class AvailableWindow(BaseModel):
    start: datetime
    end: datetime


class MentorAvailability(BaseModel):
    timezone: str
    windows: list[AvailableWindow] = Field(description="Free time in UTC, sorted, merged.")
