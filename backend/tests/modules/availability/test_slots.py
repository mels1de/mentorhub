from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.modules.availability.slots import Interval, Window, expand, subtract

KYIV = ZoneInfo("Europe/Kyiv")
MON, TUE, WED, SAT, SUN = 0, 1, 2, 5, 6


def utc(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def run(
    weekly: dict[int, list[Window]],
    start: str,
    end: str,
    overrides: dict[date, list[Window]] | None = None,
    tz: ZoneInfo = KYIV,
) -> list[tuple[str, str]]:
    found = expand(tz=tz, weekly=weekly, overrides=overrides or {}, start=utc(start), end=utc(end))
    return [(i.start.strftime("%m-%d %H:%M"), i.end.strftime("%m-%d %H:%M")) for i in found]


def test_weekly_rules_repeat_in_local_time() -> None:
    # Kyiv is UTC+2 in winter: Monday 18:00-21:00 local is 16:00-19:00 UTC.
    weekly = {MON: [(18 * 60, 21 * 60)], WED: [(9 * 60, 10 * 60), (12 * 60, 13 * 60)]}

    assert run(weekly, "2027-01-04T00:00", "2027-01-12T00:00") == [
        ("01-04 16:00", "01-04 19:00"),
        ("01-06 07:00", "01-06 08:00"),
        ("01-06 10:00", "01-06 11:00"),
        ("01-11 16:00", "01-11 19:00"),
    ]


def test_same_local_time_has_another_utc_offset_in_summer() -> None:
    weekly = {MON: [(18 * 60, 21 * 60)]}

    assert run(weekly, "2027-03-22T00:00", "2027-04-05T00:00") == [
        ("03-22 16:00", "03-22 19:00"),
        ("03-29 15:00", "03-29 18:00"),
    ]


def test_override_replaces_the_day_and_empty_override_is_a_day_off() -> None:
    weekly = {MON: [(18 * 60, 21 * 60)], TUE: [(18 * 60, 21 * 60)]}
    overrides: dict[date, list[Window]] = {
        date(2027, 1, 4): [(10 * 60, 11 * 60)],
        date(2027, 1, 5): [],
    }

    assert run(weekly, "2027-01-04T00:00", "2027-01-07T00:00", overrides) == [
        ("01-04 08:00", "01-04 09:00"),
    ]


def test_override_adds_a_day_without_weekly_rules() -> None:
    overrides: dict[date, list[Window]] = {date(2027, 1, 9): [(10 * 60, 12 * 60)]}

    assert run({}, "2027-01-04T00:00", "2027-01-11T00:00", overrides) == [
        ("01-09 08:00", "01-09 10:00"),
    ]


def test_windows_are_clipped_to_the_requested_range() -> None:
    weekly = {MON: [(18 * 60, 21 * 60)]}

    assert run(weekly, "2027-01-04T17:00", "2027-01-04T18:00") == [
        ("01-04 17:00", "01-04 18:00"),
    ]


def test_local_dates_follow_the_mentor_zone_not_utc() -> None:
    # Monday 00:30-01:30 in Kyiv is still Sunday in UTC.
    weekly = {MON: [(30, 90)]}

    assert run(weekly, "2027-01-03T00:00", "2027-01-04T00:00") == [
        ("01-03 22:30", "01-03 23:30"),
    ]


def test_windows_across_midnight_are_merged() -> None:
    weekly = {SAT: [(22 * 60, 24 * 60)], SUN: [(0, 2 * 60)]}

    assert run(weekly, "2027-01-09T00:00", "2027-01-11T00:00") == [
        ("01-09 20:00", "01-10 00:00"),
    ]


def test_spring_forward_shifts_skipped_times_and_shortens_windows() -> None:
    # 2027-03-28: Kyiv clocks jump 03:00 → 04:00 (01:00 UTC).
    sunday = date(2027, 3, 28)
    gap_only: dict[date, list[Window]] = {sunday: [(3 * 60, 4 * 60)]}
    across: dict[date, list[Window]] = {sunday: [(2 * 60, 5 * 60)]}

    assert run({}, "2027-03-27T00:00", "2027-03-29T00:00", gap_only) == []
    assert run({}, "2027-03-27T00:00", "2027-03-29T00:00", across) == [
        ("03-28 00:00", "03-28 02:00"),
    ]


def test_fall_back_lengthens_windows_by_the_repeated_hour() -> None:
    # 2027-10-31: Kyiv clocks go back 04:00 → 03:00, so 03:00-04:00 happens twice.
    sunday = date(2027, 10, 31)
    overrides: dict[date, list[Window]] = {sunday: [(3 * 60, 4 * 60)]}

    [interval] = expand(
        tz=KYIV,
        weekly={},
        overrides=overrides,
        start=utc("2027-10-30T00:00"),
        end=utc("2027-11-01T00:00"),
    )

    assert interval == Interval(utc("2027-10-31T00:00"), utc("2027-10-31T02:00"))
    assert interval.end - interval.start == timedelta(hours=2)


def test_zone_east_of_utc_by_a_fraction_of_an_hour() -> None:
    weekly = {MON: [(9 * 60, 10 * 60)]}

    assert run(weekly, "2027-01-04T00:00", "2027-01-05T00:00", tz=ZoneInfo("Asia/Kolkata")) == [
        ("01-04 03:30", "01-04 04:30"),
    ]


def test_subtract_cuts_busy_time_out_of_free_windows() -> None:
    free = [
        Interval(utc("2027-01-04T08:00"), utc("2027-01-04T12:00")),
        Interval(utc("2027-01-04T14:00"), utc("2027-01-04T16:00")),
    ]
    busy = [
        Interval(utc("2027-01-04T15:00"), utc("2027-01-04T17:00")),
        Interval(utc("2027-01-04T08:00"), utc("2027-01-04T09:00")),
        Interval(utc("2027-01-04T10:00"), utc("2027-01-04T10:30")),
        Interval(utc("2027-01-04T12:00"), utc("2027-01-04T13:00")),
    ]

    assert subtract(free, busy) == [
        Interval(utc("2027-01-04T09:00"), utc("2027-01-04T10:00")),
        Interval(utc("2027-01-04T10:30"), utc("2027-01-04T12:00")),
        Interval(utc("2027-01-04T14:00"), utc("2027-01-04T15:00")),
    ]


def test_subtract_can_remove_a_whole_window() -> None:
    free = [Interval(utc("2027-01-04T08:00"), utc("2027-01-04T09:00"))]
    busy = [Interval(utc("2027-01-04T07:00"), utc("2027-01-04T10:00"))]

    assert subtract(free, busy) == []
    assert subtract(free, []) == free
