"""Updating a species pack takes away only the names it has replaced (docs/35-tidy-up-plan.md,
section 1). Before 1.16.1, an update took away every name of a species it left out: the
species stayed in the list, with any sightings of it, but typing its name found nothing.

The packs here are invented (helpers.US_PACK, helpers.FRANCE_PACK, and changed copies)."""

import copy

from helpers import FRANCE_PACK, MINI_CATALOGUE, US_PACK, taxon_id
from wildlife.data.repositories import taxa as taxa_repo

CARDINAL = "Cardinalis cardinalis"
REDSTART = "Phoenicurus ochruros"


def install(ctx, region, records, version="2026-12"):
    names = {"us-ca": "California", "fr": "France", "be": "Belgium"}
    ctx.catalogue.install_pack(copy.deepcopy(records), region, names[region], version)


def without(records, scientific_name):
    return [r for r in records if r["s"] != scientific_name]


def changed(records, scientific_name, **fields):
    """The records, with one species' fields changed (a field set to None is left out)."""
    out = copy.deepcopy(records)
    for rec in out:
        if rec["s"] == scientific_name:
            rec.update(fields)
            for field in [f for f, value in fields.items() if value is None]:
                del rec[field]
    return out


def found(ctx, text) -> set[str]:
    """The species a search finds, by scientific name."""
    return {m.taxon.scientific_name for m in ctx.catalogue.search(text, 20)}


def names_of(ctx, scientific_name) -> dict[str, tuple[str, str | None]]:
    """A species' searchable names: {name: (kind, the list it belongs to)}."""
    with ctx.db.connection() as conn:
        rows = conn.execute(
            "SELECT name, kind, pack FROM taxon_name WHERE taxon_id = ?",
            (taxon_id(ctx, scientific_name),),
        )
        return {name: (kind, pack) for name, kind, pack in rows}


def in_step(ctx) -> None:
    """Raises unless both search indexes hold exactly the names (as in test_word_index)."""
    with ctx.db.connection() as conn:
        for index in ("taxon_name_fts", "taxon_name_words"):
            conn.execute(f"INSERT INTO {index} ({index}, rank) VALUES ('integrity-check', 1)")


def test_a_species_an_update_leaves_out_can_still_be_found(ctx):
    install(ctx, "us-ca", US_PACK, "2026-11")
    install(ctx, "us-ca", without(US_PACK, CARDINAL))
    for text in ("Northern Cardinal", "Redbird", CARDINAL, "Cardinalis", "car"):
        assert CARDINAL in found(ctx, text), text
    assert names_of(ctx, CARDINAL) == {
        CARDINAL: ("scientific", "us-ca"),
        "Northern Cardinal": ("common", "us-ca"),
        "Redbird": ("common", "us-ca"),
    }
    in_step(ctx)


def test_it_keeps_its_name_in_the_regions_language(ctx):
    install(ctx, "fr", FRANCE_PACK, "2026-11")
    ctx.catalogue.set_region("fr")
    ctx.catalogue.set_names_language("fr")
    assert ctx.catalogue.get(taxon_id(ctx, REDSTART)).display_name == "Rougequeue noir"
    install(ctx, "fr", without(FRANCE_PACK, REDSTART))
    assert ctx.catalogue.get(taxon_id(ctx, REDSTART)).display_name == "Rougequeue noir"
    assert REDSTART in found(ctx, "Rougequeue noir")


def test_a_name_another_region_shows_stays_and_becomes_that_regions(ctx):
    """France and Belgium both have Black Redstart, but only France's pack, added first,
    keeps its names. When France's update renames it, Belgium still shows the old names,
    so they stay, as Belgium's. They go when Belgium's own update renames it too."""
    install(ctx, "fr", FRANCE_PACK, "2026-11")
    install(ctx, "be", [r for r in FRANCE_PACK if r["s"] == REDSTART], "2026-11")
    assert names_of(ctx, REDSTART)["Black Redstart"] == ("common", "fr")
    renamed = {
        "c": "Eastern Black Redstart",
        "ln": ["Rougequeue de l'Est"],
        "lp": {"fr": "Rougequeue de l'Est"},
    }
    install(ctx, "fr", changed(FRANCE_PACK, REDSTART, **renamed))
    names = names_of(ctx, REDSTART)
    assert names["Black Redstart"] == ("common", "be")
    assert names["Rougequeue noir"] == ("common", "be")
    assert names["Eastern Black Redstart"] == ("common", "fr")
    assert REDSTART in found(ctx, "Rougequeue noir")

    install(ctx, "be", changed([r for r in FRANCE_PACK if r["s"] == REDSTART], REDSTART, **renamed))
    names = names_of(ctx, REDSTART)
    assert "Black Redstart" not in names and "Rougequeue noir" not in names
    assert not found(ctx, "Rougequeue noir")
    in_step(ctx)


def test_a_name_no_region_shows_is_taken_away(ctx):
    """As before 1.16.1: an update's names replace the pack's old ones for the species it
    still has. A name that hasn't changed is left as it is."""
    install(ctx, "us-ca", US_PACK, "2026-11")
    with ctx.db.connection() as conn:
        before = dict(conn.execute("SELECT name, id FROM taxon_name WHERE pack = 'us-ca'"))
    install(ctx, "us-ca", changed(US_PACK, CARDINAL, en=None, sy=["Redbird"]))
    with ctx.db.connection() as conn:
        after = dict(conn.execute("SELECT name, id FROM taxon_name WHERE pack = 'us-ca'"))
    assert after["Northern Cardinal"] == before["Northern Cardinal"]  # the same row
    assert names_of(ctx, CARDINAL)["Redbird"] == ("synonym", "us-ca")  # filed differently

    install(ctx, "us-ca", changed(US_PACK, CARDINAL, en=None, c="Northern cardinal"))
    assert names_of(ctx, CARDINAL) == {
        CARDINAL: ("scientific", "us-ca"),
        "Northern cardinal": ("common", "us-ca"),  # spelt differently
    }
    assert CARDINAL not in found(ctx, "Redbird")
    in_step(ctx)


def test_the_species_scientific_name_always_stays(ctx):
    """Even when it's this pack's name, and the pack now gives the species another one."""
    install(ctx, "us-ca", US_PACK, "2026-11")
    with ctx.db.transaction() as conn:  # California's, say, rather than the UK list's
        conn.execute("UPDATE taxon_name SET pack = 'us-ca' WHERE name = 'Vulpes vulpes'")
    install(ctx, "us-ca", changed(US_PACK, "Vulpes vulpes", s="Vulpes fulva"))
    assert names_of(ctx, "Vulpes vulpes")["Vulpes vulpes"] == ("scientific", "us-ca")
    assert "Vulpes vulpes" in found(ctx, "Vulpes vulpes")
    assert "Vulpes vulpes" in found(ctx, "Vulpes fulva")


def test_the_uk_list_follows_the_same_rules(ctx):
    with ctx.db.transaction() as conn:
        taxa_repo.install_catalogue(conn, without(MINI_CATALOGUE, "Alcedo atthis"), version="v2")
    assert "Alcedo atthis" in found(ctx, "Kingfisher")
    assert "Alcedo atthis" in found(ctx, "Alcedo")
    in_step(ctx)


def _lose_names(ctx, scientific_name, local_too=True) -> None:
    """What an update before 1.16.1 did to a species it left out."""
    with ctx.db.transaction() as conn:
        tid = taxon_id(ctx, scientific_name)
        conn.execute("DELETE FROM taxon_name WHERE taxon_id = ?", (tid,))
        if local_too:
            conn.execute("DELETE FROM taxon_local WHERE taxon_id = ?", (tid,))


def test_names_taken_before_1_16_1_are_given_back_once(ctx):
    install(ctx, "us-ca", US_PACK, "2026-11")
    install(ctx, "fr", FRANCE_PACK, "2026-11")
    _lose_names(ctx, CARDINAL)
    _lose_names(ctx, REDSTART, local_too=False)  # say France still names it
    assert not found(ctx, "Northern Cardinal") and not found(ctx, "Rougequeue noir")

    assert ctx.catalogue.give_back_names_once() == 2
    assert names_of(ctx, CARDINAL) == {
        CARDINAL: ("scientific", "us-ca"),
        "Northern Cardinal": ("common", "us-ca"),
    }
    assert names_of(ctx, REDSTART) == {
        REDSTART: ("scientific", "fr"),
        "Black Redstart": ("common", "fr"),
        "Rougequeue noir": ("common", "fr"),
    }
    assert REDSTART in found(ctx, "Rougequeue noir")
    in_step(ctx)

    _lose_names(ctx, CARDINAL)
    assert ctx.catalogue.give_back_names_once() == 0  # only once...
    with ctx.db.transaction() as conn:  # ...unless a backup from before 1.16.1 is restored
        conn.execute("DELETE FROM app_meta WHERE key = 'names_given_back'")
    assert ctx.catalogue.give_back_names_once() == 1
    assert CARDINAL in found(ctx, "Northern Cardinal")


def test_a_list_with_every_name_has_nothing_to_give_back(ctx):
    install(ctx, "us-ca", US_PACK)
    install(ctx, "fr", FRANCE_PACK)
    with ctx.db.connection() as conn:
        names = conn.execute("SELECT count(*) FROM taxon_name").fetchone()[0]
    assert ctx.catalogue.give_back_names_once() == 0
    with ctx.db.connection() as conn:
        assert conn.execute("SELECT count(*) FROM taxon_name").fetchone()[0] == names
