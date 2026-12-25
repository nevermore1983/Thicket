"""Which days the "On this day" card looks at (docs/40-on-this-day-plan.md)."""

from datetime import date, timedelta

from wildlife.domain.on_this_day import closest, exact_days, nearby_days


def test_the_same_date_in_every_earlier_year():
    assert exact_days(date(2026, 12, 25), date(2023, 7, 1)) == {
        date(2025, 12, 25): 1,
        date(2024, 12, 25): 2,
        date(2023, 12, 25): 3,
    }
    assert exact_days(date(2026, 12, 25), date(2026, 1, 1)) == {}  # nothing before this year
    assert exact_days(date(2026, 12, 25), date(2027, 1, 1)) == {}  # a sighting dated ahead


def test_29_february_shows_on_the_28th_in_ordinary_years():
    first = date(2023, 1, 1)
    assert exact_days(date(2026, 2, 28), first) == {
        date(2025, 2, 28): 1,
        date(2024, 2, 28): 2,
        date(2024, 2, 29): 2,
        date(2023, 2, 28): 3,
    }
    # a leap year has its own 29th, so the 28th keeps to itself
    assert date(2024, 2, 29) not in exact_days(date(2028, 2, 28), first)
    assert exact_days(date(2028, 2, 29), first) == {date(2024, 2, 29): 4}


def test_nearby_days_are_counted_back_from_today():
    today = date(2027, 1, 1)
    ago = nearby_days(today, date(2025, 12, 30))
    assert ago[date(2025, 12, 30)] == 1  # "a year ago", though it's two calendar years back
    assert ago[date(2026, 1, 4)] == 1
    assert date(2025, 12, 28) not in ago and date(2026, 1, 5) not in ago
    assert date(2026, 12, 31) not in ago  # yesterday isn't an earlier year
    # and the other way: 2 January 2024 is close to 30 December 2023, three years back
    assert nearby_days(date(2026, 12, 30), date(2024, 1, 2))[date(2024, 1, 2)] == 3
    assert max(nearby_days(today, date(1900, 1, 1))) <= today - timedelta(days=360)
    assert date(2024, 2, 28) in nearby_days(date(2028, 2, 29), date(2024, 1, 1))


def test_very_old_dates_are_safe():
    """A mistyped year (0001) must not stop the dashboard from opening."""
    first = date(1, 1, 1)
    assert exact_days(date(2026, 1, 2), first)[date(1, 1, 2)] == 2025
    assert nearby_days(date(2026, 1, 2), first)[date(1, 1, 1)] == 2025


def test_the_closest_day_of_each_year():
    today = date(2026, 6, 10)
    ago = nearby_days(today, date(2020, 1, 1))
    days = [date(2025, 6, 7), date(2025, 6, 11), date(2023, 6, 12), date(2023, 6, 8)]
    assert closest(today, days, ago) == [date(2025, 6, 11), date(2023, 6, 8)]
