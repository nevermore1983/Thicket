"""The rules of the To look for list (domain/look_for.py; docs/38), with made-up species."""

from datetime import date

from wildlife.domain.look_for import Candidate, Recorded, look_for, most_recorded
from wildlife.services.stats import uk_records

MAY = date(2026, 5, 3)


def species(n, name, records, group="bird", latin=None, english=None):
    return Candidate(n, name, english or name, latin or f"Aus species{n}", 1, group, records)


def yours(n, name, last=MAY, group="bird", latin=None, english=None, **doubts):
    return Recorded(n, name, english or name, latin or f"Aus species{n}", group, last, **doubts)


def test_a_list_has_100_species_at_most():
    many = [species(n, f"Bird {n}", 1000 - n) for n in range(130)]
    chosen = most_recorded(many)
    assert [s.taxon_id for s in chosen] == list(range(100))


def test_rarely_recorded_species_are_left_out():
    """At least 0.5% of the group's most recorded: each group has its own."""
    chosen = most_recorded(
        [
            species(1, "Common", 10_000),
            species(2, "Just enough", 50),
            species(3, "Too few", 49),
            species(4, "A mammal", 20, "mammal"),
        ]
    )
    assert [s.name for s in chosen] == ["Common", "Just enough", "A mammal"]


def test_people_and_farm_animals_and_pets_are_left_out():
    chosen = most_recorded(
        [
            species(1, "Human", 10_000, "mammal", "Homo sapiens"),
            species(2, "Fox", 40, "mammal"),  # judged against the other wild mammals
            species(3, "Domestic Cat", 30, "mammal", "Felis catus"),
        ]
    )
    assert [s.name for s in chosen] == ["Fox"]


def test_a_name_several_species_share_has_one_line():
    found = look_for(
        [
            species(1, "Garden Spider", 90, "invertebrate"),
            species(2, "Orb Weavers", 80, "invertebrate"),
            species(3, "orb weavers", 70, "invertebrate"),
            species(4, "Crab Spider", 60, "invertebrate"),
            species(5, "Orb Weavers", 50, "plant"),  # another group: its own line
        ],
        [],
    )
    assert [(s.name, s.place) for s in found if s.group == "invertebrate"] == [
        ("Garden Spider", 1),
        ("Orb Weavers", 2),
        ("Crab Spider", 3),
    ]
    assert [s.taxon_id for s in found if s.group == "plant"] == [5]


def test_seeing_any_species_with_the_shared_name_counts():
    shared = [
        species(2, "Orb Weavers", 80, latin="Aus two"),
        species(3, "Orb Weavers", 70, latin="Bus three"),
    ]
    [line] = look_for(shared, [yours(3, "Orb Weavers", latin="Bus three")])
    assert line.taxon_id == 2 and line.last_seen == MAY
    # ...but not one of another group, or one that isn't recorded in this region
    for group in ("plant", None):
        other = yours(4, "Orb Weavers", group=group, latin="Cus elsewhere")
        assert not look_for(shared, [other])[0].seen()


def test_one_species_with_two_scientific_names_counts_as_seen():
    """France's Large Skipper and the UK's: the same English name, in the same genus."""
    france = [species(1, "Sylvaine", 80, latin="Ochlodes venata", english="Large Skipper")]
    uk = yours(2, "Large Skipper", latin="Ochlodes sylvanus", group=None)
    assert look_for(france, [uk])[0].seen()
    # Brazil's Common Blue is another butterfly
    brazil = [species(1, "Common Blue", 80, latin="Hemiargus hanno")]
    uk = yours(2, "Common Blue", latin="Polyommatus icarus", group=None)
    assert not look_for(brazil, [uk])[0].seen()


def test_seen_ever_and_seen_this_year():
    found = look_for(
        [species(1, "Robin", 90), species(2, "Wren", 80), species(3, "Crane", 70)],
        [yours(1, "Robin"), yours(2, "Wren", date(2025, 12, 31))],
    )
    assert [s.name for s in found if not s.seen()] == ["Crane"]
    assert [s.name for s in found if not s.seen(2026)] == ["Wren", "Crane"]
    assert [s.name for s in found if not s.seen(2027)] == ["Robin", "Wren", "Crane"]


def test_a_sighting_that_does_not_count_is_mentioned():
    def robin(*recorded):
        return look_for([species(1, "Robin", 90)], recorded)[0]

    assert robin().doubt() == ""
    assert robin(yours(1, "Robin", None, unsure=MAY)).doubt() == "not certain"
    assert robin(yours(1, "Robin", None, captive=MAY)).doubt() == "not wild"
    assert robin(yours(1, "Robin", None, unsure=MAY, captive=MAY)).doubt() == "not certain"
    # One that counts settles it, whichever species with the name it was
    assert robin(yours(1, "Robin", None, unsure=MAY), yours(9, "Robin")).doubt() == ""
    # Seen for certain last year; not certain this year
    both = robin(yours(1, "Robin", date(2025, 7, 5), unsure=MAY))
    assert (both.doubt(), both.doubt(2026), both.doubt(2025)) == ("", "not certain", "")
    assert robin(yours(1, "Robin", None, unsure=MAY)).doubt(2027) == ""


def test_the_uk_numbers_are_there_and_in_order():
    records = uk_records()
    assert 1000 < len(records) < 1400
    assert all(isinstance(n, int) and n > 0 for n in records.values())
    assert "NHMSYS0021933614" in records  # the Redpoll, which UKSI calls a subspecies
