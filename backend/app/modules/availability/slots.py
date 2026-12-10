from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

type Window = tuple[int, int]
"""Start and end in minutes since local midnight; the end may be 1440."""


@dataclass(frozen=True, slots=True)
class Interval:
    start: datetime
    end: datetime


def expand(
    *,
    tz: ZoneInfo,
    weekly: Mapping[int, Sequence[Window]],
    overrides: Mapping[date, Sequence[Window]],
    start: datetime,
    end: datetime,
) -> list[Interval]:
    """Concrete UTC intervals in [start, end) for rules written in the mentor's wall-clock time.

    An override replaces that date's weekly windows; an empty override is a day off.
    Wall times are resolved by PEP 495 with fold=0: a time skipped by a DST jump moves
    forward by the jump (03:30 → 04:30), a repeated time means its first occurrence.
    """
    found: list[Interval] = []
    day = start.astimezone(tz).date()
    last = end.astimezone(tz).date()
    while day <= last:
        windows = overrides.get(day, weekly.get(day.weekday(), ()))
        for start_minute, end_minute in windows:
            lo = max(_instant(day, start_minute, tz), start)
            hi = min(_instant(day, end_minute, tz), end)
            if lo < hi:
                found.append(Interval(lo, hi))
        day += timedelta(days=1)
    return _merge(found)


def _instant(day: date, minute: int, tz: ZoneInfo) -> datetime:
    # Aware arithmetic with one tzinfo is wall-clock arithmetic: +1440 min is the next midnight.
    wall = datetime.combine(day, time(), tzinfo=tz) + timedelta(minutes=minute)
    return wall.astimezone(UTC)


def _merge(intervals: list[Interval]) -> list[Interval]:
    """Sort and join overlapping or touching intervals (e.g. 22:00-24:00 + 00:00-02:00)."""
    merged: list[Interval] = []
    for interval in sorted(intervals, key=lambda i: i.start):
        if merged and interval.start <= merged[-1].end:
            if interval.end > merged[-1].end:
                merged[-1] = Interval(merged[-1].start, interval.end)
        else:
            merged.append(interval)
    return merged


def subtract(free: list[Interval], busy: Sequence[Interval]) -> list[Interval]:
    """Parts of the sorted, disjoint `free` intervals not covered by any of `busy`."""
    taken = sorted(busy, key=lambda i: i.start)
    result: list[Interval] = []
    for interval in free:
        start = interval.start
        for block in taken:
            if block.end <= start or block.start >= interval.end:
                continue
            if block.start > start:
                result.append(Interval(start, block.start))
            start = max(start, block.end)
        if start < interval.end:
            result.append(Interval(start, interval.end))
    return result
