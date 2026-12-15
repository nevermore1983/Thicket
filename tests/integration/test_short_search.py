"""The short search, one or two letters (docs/34-faster-short-search-plan.md, step 2): it
looks first at your species and the region's most recorded, then at the names the word
index finds, and must give exactly the list that checking every name gives."""

import itertools
import random
import sqlite3
import string
import unicodedata

import pytest

from helpers import MINI_CATALOGUE, TODAY
from wildlife.data.repositories import taxa as taxa_repo
from wildlife.domain.models import SightingDraft

SHORT = list(string.ascii_lowercase) + [
    "".join(p) for p in itertools.product(string.ascii_lowercase, repeat=2)
]
OTHERS = ["Ro", "RO", "rO", "é", "É", "Mé", "Ō", "ō", "Ōk", "Ö", "öl", "1", "7a"]
PUNCTUATION = ["o'", "'", "-", "_", "%", "a_", "a%", "d-", "("]
_LINEAGE = ["Animalia", "Chordata", "Aves", "Passeriformes", "Testidae"]


def invented_species(seed: int, count: int, priority) -> list[dict]:
    """`count` species with invented names (words of random letters, some joined by
    hyphens, some with accents or "'s"), other names and synonyms, and `priority(rnd)`."""
    rnd = random.Random(seed)

    def word() -> str:
        rest = rnd.choices("aeiou" * 3 + string.ascii_lowercase, k=rnd.randint(2, 6))
        return rnd.choice(string.ascii_lowercase) + "".join(rest)

    def common() -> str:
        words = [word().capitalize() for _ in range(rnd.randint(1, 3))]
        name = rnd.choice([" ", " ", " ", "-"]).join(words)
        if rnd.random() < 0.08:
            name = rnd.choice("ÉÖŌéöō") + name[1:]
        if rnd.random() < 0.05:
            name = f"{word().capitalize()}'s {name}"
        if rnd.random() < 0.03:
            name = f"{rnd.randint(1, 9)}-spot {name}"
        return name

    records = []
    for i in range(count):
        record = {
            "k": f"T{seed}-{i}",
            "p": "K1",
            "r": "species",
            "s": f"{word().capitalize()} {word()}",
            "l": _LINEAGE,
            "pr": priority(rnd),
        }
        if rnd.random() < 0.85:
            record["c"] = common()
        if rnd.random() < 0.3:
            record["en"] = [common() for _ in range(rnd.randint(1, 2))]
        if rnd.random() < 0.2:
            record["sy"] = [f"{word().capitalize()} {word()}"]
        records.append(record)
    return records


def uk_priority(rnd: random.Random) -> int:
    """0 to 10, as in the UK list: many species share each."""
    return rnd.choice([0, 0, 0, 1, 2, 3, 3, 5, 7, 9, 10])


def pack_priority(rnd: random.Random) -> int:
    """Records, as in a region's pack: mostly few, some very many."""
    return int(rnd.paretovariate(1.1) * 10) if rnd.random() < 0.7 else 0


@pytest.fixture
def library(ctx):
    """The test list plus 1,500 invented species; a pack of 800 for France, 300 of them
    in the UK list too; species of your own; sightings, some of them in the recycle bin;
    some species hidden."""
    uk = invented_species(1, 1500, uk_priority)
    with ctx.db.transaction() as conn:
        taxa_repo.install_catalogue(conn, MINI_CATALOGUE + uk)
    shared = [
        dict(r, k=f"gbif:{i}", pr=pack_priority(random.Random(i))) for i, r in enumerate(uk[:300])
    ]
    ctx.catalogue.install_pack(
        shared + invented_species(2, 500, pack_priority), "fr", "France", "1"
    )
    for scientific, common in [
        ("Anser testus", "Ross's Goose"),
        ("Otus testus", "Petit-duc scops"),
    ]:
        ctx.catalogue.add_species(scientific, common)
    with ctx.db.transaction() as conn:
        ids = [
            r[0] for r in conn.execute("SELECT id FROM taxon WHERE rank = 'species' ORDER BY id")
        ]
        conn.execute(  # hidden: never suggested
            f"UPDATE taxon SET is_hidden = 1 WHERE id IN ({','.join(map(str, ids[5::50]))})"
        )
    rnd = random.Random(3)
    saved = {  # your species: common and rare, in both regions or one
        taxon_id: [
            ctx.sightings.save(SightingDraft(taxon_id, TODAY)).sighting.id
            for _ in range(rnd.randint(1, 3))
        ]
        for taxon_id in rnd.sample(ids, 40)
    }
    # In the recycle bin: all of a species' sightings (no longer yours), or some of them
    ctx.sightings.delete([i for sightings in list(saved.values())[:8] for i in sightings[:-1]])
    ctx.sightings.delete([i for sightings in list(saved.values())[8:12] for i in sightings])
    return ctx


def every_name(conn, text: str, limit: int) -> list[tuple]:
    """The short search as it was: every name checked."""
    params = {"q": text, "limit": limit, "anywhere": False}
    rows = taxa_repo.ranked(conn, "taxon_name n", taxa_repo.WORD_START, params)
    return [(r["id"], r["uses"], r["matched"]) for r in rows]


def found(conn, text: str, limit: int) -> list[tuple]:
    return [(m.taxon.id, m.uses, m.matched_name) for m in taxa_repo.search(conn, text, limit)]


@pytest.mark.parametrize("region", ["uk", "fr"])
def test_it_gives_the_list_that_checking_every_name_gives(library, region, monkeypatch):
    """For every search from "a" to "zz" and more, with the region's top 3, 40 or 1,000
    species looked at first, and lists of 1 to 20. The test list's priorities are 0-10,
    with many species sharing each; the pack's are records."""
    library.catalogue.set_region(region)
    sources = []
    real = taxa_repo.ranked

    def ranked(conn, source, where, params):
        sources.append(source)
        return real(conn, source, where, params)

    monkeypatch.setattr(taxa_repo, "ranked", ranked)
    with library.db.connection() as conn:
        for limit in (1, 6, 8, 20):
            for text in SHORT + OTHERS + PUNCTUATION:
                expected = every_name(conn, text, limit)
                for top in (3, 40, 1000):
                    monkeypatch.setattr(taxa_repo, "TOP_SPECIES", top)
                    assert found(conn, text, limit) == expected, (text, limit, top)
    # Both ways were taken, often: the top species alone, and then the word index
    first = sources.count(taxa_repo.TOP_SOURCE)
    assert first > 1000 and 1000 < sources.count(taxa_repo.WORDS_SOURCE) < first


def test_it_finds_names_with_letters_that_were_not_letters_in_unicode_6_1(ctx):
    """SQLite's word index judges letters by Unicode 6.1, where a New Tai Lue vowel sign
    wasn't one yet: it splits words there, so it can't find a word that starts with one.
    A search with one is checked against every name, as before."""
    sign = "\u19b1"  # New Tai Lue vowel sign aa: a letter since Unicode 8.0
    ctx.catalogue.add_species("Novagenus testus", f"{sign}\u1980 Warbler")
    with ctx.db.connection() as conn:
        assert [m.matched_name for m in taxa_repo.search(conn, sign, 8)] == [
            f"{sign}\u1980 Warbler"
        ]


def test_the_word_index_keeps_every_letter_the_search_trusts_it_with_inside_words():
    """The word index is used only for letters and digits Unicode 3.2 knew (taxa.search).
    Each of them must be part of a word to SQLite, or the index couldn't find words that
    start with it: checked for every one, so a newer SQLite can't change it unnoticed."""
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE VIRTUAL TABLE w USING fts5 (name, tokenize = 'unicode61 remove_diacritics 0')"
    )
    letters = [
        cp
        for cp in range(0x110000)
        if unicodedata.ucd_3_2_0.category(chr(cp))[0] in "LN" and not 0xD800 <= cp <= 0xDFFF
    ]
    conn.executemany(
        "INSERT INTO w (rowid, name) VALUES (?, ?)", ((cp, f"q{chr(cp)}q") for cp in letters)
    )
    # A name that splits into the word "q" twice: SQLite split it at the letter
    assert len(letters) > 40_000
    assert [hex(r[0]) for r in conn.execute("SELECT rowid FROM w WHERE w MATCH 'q'")] == []
    conn.close()


def test_of_equally_good_names_it_shows_the_species_own(ctx):
    """ "ow" matches all three of this species' names equally well (a word in its main
    names, the start of another): its common name is shown, every time."""
    ctx.catalogue.add_species("Testus owlus", "Barn Owl")
    with ctx.db.transaction() as conn:
        taxon_id = conn.execute(
            "SELECT id FROM taxon WHERE scientific_name = 'Testus owlus'"
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO taxon_name (taxon_id, name, kind) VALUES (?, 'Owl of the Barn', 'common')",
            (taxon_id,),
        )
    with ctx.db.connection() as conn:
        assert {
            m.matched_name for m in taxa_repo.search(conn, "ow", 8) if m.taxon.id == taxon_id
        } == {"Barn Owl"}
        assert "Testus owlus" in {m.matched_name for m in taxa_repo.search(conn, "te", 8)}
