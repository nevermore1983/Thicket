"""Which days count as "on this day" in earlier years (docs/40-on-this-day-plan.md)."""

from __future__ import annotations

from calendar import isleap
from collections.abc import Iterable, Mapping
from datetime import date, timedelta

NEARBY = 3  # days either side, when no earlier year has anything on the exact date


def same_day(today: date, years_ago: int) -> date | None:
    """Today's date in an earlier year. For 29 February in an ordinary year, the 28th.
    None before the year 1, where Python's dates start."""
    year = today.year - years_ago
    if year < 1:
        return None
    try:
        return today.replace(year=year)
    except ValueError:
        return date(year, 2, 28)


def exact_days(today: date, first: date) -> dict[date, int]:
    """Today's date in each earlier year back to `first`: day -> how many years ago.
    On 28 February of an ordinary year that includes any 29 February, which has no day of
    its own that year."""
    out = {}
    for years in range(1, today.year - first.year + 1):
        day = same_day(today, years)
        if day is None:
            break
        if (day.month, day.day) == (today.month, today.day):
            out[day] = years
        next_day = day + timedelta(days=1)
        if (today.month, today.day) == (2, 28) and next_day.day == 29 and not isleap(today.year):
            out[next_day] = years
    return out


def nearby_days(today: date, first: date) -> dict[date, int]:
    """The days within NEARBY of today's date in each earlier year: day -> how many years
    ago. Counted back from today, so on 1 January last year's window starts in December."""
    out = {}
    for years in range(1, today.year - first.year + 2):  # one more: 30 December reaches 2 January
        day = same_day(today, years)
        if day is None:
            break
        for shift in range(-NEARBY, NEARBY + 1):
            try:
                out[day + timedelta(days=shift)] = years
            except OverflowError:  # before the year 1
                continue
    return out


def closest(today: date, days: Iterable[date], ago: Mapping[date, int]) -> list[date]:
    """One day for each year: the closest to today's date, the earlier of two as close."""
    best: dict[int, tuple[int, date]] = {}
    for day in days:
        years = ago[day]
        distance = abs((day - same_day(today, years)).days)
        if years not in best or (distance, day) < best[years]:
            best[years] = (distance, day)
    return [day for _, day in best.values()]
