"""What the "On this day" card finds in a library (docs/40-on-this-day-plan.md)."""

from datetime import date

import pytest

from helpers import taxon_id
from wildlife.domain.codes import Identification
from wildlife.domain.filters import SightingFilter
from wildlife.domain.models import PlaceDraft, SightingDraft

TODAY = date(2026, 12, 25)
ROBIN, FOX, DARTER = "Erithacus rubecula", "Vulpes vulpes", "Sympetrum striolatum"


@pytest.fixture(autouse=True)
def christmas(ctx):
    ctx.set_today(TODAY)


def add(ctx, sci, day, time=None, **kw):
    return ctx.sightings.save(
        SightingDraft(taxon_id=taxon_id(ctx, sci), observed_date=day, observed_time=time, **kw)
    ).sighting


def found(ctx, today=TODAY):
    result = ctx.calendar.on_this_day(today)
    return [(d.summary.day, d.years_ago) for d in result.days], result.nearby


def test_nothing_to_show(ctx):
    assert found(ctx) == ([], False)  # an empty library
    add(ctx, ROBIN, TODAY)
    add(ctx, ROBIN, date(2026, 12, 24))
    add(ctx, ROBIN, date(2025, 12, 21))  # 4 days away
    assert found(ctx) == ([], False)


def test_earlier_years_newest_first(ctx):
    for year in (2022, 2026, 2025):
        add(ctx, ROBIN, date(year, 12, 25))
    add(ctx, ROBIN, date(2024, 12, 24))  # the day before: not needed, as there are exact ones
    assert found(ctx) == ([(date(2025, 12, 25), 1), (date(2022, 12, 25), 4)], False)


def test_the_closest_days_when_the_date_has_nothing(ctx):
    add(ctx, ROBIN, date(2025, 12, 22))
    add(ctx, ROBIN, date(2025, 12, 26))
    add(ctx, ROBIN, date(2023, 12, 28))
    assert found(ctx) == ([(date(2025, 12, 26), 1), (date(2023, 12, 28), 3)], True)


def test_over_new_year(ctx):
    ctx.set_today(date(2027, 1, 1))
    add(ctx, ROBIN, date(2025, 12, 30))
    add(ctx, ROBIN, date(2026, 12, 31))  # yesterday
    assert found(ctx, date(2027, 1, 1)) == ([(date(2025, 12, 30), 1)], True)


def test_deleted_sightings_are_left_out(ctx):
    s = add(ctx, ROBIN, date(2025, 12, 25))
    ctx.sightings.delete([s.id])
    assert found(ctx) == ([], False)
    add(ctx, ROBIN, date(2025, 12, 23))
    assert found(ctx) == ([(date(2025, 12, 23), 1)], True)  # the exact date has none now
    ctx.sightings.restore([s.id])
    assert found(ctx)[0] == [(date(2025, 12, 25), 1)]


def test_a_day_names_lifers_first_and_where_it_was(ctx):
    marsh = ctx.places.save(PlaceDraft(name="Marsh", latitude=51.5, longitude=0.2)).id
    add(ctx, ROBIN, date(2020, 1, 1))
    day = date(2025, 12, 25)
    add(ctx, ROBIN, day, "08:00", place_id=marsh)
    add(ctx, ROBIN, day, "08:05", place_id=marsh)
    add(ctx, FOX, day, "09:00", location_text="A lane")  # first ever
    add(ctx, FOX, day, "09:30")
    (past,) = ctx.calendar.on_this_day(TODAY).days
    assert past.summary.names == ("Red Fox", "Robin") and past.summary.lifers == 1
    assert (past.summary.sightings, past.summary.species) == (4, 2)
    assert (past.place, past.places, past.photo_id) == ("Marsh", 2, None)


def test_lifers_agree_with_the_calendar(ctx):
    """The card works lifers out with its own, quicker query."""
    add(ctx, DARTER, date(2025, 12, 25), identification=Identification.PROBABLE)
    add(ctx, FOX, date(2025, 12, 25), is_not_wild=True)
    add(ctx, "Motacilla alba yarrellii", date(2024, 12, 25))  # counts as its species
    add(ctx, "Motacilla alba", date(2025, 12, 25))
    add(ctx, "Larus", date(2025, 12, 25))  # genus only
    add(ctx, ROBIN, date(2025, 12, 25))
    add(ctx, ROBIN, date(2023, 12, 25), identification=Identification.POSSIBLE)
    for probable in (False, True):
        ctx.settings.update(count_probable_ids=probable)
        days = ctx.calendar.days(SightingFilter(), date(2023, 1, 1), date(2025, 12, 31))
        card = {d.summary.day: d.summary for d in ctx.calendar.on_this_day(TODAY).days}
        assert set(card) == set(days) and len(card) == 3
        for day, summary in card.items():
            assert summary.lifers == days[day].lifers, day
            assert set(summary.names) == set(days[day].names)
        assert card[date(2025, 12, 25)].lifers == (2 if probable else 1)
        assert card[date(2024, 12, 25)].lifers == 1
