"""SQL for species (taxa), their names and categories."""

from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Iterable

from wildlife.data.repositories import exchange
from wildlife.domain.models import Category, Taxon, TaxonMatch
from wildlife.domain.names import name_languages

# "Deraeocoris (Deraeocoris) flavilinea": the subgenus in brackets, which most people leave out
SUBGENUS = re.compile(r" \([A-Z][a-z]+\)")
_TAXON_COLS = "t.id, t.scientific_name, t.common_name, t.rank, t.category_id, t.species_id, t.is_custom, t.catalogue_key"


def _taxon(row: sqlite3.Row) -> Taxon:
    return Taxon(
        id=row["id"],
        scientific_name=row["scientific_name"],
        common_name=row["common_name"],
        rank=row["rank"],
        category_id=row["category_id"],
        species_id=row["species_id"],
        is_custom=bool(row["is_custom"]),
        catalogue_key=row["catalogue_key"],
    )


def get(conn: sqlite3.Connection, taxon_id: int) -> Taxon | None:
    row = conn.execute(f"SELECT {_TAXON_COLS} FROM taxon t WHERE t.id = ?", (taxon_id,)).fetchone()
    return _taxon(row) if row else None


def categories(conn: sqlite3.Connection) -> list[Category]:
    rows = conn.execute("SELECT * FROM category ORDER BY sort_order, name").fetchall()
    return [
        Category(
            r["id"], r["name"], r["colour"], r["icon"], r["sort_order"], bool(r["is_fallback"])
        )
        for r in rows
    ]


def count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM taxon").fetchone()[0]


# --- species picker ----------------------------------------------------------
# Scripts written without spaces between words: Chinese, Japanese (kana too), Korean,
# Thai, Lao, Khmer and Burmese. A short search in them matches anywhere in a name, as 3+
# letters already do through the trigram index: 乌鸦 (crow) finds 大嘴乌鸦 (docs/28 step 3).
_SPACELESS = re.compile(
    "[\u0e00-\u0eff\u1000-\u109f\u1100-\u11ff\u1780-\u17ff\u3040-\u30ff"
    "\u3130-\u318f\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af"
    "\uf900-\ufaff\uff66-\uff9f]"
)


# A short search matches a name, or a word in it, that starts with the text: "ro" finds
# Robin and Red Robin
WORD_START = (
    "(n.name LIKE :q || '%' OR n.name LIKE '% ' || :q || '%' OR n.name LIKE '%-' || :q || '%')"
)
# How many of your region's most recorded species a short search looks at first (docs/34)
TOP_SPECIES = 1000
# Those species and yours. Listed as they come (UNION ALL: a species in both is just
# looked at twice), so SQLite takes them straight from the index on priority.
TOP_SOURCE = """(SELECT id AS tid FROM taxon WHERE priority >= :top
                 UNION ALL SELECT DISTINCT taxon_id FROM sighting WHERE deleted_at IS NULL) c
                CROSS JOIN taxon_name n ON n.taxon_id = c.tid"""
# The names with a word starting with the text, from the word index (migration 0011).
# CROSS JOIN: from the index to the names, never every name to the index.
WORDS_SOURCE = "taxon_name_words w CROSS JOIN taxon_name n ON n.id = w.rowid"


def search(conn: sqlite3.Connection, text: str, limit: int = 20) -> list[TaxonMatch]:
    """Ranked suggestions: species you've recorded first, then best name match,
    then commonly recorded groups, then shorter names. Each with its other name
    (other_names)."""
    text = " ".join(text.split())
    if not text:
        return []
    anywhere = len(text) < 3 and bool(_SPACELESS.search(text))
    params = {
        "q": text,
        "fts": '"' + text.replace('"', '""') + '"',
        "words": f'"{text}"*',
        "limit": limit,
        "anywhere": anywhere,
    }
    if len(text) >= 3:
        rows = ranked(
            conn,
            "taxon_name_fts f JOIN taxon_name n ON n.id = f.rowid",
            "taxon_name_fts MATCH :fts",
            params,
        )
    elif anywhere:  # no spaces to find a word's start by: anywhere in the name
        rows = ranked(conn, "taxon_name n", "instr(n.name, :q) > 0", params)
    elif all(unicodedata.ucd_3_2_0.category(c)[0] in "LN" for c in text):
        # Only letters and digits: the word index splits names into words at anything
        # else. It judges by Unicode 6.1, where 21 of today's letters (New Tai Lue vowel
        # signs) weren't letters yet, so the test is Python's copy of Unicode 3.2, which
        # has none of them (tests/integration/test_short_search.py checks every letter).
        rows = _short(conn, params)
    else:  # with punctuation ("o'"; in LIKE "_" is any letter): every name, as before
        rows = ranked(conn, "taxon_name n", WORD_START, params)
    others = other_names(conn, (r["id"] for r in rows))
    return [TaxonMatch(_taxon(r), r["uses"], r["matched"], others.get(r["id"])) for r in rows]


def _short(conn: sqlite3.Connection, params: dict) -> list[sqlite3.Row]:
    """A search of one or two letters, without checking every name (docs/34). First your
    species and the region's most recorded: if they give a full list of good matches,
    every other species would rank below all of them, so the list is the same as if every
    name had been checked. Else the names the word index finds, checked as before."""
    row = conn.execute(
        "SELECT priority FROM taxon ORDER BY priority DESC LIMIT 1 OFFSET ?", (TOP_SPECIES - 1,)
    ).fetchone()
    top = max(row[0] if row else 1, 1)  # never everything: 0 is "not recorded in your region"
    rows = ranked(conn, TOP_SOURCE, WORD_START, params | {"top": top})
    if len(rows) == params["limit"] and all(r["uses"] or r["match_rank"] <= 2 for r in rows):
        return rows
    return ranked(conn, WORDS_SOURCE, f"taxon_name_words MATCH :words AND {WORD_START}", params)


def ranked_sql(source: str, where: str) -> str:
    """The query for the best :limit species among the names `source` gives that match
    `where`, as search() ranks them."""
    return f"""
        WITH hits AS (
            -- match quality: 0 main name starts with it, 1 a word of the main name or another
            -- name starts with it, 2 the main name contains it, 3 anything else (synonyms...)
            SELECT n.taxon_id, n.name, n.id AS name_id,
                   CASE WHEN n.name LIKE :q || '%' AND n.name IN (t.common_name, t.scientific_name) THEN 0
                        WHEN n.name LIKE :q || '%' AND n.kind = 'common' THEN 1
                        WHEN (n.name LIKE '% ' || :q || '%' OR n.name LIKE '%-' || :q || '%')
                             AND n.name IN (t.common_name, t.scientific_name) THEN 1
                        WHEN n.name IN (t.common_name, t.scientific_name) THEN 2
                        -- inside a local name written without spaces: as good as a word
                        WHEN :anywhere AND n.kind = 'common' THEN 2
                        ELSE 3 END AS match_rank,
                   CASE WHEN n.name = t.common_name THEN 0
                        WHEN n.name = t.scientific_name THEN 1 ELSE 2 END AS own
            FROM {source}
            JOIN taxon t ON t.id = n.taxon_id
            WHERE {where}
        ),
        best AS (
            -- Each species' best match. Of equally good ones: its common name, then its
            -- scientific name, then the name added first. (MIN picks the row, so `name` is
            -- the one it picked.)
            SELECT taxon_id, MIN((match_rank << 42) | (own << 40) | name_id) >> 42 AS match_rank, name
            FROM hits GROUP BY taxon_id
        ),
        usage AS (
            SELECT taxon_id, COUNT(*) AS n FROM sighting
            WHERE deleted_at IS NULL GROUP BY taxon_id
        )
        SELECT {_TAXON_COLS}, COALESCE(u.n, 0) AS uses, b.name AS matched, b.match_rank, t.priority
        FROM best b
        JOIN taxon t ON t.id = b.taxon_id
        LEFT JOIN usage u ON u.taxon_id = t.id
        WHERE t.is_hidden = 0
        -- Your species first; then good matches (0-2) by how commonly recorded they are,
        -- then weaker matches; ties go to the closer match, the shorter name and then the
        -- species added first, so the same search always gives the same list.
        ORDER BY (u.n IS NULL), u.n DESC, (b.match_rank > 2), t.priority DESC, b.match_rank,
                 (t.common_name IS NULL), length(COALESCE(t.common_name, t.scientific_name)), t.id
        LIMIT :limit
    """


def ranked(conn: sqlite3.Connection, source: str, where: str, params: dict) -> list[sqlite3.Row]:
    return conn.execute(ranked_sql(source, where), params).fetchall()


# --- catalogue install / update ----------------------------------------------
_RESOLVE_CATEGORIES = """
    UPDATE taxon SET category_id = COALESCE(
        (SELECT category_id FROM category_rule WHERE taxon_name = taxon.tax_family),
        (SELECT category_id FROM category_rule WHERE taxon_name = taxon.tax_order),
        (SELECT category_id FROM category_rule WHERE taxon_name = taxon.tax_class),
        (SELECT category_id FROM category_rule WHERE taxon_name = taxon.tax_phylum),
        (SELECT category_id FROM category_rule WHERE taxon_name = taxon.tax_kingdom),
        (SELECT id FROM category WHERE is_fallback = 1))
    WHERE category_is_manual = 0
"""


def resolve_categories(conn: sqlite3.Connection) -> None:
    conn.execute(_RESOLVE_CATEGORIES)


UK = "uk"


def install_catalogue(
    conn: sqlite3.Connection,
    records: Iterable[dict],
    progress: Callable[[str, float], None] = lambda step, fraction: None,
    version: str = "",
) -> int:
    """Install or update the built-in UK list (the UK Species Inventory)."""
    return install_pack(conn, records, UK, "United Kingdom", "uksi", version, progress)


def install_pack(
    conn: sqlite3.Connection,
    records: Iterable[dict],
    region: str,
    name: str,
    source: str,
    version: str,
    progress: Callable[[str, float], None] = lambda step, fraction: None,
    credits: Iterable[str] = (),
) -> int:
    """Install or update a species pack: the UK list, or a region's pack from GBIF.

    Packs only ever add. For each species in the pack:
    - its key is known: it's that species (its details are updated only if this pack
      added it in the first place);
    - else the same scientific name, rank and kingdom is already in the list (Red Fox in
      the UK list and in a US pack): the pack links to it, never makes a copy;
    - else it's new, and added.
    The pack's common names and suggestion order are kept for its region (see
    apply_region). An update takes away only the names it has replaced: a species it
    leaves out stays findable (see _take_away_old_names). Custom species and your
    choices (hidden, a category you set) are kept. `credits`: whose data it holds, as
    the pack list says (none: GBIF's, see pack_credits). Runs inside the caller's
    transaction. Returns the number of species in it."""
    fallback = conn.execute("SELECT id FROM category WHERE is_fallback = 1").fetchone()[0]
    key_to_id: dict[str, int] = dict(conn.execute("SELECT key, taxon_id FROM taxon_key"))
    added_by = dict(conn.execute("SELECT id, catalogue_key FROM taxon"))
    same_name = _name_index(conn)
    records = list(records)
    total = len(records) or 1
    owned: set[str] = set()  # keys of species this pack added (its family tree is used)
    parent_of: dict[str, str | None] = {}
    rank_of: dict[str, str] = {}
    progress("Adding species", 0.0)
    for i, rec in enumerate(records):
        key = rec["k"]
        lineage = (rec.get("l") or [None] * 5) + [None] * 5
        values = (
            rec["s"],
            rec.get("a"),
            rec.get("c"),
            rec["r"],
            *lineage[:5],
            rec.get("g"),
            int(rec.get("nn", False)),
        )
        taxon_id = key_to_id.get(key)
        if taxon_id is None:
            name_key = _name_key(rec["s"], rec["r"], lineage[0])
            # ...or one of your own whose kingdom isn't known (added with no relative)
            taxon_id = same_name.get(name_key) or same_name.get((*name_key[:2], ""))
            if taxon_id is None:
                cur = conn.execute(
                    "INSERT INTO taxon (scientific_name, authority, common_name, rank, tax_kingdom, "
                    "tax_phylum, tax_class, tax_order, tax_family, informal_group, is_non_native, "
                    "catalogue_key, category_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (*values, key, fallback),
                )
                taxon_id = cur.lastrowid
                added_by[taxon_id] = key
                same_name[_name_key(rec["s"], rec["r"], lineage[0])] = taxon_id
            conn.execute("INSERT INTO taxon_key (key, taxon_id) VALUES (?, ?)", (key, taxon_id))
            key_to_id[key] = taxon_id
        elif added_by.get(taxon_id) == key:
            conn.execute(
                "UPDATE taxon SET scientific_name=?, authority=?, common_name=?, rank=?, tax_kingdom=?, "
                "tax_phylum=?, tax_class=?, tax_order=?, tax_family=?, informal_group=?, "
                "is_non_native=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?",
                (*values, taxon_id),
            )
        if added_by.get(taxon_id) == key:
            owned.add(key)
        conn.execute(
            "INSERT INTO taxon_region (region, taxon_id, priority, common_name) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (region, taxon_id) DO UPDATE SET priority = excluded.priority, "
            "common_name = excluded.common_name",
            (region, taxon_id, rec.get("pr", 0), rec.get("c")),
        )
        parent_of[key] = rec.get("p")
        rank_of[key] = rec["r"]
        if i % 5000 == 0:
            progress("Adding species", 0.5 * i / total)

    progress("Linking the family tree", 0.5)
    # Only for species this pack added: a linked species keeps the tree it came with
    conn.executemany(
        "UPDATE taxon SET parent_id = ? WHERE id = ?",
        [
            (key_to_id.get(p) if p else None, key_to_id[k])
            for k, p in parent_of.items()
            if k in owned
        ],
    )

    def species_key(key: str) -> str | None:
        """The species a taxon counts as: itself, or the species above a subspecies."""
        rank = rank_of.get(key)
        if rank == "species":
            return key
        if rank == "subspecies":
            parent, steps = parent_of.get(key), 0
            while parent and steps < 5:
                if rank_of.get(parent) == "species":
                    return parent
                parent, steps = parent_of.get(parent), steps + 1
        return None

    conn.executemany(
        "UPDATE taxon SET species_id = ? WHERE id = ?",
        [
            (key_to_id.get(species_key(k)) if species_key(k) else None, key_to_id[k])
            for k in parent_of
            if k in owned
        ],
    )
    progress("Sorting into categories", 0.6)
    resolve_categories(conn)

    progress("Indexing names for search", 0.65)
    in_pack = {key_to_id[rec["k"]] for rec in records}
    names: list[tuple[int, str, str, str]] = []
    local: list[tuple[str, str, int, str]] = []
    for rec in records:
        tid = key_to_id[rec["k"]]
        names.append((tid, rec["s"], "scientific", region))
        if rec.get("c"):
            names.append((tid, rec["c"], "common", region))
        names.extend((tid, n, "common", region) for n in rec.get("en", ()))
        # Other local-language names: searchable, never shown
        names.extend((tid, n, "common", region) for n in rec.get("ln", ()))
        # The one name in each of the region's languages: shown if you choose it
        for language, local_name in (rec.get("lp") or {}).items():
            local.append((region, language, tid, local_name))
            names.append((tid, local_name, "common", region))
        names.extend((tid, n, "synonym", region) for n in rec.get("sy", ()))
        if (bare := SUBGENUS.sub("", rec["s"])) != rec["s"]:
            names.append((tid, bare, "synonym", region))
    _take_away_old_names(conn, region, in_pack, names)
    # A species the pack now leaves out keeps its name in the region's languages too
    conn.executemany(
        "DELETE FROM taxon_local WHERE region = ? AND taxon_id = ?",
        [(region, taxon_id) for taxon_id in in_pack],
    )
    # If two of the pack's species are linked to one species in your list, the first
    # one's name is kept: records come most recorded first
    conn.executemany(
        "INSERT OR IGNORE INTO taxon_local (region, language, taxon_id, name) VALUES (?, ?, ?, ?)",
        local,
    )
    batch = 20_000
    for start in range(0, len(names), batch):
        conn.executemany(
            "INSERT OR IGNORE INTO taxon_name (taxon_id, name, kind, pack) VALUES (?, ?, ?, ?)",
            names[start : start + batch],
        )
        progress("Indexing names for search", 0.65 + 0.3 * min(1.0, (start + batch) / len(names)))
    conn.execute(  # the region's Names choice stays as it was
        "INSERT INTO species_pack (region, name, source, version, taxa, local_names) "
        "VALUES (?, ?, ?, ?, ?, 1) "
        "ON CONFLICT (region) DO UPDATE SET name = excluded.name, source = excluded.source, "
        "version = excluded.version, taxa = excluded.taxa, local_names = 1, "
        "installed_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')",
        (region, name, source, version, len(records)),
    )
    if source == "gbif":  # a region's pack: whose data it holds (the UK list's is known)
        credits = list(credits)
        conn.execute(
            "UPDATE species_pack SET credits = ? WHERE region = ?",
            (json.dumps(credits, ensure_ascii=False) if credits else None, region),
        )
    link_renamed(conn)  # the UK list's Curruca curruca is GBIF's Sylvia curruca
    progress("Showing your region's names", 0.95)
    apply_region(conn, current_region(conn))
    progress("Done", 1.0)
    return len(records)


# A name another region shows for the species: its English name there, or its name in one
# of that region's languages. The first such region, or None.
_SHOWN_ELSEWHERE = """COALESCE(
    (SELECT MIN(r.region) FROM taxon_region r
     WHERE r.taxon_id = taxon_name.taxon_id AND r.region != :region
       AND taxon_name.name = r.common_name),
    (SELECT MIN(l.region) FROM taxon_local l
     WHERE l.taxon_id = taxon_name.taxon_id AND l.region != :region
       AND taxon_name.name = l.name))"""


def _take_away_old_names(
    conn: sqlite3.Connection, region: str, in_pack: set[int], names: list[tuple[int, str, str, str]]
) -> None:
    """Before a pack's new names go in: take away the old names it has replaced, and only
    those (docs/35-tidy-up-plan.md, section 1).

    - A species the new version leaves out keeps its names. It stays in your list (packs
      only add), and you may have seen it.
    - A name the new version still has, spelt the same and of the same kind, is left as it
      is, so the search indexes needn't be redone for it.
    - A name the new version spells or files differently is taken away; it goes back in
      with the new names.
    - A name the new version dropped is taken away, unless it's the species' scientific
      name or a name another region shows for it. A name shared by two packs is kept
      once, for the pack that added it first, so another region's name can be one of
      this pack's: it stays, and belongs to that region from now on."""
    wanted: dict[tuple[int, bytes], tuple[str, str]] = {}
    for taxon_id, name, kind, _ in names:  # the first one wins, as with INSERT OR IGNORE
        wanted.setdefault((taxon_id, _nocase(name)), (name, kind))
    replaced: list[tuple[int]] = []
    dropped: list[dict] = []
    for name_id, taxon_id, name, kind in conn.execute(
        "SELECT id, taxon_id, name, kind FROM taxon_name WHERE pack = ?", (region,)
    ):
        if taxon_id not in in_pack:
            continue
        new = wanted.get((taxon_id, _nocase(name)))
        if new is None:
            dropped.append({"id": name_id, "region": region})
        elif new != (name, kind):
            replaced.append((name_id,))
    conn.executemany("DELETE FROM taxon_name WHERE id = ?", replaced)
    conn.executemany(
        f"UPDATE taxon_name SET pack = COALESCE({_SHOWN_ELSEWHERE}, pack) WHERE id = :id", dropped
    )
    conn.executemany(
        "DELETE FROM taxon_name WHERE id = :id AND pack = :region AND NOT EXISTS ("
        "SELECT 1 FROM taxon t WHERE t.id = taxon_name.taxon_id "
        "AND taxon_name.name = t.scientific_name)",
        dropped,
    )


def _nocase(name: str) -> bytes:
    """A name as SQLite's NOCASE compares it: only A-Z fold to a-z."""
    return name.encode("utf-8").lower()


def _name_key(scientific_name: str, rank: str, kingdom: str | None) -> tuple[str, str, str]:
    """What makes two packs' species the same: name (without a subgenus), rank, kingdom."""
    return (SUBGENUS.sub("", scientific_name).lower(), rank, (kingdom or "").lower())


def _name_index(conn: sqlite3.Connection) -> dict[tuple[str, str, str], int]:
    """Species already in the list, by _name_key. A catalogue species wins over one you
    added yourself, and the oldest wins over later ones."""
    index: dict[tuple[str, str, str], int] = {}
    for taxon_id, name, rank, kingdom in conn.execute(
        "SELECT id, scientific_name, rank, tax_kingdom FROM taxon ORDER BY is_custom DESC, id DESC"
    ):
        index[_name_key(name, rank, kingdom)] = taxon_id  # the last one written wins
    return index


def give_back_names(conn: sqlite3.Connection) -> int:
    """Give species that have no searchable name their names back, and return how many.

    Before 1.16.1, a pack update took away every name of a species it left out
    (docs/35-tidy-up-plan.md): the species stayed, with your sightings of it, but typing
    its name found nothing. Each gets back its scientific name and the names Thicket
    shows for it: its English name in each region, and its names in their languages."""
    nameless = conn.execute(
        "SELECT t.id, t.scientific_name, t.common_name, "
        "(SELECT r.region FROM taxon_region r WHERE r.taxon_id = t.id "
        " ORDER BY r.region != 'uk', r.region LIMIT 1) "
        "FROM taxon t WHERE NOT EXISTS (SELECT 1 FROM taxon_name n WHERE n.taxon_id = t.id)"
    ).fetchall()
    names: list[tuple[int, str, str, str | None]] = []
    for taxon_id, scientific, common, first in nameless:  # first: the region that has it
        names.append((taxon_id, scientific, "scientific", first))
        if (bare := SUBGENUS.sub("", scientific)) != scientific:
            names.append((taxon_id, bare, "synonym", first))
        names.extend(
            (taxon_id, name, "common", region)
            for region, name in conn.execute(
                "SELECT region, common_name FROM taxon_region "
                "WHERE taxon_id = ? AND common_name IS NOT NULL "
                "UNION ALL SELECT region, name FROM taxon_local WHERE taxon_id = ? ORDER BY 1",
                (taxon_id, taxon_id),
            )
        )
        if common:
            names.append((taxon_id, common, "common", first))
    conn.executemany(
        "INSERT OR IGNORE INTO taxon_name (taxon_id, name, kind, pack) VALUES (?, ?, ?, ?)", names
    )
    return len(nameless)


# --- one species under two names ----------------------------------------------------------
def binomial_of(name: str) -> str | None:
    """'Curruca curruca' as it's compared: lower case, no subgenus. The nominate
    subspecies ('Curruca curruca curruca') counts as its species; other names don't."""
    words = SUBGENUS.sub("", name).lower().split()
    if len(words) == 3 and words[1] == words[2]:
        words = words[:2]
    return " ".join(words) if len(words) == 2 else None


def same_species_word(a: str, b: str) -> bool:
    """A genus move keeps the species' own word, give or take its Latin ending
    ('Bromus erectus' -> 'Bromopsis erecta'). Synonyms that change it are too often a
    name once misapplied to a different species, so they're never trusted to merge."""
    return a.lower().split()[-1][:4] == b.lower().split()[-1][:4]


def link_renamed(conn: sqlite3.Connection) -> int:
    """Merge species a GBIF pack added that the UK list already has under another name.

    GBIF's Backbone and the UK list don't always agree on the genus: GBIF's Sylvia
    curruca is the UK list's Curruca curruca (Lesser Whitethroat). Packs link by key
    or by the same scientific name, so a pack could add a second Lesser Whitethroat.
    This finds them by synonyms (the pack's own, or the UK list's), and merges the
    pack's copy into the UK species: sightings, notes, names and region details move
    across. Cautious on purpose: a missed pair stays two species as before; a wrong
    merge would be worse. Only when exactly one UK species fits, both are species in
    the same kingdom, the species' own word matches, and no other GBIF species is
    linked to it.

    A pack's copy can also have the very same name, if the UK list only made it a
    species later: until 1.19.0, its Redpoll was a subspecies, so packs added their own
    Common Redpoll. Runs inside the caller's transaction; returns how many were merged."""
    gbif_linked = {
        tid for (tid,) in conn.execute("SELECT taxon_id FROM taxon_key WHERE key LIKE 'gbif:%'")
    }
    name_of: dict[int, str] = {}
    added: list[tuple[int, str, str]] = []  # (id, binomial, kingdom) of species a pack added
    listed: dict[tuple[str, str], list[int]] = defaultdict(list)  # the UK list's species
    for tid, name, kingdom, key in conn.execute(
        "SELECT id, scientific_name, coalesce(lower(tax_kingdom), ''), catalogue_key FROM taxon "
        "WHERE rank = 'species' AND is_custom = 0"
    ):
        if (binomial := binomial_of(name)) is None:
            continue
        name_of[tid] = name
        if key and key.startswith("gbif:"):
            added.append((tid, binomial, kingdom))
        else:
            listed[(binomial, kingdom)].append(tid)
    if not added:
        return 0
    pairs: list[tuple[int, int]] = []  # (the pack's copy, the UK species)
    for tid, binomial, kingdom in added:
        same = [t for t in listed.get((binomial, kingdom), ()) if t not in gbif_linked]
        if len(same) == 1:
            pairs.append((tid, same[0]))
            gbif_linked.add(same[0])
    kingdom_of = {tid: k for (_, k), tids in listed.items() for tid in tids}
    added_ids = {tid for tid, _, _ in added}
    synonyms: dict[int, set[str]] = defaultdict(set)  # a pack species' own synonyms
    known_as: dict[tuple[str, str], set[int]] = defaultdict(set)  # UK species by synonym
    for tid, name in conn.execute("SELECT taxon_id, name FROM taxon_name WHERE kind = 'synonym'"):
        if (binomial := binomial_of(name)) is None:
            continue
        if tid in added_ids:
            synonyms[tid].add(binomial)
        elif tid in kingdom_of:
            known_as[(binomial, kingdom_of[tid])].add(tid)

    claims: dict[int, list[int]] = defaultdict(list)
    for tid, binomial, kingdom in added:
        if (binomial, kingdom) in listed:
            continue  # the same name: linked already, or dealt with above
        fits = {t for s in synonyms[tid] for t in listed.get((s, kingdom), ())}
        fits = fits or known_as.get((binomial, kingdom), set())
        fits = {
            t for t in fits if t not in gbif_linked and same_species_word(name_of[tid], name_of[t])
        }
        if len(fits) == 1:
            claims[fits.pop()].append(tid)
    pairs += [(copies[0], uk) for uk, copies in claims.items() if len(copies) == 1]
    for copy, uk in pairs:
        _merge(conn, copy, uk)
    return len(pairs)


def _merge(conn: sqlite3.Connection, copy: int, into: int) -> None:
    """Move everything of one species onto another, then remove it."""
    # Moving a sighting isn't you editing it: keep an import's "not edited" mark
    untouched = conn.execute(
        "SELECT id FROM sighting WHERE taxon_id = ? AND source_edited = 0", (copy,)
    ).fetchall()
    conn.execute("UPDATE sighting SET taxon_id = ? WHERE taxon_id = ?", (into, copy))
    conn.executemany("UPDATE sighting SET source_edited = 0 WHERE id = ?", untouched)
    for table in ("taxon_key", "name_match"):
        conn.execute(f"UPDATE {table} SET taxon_id = ? WHERE taxon_id = ?", (into, copy))
    for table in ("taxon_region", "taxon_name", "taxon_local"):  # what it has already, it keeps
        conn.execute(f"UPDATE OR IGNORE {table} SET taxon_id = ? WHERE taxon_id = ?", (into, copy))
    conn.execute(
        "UPDATE species_note SET notes = substr(notes || char(10, 10) || "
        "(SELECT notes FROM species_note WHERE taxon_id = :copy), 1, 10000) "
        "WHERE taxon_id = :into AND EXISTS (SELECT 1 FROM species_note WHERE taxon_id = :copy)",
        {"copy": copy, "into": into},
    )
    conn.execute("UPDATE OR IGNORE species_note SET taxon_id = ? WHERE taxon_id = ?", (into, copy))
    conn.execute("UPDATE taxon SET parent_id = ? WHERE parent_id = ?", (into, copy))
    conn.execute("UPDATE taxon SET species_id = ? WHERE species_id = ?", (into, copy))
    for fid, text in conn.execute("SELECT id, filter FROM saved_filter").fetchall():
        saved = json.loads(text)
        if copy in saved.get("taxon_ids", ()):
            saved["taxon_ids"] = sorted({into if t == copy else t for t in saved["taxon_ids"]})
            conn.execute(
                "UPDATE saved_filter SET filter = ? WHERE id = ?", (json.dumps(saved), fid)
            )
    conn.execute("DELETE FROM taxon WHERE id = ?", (copy,))


# --- your own species ---------------------------------------------------------------------
def same_name(conn: sqlite3.Connection, scientific_name: str) -> Taxon | None:
    """A species already in the list under this scientific name (hidden ones too), or
    under it as an older name: 'Parus caeruleus' is the Blue Tit, Cyanistes caeruleus."""
    name = " ".join(scientific_name.split())
    row = (
        conn.execute(
            f"SELECT {_TAXON_COLS} FROM taxon t WHERE t.scientific_name = ? COLLATE NOCASE "
            "ORDER BY t.is_custom LIMIT 1",
            (name,),
        ).fetchone()
        or conn.execute(
            f"SELECT {_TAXON_COLS} FROM taxon_name n JOIN taxon t ON t.id = n.taxon_id "
            "WHERE n.name = ? AND n.kind = 'synonym' ORDER BY t.is_custom, t.priority DESC LIMIT 1",
            (name,),
        ).fetchone()
    )
    return _taxon(row) if row else None


def genus_relative(conn: sqlite3.Connection, scientific_name: str) -> sqlite3.Row | None:
    """A species of the same genus, whose family tree and group a new species shares."""
    genus = scientific_name.split()[0] if scientific_name.split() else ""
    return conn.execute(
        "SELECT tax_kingdom, tax_phylum, tax_class, tax_order, tax_family, category_id "
        "FROM taxon WHERE scientific_name LIKE ? || ' %' AND is_custom = 0 "
        "ORDER BY priority DESC LIMIT 1",
        (genus,),
    ).fetchone()


def add_own_species(
    conn: sqlite3.Connection, scientific_name: str, common_name: str | None, category_id: int
) -> int:
    """A species of your own (not in any pack): searchable by both names, counted as a
    species, its family tree from a relative in the same genus if there is one."""
    relative = genus_relative(conn, scientific_name)
    tree = dict(relative) if relative else {}
    taxon_id = exchange.insert_custom_taxon(
        conn,
        {
            "scientific_name": scientific_name,
            "common_name": common_name,
            "rank": "species",
            **{
                k: tree.get(k)
                for k in ("tax_kingdom", "tax_phylum", "tax_class", "tax_order", "tax_family")
            },
        },
        category_id,
    )
    exchange.set_species_of_custom(conn, taxon_id)
    return taxon_id


def own_species(conn: sqlite3.Connection) -> list[tuple[Taxon, int]]:
    """The species you added yourself (that no pack has since taken over), with how many
    sightings use each, those in the recycle bin included."""
    rows = conn.execute(
        f"SELECT {_TAXON_COLS}, (SELECT COUNT(*) FROM sighting s WHERE s.taxon_id = t.id) "
        "AS uses FROM taxon t WHERE t.is_custom = 1 "
        "AND NOT EXISTS (SELECT 1 FROM taxon_key k WHERE k.taxon_id = t.id) "
        f"ORDER BY sort_name(COALESCE(t.common_name, t.scientific_name), {NAMES_LANGUAGE})"
    )
    return [(_taxon(r), r["uses"]) for r in rows]


def rename_own_species(
    conn: sqlite3.Connection,
    taxon_id: int,
    scientific_name: str,
    common_name: str | None,
    category_id: int,
) -> None:
    """New names (and group) for a species of your own, and its search names with them."""
    conn.execute(
        "UPDATE taxon SET scientific_name = ?, common_name = ?, category_id = ?, "
        "category_is_manual = 1, updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') "
        "WHERE id = ? AND is_custom = 1",
        (scientific_name, common_name, category_id, taxon_id),
    )
    conn.execute("DELETE FROM taxon_name WHERE taxon_id = ? AND pack IS NULL", (taxon_id,))
    names = [(scientific_name, "scientific"), (common_name, "common")]
    conn.executemany(
        "INSERT OR IGNORE INTO taxon_name (taxon_id, name, kind) VALUES (?, ?, ?)",
        [(taxon_id, name, kind) for name, kind in names if name],
    )


def remove_own_species(conn: sqlite3.Connection, taxon_id: int) -> None:
    """Remove a species of your own that no sighting uses (its names, any note about it
    and names matched to it in imports go with it: their tables cascade)."""
    conn.execute("DELETE FROM taxon WHERE id = ? AND is_custom = 1", (taxon_id,))


# --- regions --------------------------------------------------------------------------
def current_region(conn: sqlite3.Connection) -> str:
    return get_meta(conn, "region") or UK


# A species' English name in :region: the region's own, else another region's (the UK's
# first), else, for a species you added yourself, the name you gave it.
ENGLISH_NAME = """COALESCE(
    (SELECT r.common_name FROM taxon_region r
     WHERE r.region = :region AND r.taxon_id = taxon.id),
    (SELECT r.common_name FROM taxon_region r
     WHERE r.taxon_id = taxon.id AND r.common_name IS NOT NULL
     ORDER BY r.region != 'uk', r.region LIMIT 1),
    CASE WHEN taxon.is_custom THEN
        (SELECT n.name FROM taxon_name n
         WHERE n.taxon_id = taxon.id AND n.pack IS NULL AND n.kind = 'common' LIMIT 1) END)"""
# The language whose names are shown now (NULL: English), for sorting them as it does
NAMES_LANGUAGE = (
    "(SELECT p.names FROM species_pack p "
    "WHERE p.region = (SELECT m.value FROM app_meta m WHERE m.key = 'region'))"
)


def apply_region(conn: sqlite3.Connection, region: str) -> None:
    """Show a region's common names and suggestion order: copy them into `taxon`, so
    every screen (lists, exports, search ranking) uses them without changing.

    The names are in the language chosen for the region (Settings › Region › Names),
    else English (ENGLISH_NAME). Species not recorded in the region drop down the
    suggestions (order 0). Species you added yourself keep their own name, unless a
    pack has the same species (it was linked to it, and the pack's name is shown)."""
    conn.execute(
        f"""UPDATE taxon SET
               common_name = COALESCE(
                   (SELECT l.name FROM taxon_local l
                    WHERE l.region = :region AND l.language = :language
                      AND l.taxon_id = taxon.id),
                   {ENGLISH_NAME}),
               priority = COALESCE(
                   (SELECT r.priority FROM taxon_region r
                    WHERE r.region = :region AND r.taxon_id = taxon.id), 0)
           WHERE EXISTS (SELECT 1 FROM taxon_region r WHERE r.taxon_id = taxon.id)""",
        {"region": region, "language": names_language(conn, region)},
    )
    set_meta(conn, "region", region)


# ---- names in a region's own languages (docs/31-local-names-plan.md) ------------------
def names_language(conn: sqlite3.Connection, region: str) -> str | None:
    """The language whose names the region shows ('fr'), or None for English."""
    row = conn.execute("SELECT names FROM species_pack WHERE region = ?", (region,)).fetchone()
    return row[0] if row else None


def set_names_language(conn: sqlite3.Connection, region: str, language: str | None) -> None:
    """Choose the region's names (None: English). Shown once the region is applied."""
    conn.execute("UPDATE species_pack SET names = ? WHERE region = ?", (language, region))


def local_name_counts(conn: sqlite3.Connection, region: str) -> dict[str, int]:
    """How many species the region's pack names in each language: {'fr': 8170}."""
    return dict(
        conn.execute(
            "SELECT language, COUNT(*) FROM taxon_local WHERE region = ? GROUP BY language",
            (region,),
        )
    )


def has_local_names(conn: sqlite3.Connection, region: str) -> bool:
    """Whether the region's pack was installed by a Thicket that keeps local names
    (1.13.0 or later): one installed before has none until it's updated."""
    row = conn.execute(
        "SELECT local_names FROM species_pack WHERE region = ?", (region,)
    ).fetchone()
    return bool(row and row[0])


def other_names(conn: sqlite3.Connection, taxon_ids: Iterable[int]) -> dict[int, str]:
    """Each species' other name in the region shown, besides the one shown: its English
    name when a local one is shown ("Robin" for "Rougegorge familier"), else its name in
    the first of the region's languages that has one. Species with no other name are
    left out."""
    ids = json.dumps(list(taxon_ids))
    region = current_region(conn)
    languages = name_languages(region)
    local: dict[int, dict[str, str]] = defaultdict(dict)
    for tid, language, name in conn.execute(
        "SELECT taxon_id, language, name FROM taxon_local "
        "WHERE region = ? AND taxon_id IN (SELECT value FROM json_each(?))",
        (region, ids),
    ):
        local[tid][language] = name
    others: dict[int, str] = {}
    for tid, shown, english in conn.execute(
        f"SELECT id, common_name, {ENGLISH_NAME} FROM taxon "
        "WHERE id IN (SELECT value FROM json_each(:ids))",
        {"region": region, "ids": ids},
    ):
        names = [english, *(local[tid].get(language) for language in languages)]
        other = next((n for n in names if n and n.casefold() != (shown or "").casefold()), None)
        if other:
            others[tid] = other
    return others


def packs(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """The species packs installed, the UK first."""
    return conn.execute("SELECT * FROM species_pack ORDER BY region != 'uk', name").fetchall()


# A region's pack installed before 1.17.0, or from a pack list without credits, holds
# GBIF's data only (docs/36, section 7)
GBIF_CREDIT = "GBIF.org and the GBIF Backbone Taxonomy, CC BY 4.0"
# Packs with that credit count every record, and some records' licence is CC BY-NC. Newer
# packs count only the open ones, and their credit says so (docs/39, section 1)
GBIF_CREDIT_SHOWN = f"{GBIF_CREDIT} (some record counts CC BY-NC 4.0)"


def pack_credits(conn: sqlite3.Connection) -> list[str]:
    """Whose data the regions' packs hold, each once, in the order the packs give them
    (the UK list is credited on its own)."""
    credits: list[str] = []
    for (stored,) in conn.execute(
        "SELECT credits FROM species_pack WHERE source = 'gbif' ORDER BY name"
    ):
        for credit in json.loads(stored) if stored else [GBIF_CREDIT]:
            if credit == GBIF_CREDIT:
                credit = GBIF_CREDIT_SHOWN
            if credit not in credits:
                credits.append(credit)
    return credits


def get_meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM app_meta WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO app_meta (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
