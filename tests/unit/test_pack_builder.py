"""The species pack builder's rules (scripts/build_species_packs.py), on made-up data:
no internet and no GBIF file needed."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from build_species_packs import (
    DOWNLOADS,
    Candidate,
    choose_names,
    is_hybrid_cross,
    lineage,
    only_english,
    record,
    tidy,
    wants_a_name,
)


def test_lists_and_combinations_are_not_names():
    for bad in ("House/Italian Sparrow", "Fox, Red Fox", "Northern Cardinal (Common)", "", "  "):
        assert tidy(bad) is None
    assert tidy("house sparrow") == "House Sparrow"  # all lower case: capitalised
    assert tidy("Black-capped Chickadee") == "Black-capped Chickadee"  # left as written
    assert tidy("  European   Starling ") == "European Starling"
    # a capital S after an apostrophe (docs/39), and only that
    assert tidy("Dryad'S Saddle") == "Dryad's Saddle"
    assert tidy("Curly Heron'S-Bill Moss") == "Curly Heron's-Bill Moss"
    assert tidy("Roesel’S Bush Cricket") == "Roesel’s Bush Cricket"
    for right in ("Dryad's Saddle", "O'Shea's Moss", "Painted 'Sally", "DRYAD'S SADDLE"):
        assert tidy(right) == right
    # a capital I scanned as a small l (docs/29 step 2), and only that
    assert tidy("Fiji Crested lguana") == "Fiji Crested Iguana"
    assert tidy("Round lsland Day Gecko") == "Round Island Day Gecko"
    assert tidy("lhering’s Spiny-rat") == "Ihering’s Spiny-rat"
    assert tidy("Gaoligong-lgel") == "Gaoligong-Igel"
    assert tidy("crooked lsland anole") == "Crooked Island Anole"
    for fine in ("Little Owl", "Llama", "Black-legged Kittiwake", "Small Tortoiseshell"):
        assert tidy(fine) == fine


def test_birds_use_the_names_us_birders_use():
    starling = [
        Candidate("Common Starling", "Multilingual IOC World Bird List, v11.2"),
        Candidate("Starling", "Martha's Vineyard species checklist"),
        Candidate("European/Spotless Starling", "The Clements Checklist"),
        Candidate("European Starling", "The Clements Checklist"),
    ]
    name, others = choose_names(starling, is_bird=True)
    assert name == "European Starling"  # Clements (eBird) first, the combination skipped
    assert others == ["Common Starling", "Starling"]  # still found by search


def test_other_groups_prefer_general_lists_and_us_names():
    beech = [
        Candidate("beech", "Brazilian Flora 2020 project"),
        Candidate("European Beech", "Checklist of Vermont Species", "US"),
        Candidate("Beech", "Dyntaxa. Svensk taxonomisk databas", "GB"),
    ]
    assert choose_names(beech, is_bird=False)[0] == "European Beech"
    assert choose_names([], is_bird=False) == (None, [])


def test_a_family_lists_french_german_and_spanish_names_are_not_english():
    """GBIF's lists named after a mammal family give each species its English, French,
    German and Spanish names, in that order, then more English ones, and call them all
    English (docs/36, section 13)."""
    fluffmouse = [
        Candidate("Meadow Fluffmouse", "Muridae"),
        Candidate("Souris duveteuse", "Muridae"),
        Candidate("Meadow Fluffmouse", "Catalogue of Life Checklist"),  # in between
        Candidate("Wiesenflauschmaus", "Muridae"),
        Candidate("Ratón esponjoso", "Muridae"),
        Candidate("Common Fluffmouse", "Muridae"),
        Candidate("Fluffy Meadow Mouse", "Muridae"),
    ]
    kept = only_english(fluffmouse)
    assert [c.name for c in kept] == [
        "Meadow Fluffmouse",
        "Meadow Fluffmouse",
        "Common Fluffmouse",
        "Fluffy Meadow Mouse",
    ]
    assert choose_names(kept, is_bird=False) == (
        "Meadow Fluffmouse",
        ["Common Fluffmouse", "Fluffy Meadow Mouse"],
    )
    # Each list counts its own names; other sources' are all kept, whatever their order
    two_lists = [
        Candidate("Hill Fluffmouse", "Cricetidae"),
        Candidate("Hill Fluffmouse", "Muridae"),
        Candidate("Souris des collines", "Cricetidae"),
        Candidate("Souris des collines", "Muridae"),
        Candidate("Upland Fluffmouse", "Mammal Species of the World"),
        Candidate("Fluffmouse", "Mammal Species of the World"),
        Candidate("Hill Mouse", "Mammal Species of the World"),
    ]
    assert [c.name for c in only_english(two_lists)] == [
        "Hill Fluffmouse",
        "Hill Fluffmouse",
        "Upland Fluffmouse",
        "Fluffmouse",
        "Hill Mouse",
    ]
    # The snapping shrimps' list, one English name a species, is left as it is
    shrimp = [Candidate("Dotted Snapping Shrimp", "Alpheidae")]
    assert only_english(shrimp) == shrimp
    assert only_english([]) == []


def test_a_family_lists_name_that_another_source_gives_too_still_counts():
    """A list's order is sometimes off (its English name 2nd). A name another source gives
    too stays, and so does its vote: the name both give is the one shown."""
    mole = [
        Candidate("Bamboo Mole", "Catalogue of Life Checklist"),
        Candidate("Valley Mole", "Catalogue of Life Checklist"),
        Candidate("Topo del valle", "Talpidae"),  # its 1st name: can't be told apart (rare)
        Candidate("valley mole", "Talpidae"),
        Candidate("Taupe des vallées", "Talpidae"),
        Candidate("Tal-Maulwurf", "Talpidae"),
    ]
    kept = only_english(mole)
    assert [c.name for c in kept] == ["Bamboo Mole", "Valley Mole", "Topo del valle", "valley mole"]
    assert choose_names(kept, is_bird=False)[0] == "Valley Mole"


def test_the_backbones_english_names_leave_out_a_family_lists_other_languages(tmp_path):
    """read_backbone() gives only_english()'s names, and a German name it took for English
    is searched for as German again."""
    import zipfile

    import build_species_packs as b

    path = tmp_path / "backbone.zip"
    taxa = [
        "taxonID\tacceptedNameUsageID\ttaxonomicStatus\ttaxonRank\tcanonicalName\tkingdom",
        "7\t\taccepted\tspecies\tFluffomys pratensis\tAnimalia",
    ]
    names = [
        "taxonID\tvernacularName\tlanguage\tcountryCode\tsource",
        "7\tMeadow Fluffmouse\ten\t\tMuridae",
        "7\tSouris duveteuse\ten\t\tMuridae",
        "7\tWiesenflauschmaus\ten\t\tMuridae",
        "7\tRatón esponjoso\ten\t\tMuridae",
        "7\tCommon Fluffmouse\ten\t\tMuridae",
        "7\tWiesenflauschmaus\tde\t\tA German list of mammals",
    ]
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Taxon.tsv", "\n".join(taxa) + "\n")
        z.writestr("VernacularName.tsv", "\n".join(names) + "\n")
    _, _, english, local, _ = b.read_backbone(path, {7}, {"de"})
    assert [c.name for c in english[7]] == ["Meadow Fluffmouse", "Common Fluffmouse"]
    assert english[8] == []  # any species: main() adds names from GBIF's species pages
    in_german = {"de": [c.name for c in local[7]["de"]]}
    assert b.local_names(in_german, ("de",), {c.name for c in english[7]}) == ["Wiesenflauschmaus"]


def test_a_record_is_in_the_uk_lists_format():
    taxon = {
        "canonicalName": "Cardinalis cardinalis",
        "scientificName": "Cardinalis cardinalis (Linnaeus, 1758)",
        "scientificNameAuthorship": "(Linnaeus, 1758)",
        "kingdom": "Animalia",
        "phylum": "Chordata",
        "class": "Aves",
        "order": "Passeriformes",
        "family": "Cardinalidae",
    }
    rec = record(
        2490384,
        812_345,
        taxon,
        ["Richmondena cardinalis"],
        [Candidate("Northern Cardinal", "The Clements Checklist")],
    )
    assert rec == {
        "k": "gbif:2490384",
        "r": "species",
        "s": "Cardinalis cardinalis",
        "a": "(Linnaeus, 1758)",
        "c": "Northern Cardinal",
        "l": ["Animalia", "Chordata", "Aves", "Passeriformes", "Cardinalidae"],
        "pr": 812_345,
        "sy": ["Richmondena cardinalis"],
    }


def test_fish_without_a_class_are_filed_as_fish():
    """GBIF gives ray-finned fish no class; Thicket sorts by class, so it's filled in."""
    perch = {
        "kingdom": "Animalia",
        "phylum": "Chordata",
        "order": "Perciformes",
        "family": "Percidae",
    }
    assert lineage(perch) == ["Animalia", "Chordata", "Actinopterygii", "Perciformes", "Percidae"]
    lizard = {
        "kingdom": "Animalia",
        "phylum": "Chordata",
        "class": "Squamata",
        "family": "Iguanidae",
    }
    assert lineage(lizard)[2] == "Squamata"  # left alone (sorted by its own rule)


def test_a_bracketed_name_is_used_only_when_there_is_nothing_better():
    muscovy = [Candidate("Muscovy Duck (Domestic type)", "The Clements Checklist")]
    assert choose_names(muscovy, is_bird=True) == ("Muscovy Duck", [])
    cardinal = [
        Candidate("Northern Cardinal (Common)", "The Clements Checklist"),
        Candidate("Northern Cardinal", "Taxonomy in Flux Checklist"),
    ]
    assert choose_names(cardinal, is_bird=True)[0] == "Northern Cardinal"


def test_crosses_between_species_are_left_out_but_named_hybrids_kept():
    assert is_hybrid_cross("Anas rubripes x platyrhynchos")
    assert is_hybrid_cross("Quercus alba × macrocarpa")
    assert not is_hybrid_cross("Mentha × piperita")  # peppermint: a hybrid species
    assert not is_hybrid_cross("Cardinalis cardinalis")


def test_only_vertebrates_and_dragonflies_get_a_name_looked_up():
    bird = {"kingdom": "Animalia", "phylum": "Chordata", "class": "Aves", "order": "Anseriformes"}
    darter = {"kingdom": "Animalia", "phylum": "Arthropoda", "class": "Insecta", "order": "Odonata"}
    beetle = {
        "kingdom": "Animalia",
        "phylum": "Arthropoda",
        "class": "Insecta",
        "order": "Coleoptera",
    }
    assert wants_a_name(bird) and wants_a_name(darter) and not wants_a_name(beetle)


# ---- Europe (docs/23-europe-packs-plan.md) --------------------------------------------
def test_europe_uses_the_uk_name_first_then_british_and_irish_ones():
    from build_species_packs import EUROPE_NAMES

    robin = [
        Candidate("European Robin", "IOC World Bird List"),
        Candidate("Robin Redbreast", "Some list", "GB"),
    ]
    name, others = choose_names(robin, True, EUROPE_NAMES, uk_name="Robin")
    assert name == "Robin" and others == ["Robin Redbreast", "European Robin"]
    redstart = [
        Candidate("Black Redstart", "The Clements Checklist"),
        Candidate("Black redstart", "Catalogue of Life Checklist", "GB"),
    ]
    assert choose_names(redstart, True, EUROPE_NAMES)[0] == "Black redstart"  # used in GB
    wren = [
        Candidate("Eurasian Wren", "The Clements Checklist"),
        Candidate("Northern Wren", "IOC World Bird List"),
    ]
    assert choose_names(wren, True, EUROPE_NAMES)[0] == "Northern Wren"  # IOC before Clements
    assert choose_names(wren, True)[0] == "Eurasian Wren"  # the US keeps Clements first


def test_local_names_for_search():
    from build_species_packs import local_names

    by_language = {
        "fr": ["rougequeue noir", "Rougequeue noir", "Rougequeue Noir / Titys", "Rossignol"],
        "nl": ["Zwarte Roodstaart"],
        "de": ["Hausrotschwanz"],
    }
    assert local_names(by_language, ("fr", "nl"), {"Black Redstart"}) == [
        "Rougequeue noir",  # only the first letter capitalised, and only once
        "Rossignol",
        "Zwarte Roodstaart",
    ]
    assert local_names(by_language, (), set()) == []  # Gibraltar: English only


def test_a_local_name_is_tidied_but_otherwise_kept_as_written():
    from build_species_packs import tidy_local

    assert tidy_local("rougegorge familier") == "Rougegorge familier"
    assert tidy_local("  Merle   noir ") == "Merle noir"
    assert tidy_local("Rotkehlchen") == "Rotkehlchen"
    for bad in ("pombo-doméstico / pombo-das-rochas", "Igel (Tier)", "Ab, Cd", "", "x" * 61):
        assert tidy_local(bad) is None
    # no l-for-I fix, unlike English: these are real words
    assert tidy_local("lelek") == "Lelek" and tidy_local("llinos") == "Llinos"
    # another name in brackets after a Chinese or Japanese one is left out
    assert tidy_local("白頭翁〔白頭鵯〕") == "白頭翁"
    assert tidy_local("ヒナハゼ（イチマツハゼ）") == "ヒナハゼ"


def test_a_name_must_be_written_the_way_the_region_writes_its_language():
    from build_species_packs import fits_script

    assert fits_script("Rougegorge familier", "fr", "fr")
    assert not fits_script("Da xióngmāo", "zh", "cn")  # Chinese in Latin letters
    assert not fits_script("藤黄檀 Teng Huang Tan", "zh", "cn")  # ... or partly
    assert not fits_script("Shijūkara", "ja", "jp")
    assert not fits_script("Itokake Ho’okagi-haze", "ja", "jp")
    assert fits_script("シジュウカラ", "ja", "jp")
    assert not fits_script("美 丽沙鳅", "zh", "cn")  # Chinese has no spaces
    assert fits_script("原鸽", "zh", "cn") and not fits_script("原鸽", "zh", "tw")  # simplified
    assert fits_script("原鴿", "zh", "tw") and not fits_script("原鴿", "zh", "cn")  # traditional
    assert fits_script("原鴿", "zh", "hk") and fits_script("原鸽", "zh", "sg")
    # simplified, with characters outside the mainland's old character set (GB2312)
    assert fits_script("白鹡鸰", "zh", "cn") and fits_script("小䴙䴘", "zh", "cn")
    assert not fits_script("白鹡鸰", "zh", "tw") and fits_script("白鶺鴒", "zh", "tw")
    assert fits_script("家麻雀", "zh", "cn") and fits_script("家麻雀", "zh", "tw")  # both


def test_the_local_name_most_sources_agree_on_is_shown():
    from build_species_packs import preferred_local

    hedgehog = [
        Candidate("Hérisson", "A red list"),
        Candidate("hérisson d'Europe", "A habitats list"),
        Candidate("Hérisson d'Europe", "Belgian Species List"),
        Candidate("Hérisson D'Europe", "A third list"),
    ]
    # three sources, capitals not counting; shown as most of them spell it
    assert preferred_local(hedgehog, "fr", "fr", False) == "Hérisson d'Europe"
    # one source listing a name twice is still one source
    twice = [
        Candidate("Aaa", "X"),
        Candidate("Aaa", "X"),
        Candidate("Bbb", "Y"),
        Candidate("Bbb", "Z"),
    ]
    assert preferred_local(twice, "fr", "fr", False) == "Bbb"
    # a tie goes to a national list, then the IOC list, then the name listed most often,
    # then the first found
    tie = [
        Candidate("Igel", "A red list"),
        Candidate("Braunbrustigel", "Taxon list of animals with German names, 2021"),
        Candidate("Westigel", "Multilingual IOC World Bird List, v11.2"),
    ]
    assert preferred_local(tie, "de", "de", False) == "Braunbrustigel"
    assert preferred_local(tie[::2], "de", "de", False) == "Westigel"
    other = [tie[0], Candidate("Ostigel", "Another list")]
    assert preferred_local(other, "de", "de", False) == "Igel"
    minnow = [Candidate(n, src) for src in ("A", "B") for n in ("Amarante", "Vairon", "Vairon")]
    assert preferred_local(minnow, "fr", "fr", False) == "Vairon"
    assert preferred_local([Candidate("Igel / Stachelschwein", "A")], "de", "de", False) is None
    assert preferred_local([], "de", "de", False) is None


def test_birds_take_the_ioc_lists_local_name_first_if_chosen():
    from build_species_packs import preferred_local

    sparrow = [
        Candidate("Gorrión casero", "A list from Mexico"),
        Candidate("Gorrión casero", "A list from Argentina"),
        Candidate("Gorrión común", "Multilingual IOC World Bird List, v11.2"),
    ]
    assert preferred_local(sparrow, "es", "es", True) == "Gorrión común"
    assert preferred_local(sparrow, "es", "mx", True, ioc_first=False) == "Gorrión casero"
    assert preferred_local(sparrow, "es", "es", False) == "Gorrión casero"  # not a bird


def test_latin_americas_spanish_bird_names_are_the_ones_most_sources_agree_on():
    from build_species_packs import AGREED_FIRST, latin_american_countries, local_preferred

    sparrow = {
        "es": [
            Candidate("Gorrión casero", "A list from Mexico"),
            Candidate("Gorrión casero", "A list from Argentina"),
            Candidate("Gorrión común", "Multilingual IOC World Bird List, v11.2"),
        ],
        "pt": [Candidate("Pardal", "Multilingual IOC World Bird List, v11.2")],
    }
    mexico = next(a for a in latin_american_countries() if a.region == "mx")
    agreed = AGREED_FIRST.get(mexico.group, frozenset())
    assert local_preferred(sparrow, ("es",), "mx", True, None, agreed) == {"es": "Gorrión casero"}
    assert local_preferred(sparrow, ("es",), "es", True) == {"es": "Gorrión común"}  # Spain
    assert agreed == {"es"}  # Portuguese and the rest take the IOC list's


def test_capitals_follow_how_the_language_writes_its_names():
    from build_species_packs import case_votes, fix_capitals

    # Names with every word capitalised ("Mirlo Común") say nothing about ordinary words
    written = {
        "es": [
            *("Gorrión casero", "Garza real", "Pinzón azul", "Correlimos de Baird"),
            *("Mirlo Común", "Jilguero Europeo"),
        ],
        "fr": [
            *("Bernache du Canada", "Grue du Canada", "Pruche du Canada", "Bernache du canada"),
            *("Sapin pectiné", "Prêle des Eaux", "Merle noir"),
        ],
        "nl": ["Grote Canadese gans", "Kleine Canadese gans", "Grauwe gans"],
    }
    votes = case_votes([{lang: [Candidate(n, "A") for n in ns] for lang, ns in written.items()}])
    # ordinary words: small, as the language writes them, even ones no name shows
    assert fix_capitals("Mirlo Común", "es", votes) == "Mirlo común"
    assert fix_capitals("Serín Verdecillo", "es", votes) == "Serín verdecillo"
    assert fix_capitals("Pinzón Azul de Gran Canaria", "es", votes) == "Pinzón azul de Gran Canaria"
    assert fix_capitals("Correlimos de Baird", "es", votes) == "Correlimos de Baird"
    assert fix_capitals("Grote Canadese Gans", "nl", votes) == "Grote Canadese gans"
    # places and people after "de", "du": capitals when names clearly write them so
    assert fix_capitals("Grue du canada", "fr", votes) == "Grue du Canada"
    assert fix_capitals("Prêle des eaux", "fr", votes) == "Prêle des eaux"  # only one says Eaux
    assert fix_capitals("Buis de sapin", "fr", votes) == "Buis de sapin"  # "Sapin pectiné"
    # left as written
    assert fix_capitals("Grand Cormoran", "fr", votes, is_bird=True) == "Grand Cormoran"  # CINFO
    assert fix_capitals("Busard Saint-Martin", "fr", votes) == "Busard Saint-Martin"
    assert fix_capitals("Großer Brachvogel", "de", votes) == "Großer Brachvogel"
    assert fix_capitals("La Grande Sauterelle verte", "fr", votes) == "La Grande Sauterelle verte"
    assert fix_capitals("Mirlo Común", "it", votes) == "Mirlo Común"  # no names to go by


def test_a_packs_shown_local_names_one_per_language():
    from build_species_packs import local_preferred

    belgium = {
        "fr": [Candidate("Rougegorge familier", "Belgian Species List")],
        "nl": [Candidate("Roodborst", "Belgian Species List")],
        "de": [Candidate("Robin", "A list")],  # Latin letters are fine for German
    }
    assert local_preferred(belgium, ("fr", "nl", "de"), "be", True) == {
        "fr": "Rougegorge familier",
        "nl": "Roodborst",
        "de": "Robin",
    }
    assert local_preferred(belgium, ("fr", "nl"), "be", True) == {
        "fr": "Rougegorge familier",
        "nl": "Roodborst",
    }
    assert local_preferred({}, ("fr",), "fr", True) == {}
    # Norwegian's three codes give one name, under "no"
    norway = {
        "nb": [Candidate("Rødstrupe", "A")],
        "nn": [Candidate("Raudstrupe", "B")],
        "no": [Candidate("Rødstrupe", "C")],
    }
    assert local_preferred(norway, ("no", "nb", "nn"), "no", True) == {"no": "Rødstrupe"}
    # Chinese in the region's own script; Latin letters left out
    pigeon = {"zh": [Candidate("Yuan ge", "A"), Candidate("原鸽", "B"), Candidate("原鴿", "C")]}
    assert local_preferred(pigeon, ("zh",), "cn", True) == {"zh": "原鸽"}
    assert local_preferred(pigeon, ("zh",), "tw", True) == {"zh": "原鴿"}
    assert local_preferred({"zh": [Candidate("Yuan ge", "A")]}, ("zh",), "cn", True) == {}
    # a language with no name of its own takes one from the species' older names
    wigeon = {"nl": [Candidate("Smient", "A")]}
    older = {"fr": [Candidate("Canard siffleur", "A")], "nl": [Candidate("Fluiteend", "B")]}
    assert local_preferred(wigeon, ("fr", "nl"), "be", True, older) == {
        "fr": "Canard siffleur",
        "nl": "Smient",
    }


# ---- names from newer sources (docs/36) ---------------------------------------------------
IOC_2021 = "Multilingual IOC World Bird List, v11.2"  # the Backbone's
IOC_NOW = "Multilingual IOC World Bird List, v15.2"


def an_area(region: str, languages: tuple[str, ...], group: str | None = None):
    from build_species_packs import Area

    from wildlife.domain.regions import EUROPE, REGIONS

    known = REGIONS.get(region)
    return Area(region, region, (), group or (known.group if known else EUROPE), languages)


def test_a_name_with_a_character_no_font_shows_is_never_used():
    from build_species_packs import local_names, local_preferred

    laughingthrush = {
        "zh": [
            Candidate("橙翅噪鶥\ue00e", "A list"),
            Candidate("橙翅噪鶥\ue00e", "B list"),  # two sources agree, but it's a box
            Candidate("橙翅噪鹛", "C list"),
        ]
    }
    assert local_preferred(laughingthrush, ("zh",), "cn", True) == {"zh": "橙翅噪鹛"}
    texts = {"zh": [c.name for c in laughingthrush["zh"]]}
    assert local_names(texts, ("zh",), set()) == ["橙翅噪鹛"]


def test_serbian_names_are_in_latin_letters_only():
    from build_species_packs import fits_script

    assert fits_script("Crvendać", "sr", "rs") and not fits_script("Црвендаћ", "sr", "rs")
    assert fits_script("Зарянка", "ru", "ru")  # other languages in Cyrillic as before


def test_each_region_takes_the_ioc_lists_column_for_it():
    from build_species_packs import ioc_columns

    ioc = {
        "zh": [Candidate("蛇雕", IOC_NOW)],  # written the same in both scripts
        "zh-Hant": [Candidate("大冠鷲", IOC_NOW)],
        "pt": [Candidate("Pardal-de-telhado", IOC_NOW)],
        "pt-PT": [Candidate("Pardal-comum", IOC_NOW)],
        "ja": [Candidate("カンムリワシ", IOC_NOW)],
    }
    assert ioc_columns(ioc, "cn") == {
        "zh": [Candidate("蛇雕", IOC_NOW)],
        "pt": [Candidate("Pardal-de-telhado", IOC_NOW)],
        "ja": [Candidate("カンムリワシ", IOC_NOW)],
    }
    assert ioc_columns(ioc, "tw")["zh"] == [Candidate("大冠鷲", IOC_NOW)]
    assert ioc_columns(ioc, "hk")["zh"] == [Candidate("大冠鷲", IOC_NOW)]
    assert ioc_columns(ioc, "pt")["pt"] == [Candidate("Pardal-comum", IOC_NOW)]  # Portugal
    assert ioc_columns(ioc, "ao")["pt"] == [Candidate("Pardal-de-telhado", IOC_NOW)]  # Angola
    # no traditional name: none, not the mainland's
    assert "zh" not in ioc_columns({"zh": [Candidate("蛇雕", IOC_NOW)]}, "tw")


def test_birds_take_the_ioc_lists_current_name_in_place_of_the_2021_lists():
    from build_species_packs import ExtraNames, names_in_languages

    others = [Candidate("Großer Brachvogel", source) for source in "ABCDE"]
    curlew = {"de": [Candidate("Großer Brachvogel", IOC_2021), *others]}
    extra = ExtraNames(ioc={"de": [Candidate("Brachvogel", IOC_NOW)]})
    germany = an_area("de", ("de",))
    ln, lp = names_in_languages(curlew, germany, True, {"Eurasian Curlew"}, extra=extra)
    # six sources agree on the old name, so it's replaced, not just added
    assert lp == {"de": "Brachvogel"}
    assert ln == ["Großer Brachvogel", "Brachvogel"]  # both found by search
    # a language the current list doesn't name it in keeps the 2021 list's name
    extra = ExtraNames(ioc={"fr": [Candidate("Courlis cendré", IOC_NOW)]})
    assert names_in_languages(curlew, germany, True, set(), extra=extra)[1] == {
        "de": "Großer Brachvogel"
    }
    # Norwegian's three codes are one language
    robin = {"nb": [Candidate("Rødstrupe", IOC_2021), Candidate("Rødstrupe", "A")]}
    extra = ExtraNames(ioc={"no": [Candidate("Raudstrupe", IOC_NOW)]})
    norway = an_area("no", ("no", "nb", "nn"))
    assert names_in_languages(robin, norway, True, set(), extra=extra)[1] == {"no": "Raudstrupe"}
    # ... but not by a name that can't be shown there: the old one stays
    shrike_babbler = {
        "pl": [Candidate("Wróbel", IOC_2021)],
        "zh": [Candidate("红翅贝鸟鹛", IOC_2021)],
    }
    extra = ExtraNames(
        ioc={
            "pl": [Candidate("wróbel (zwyczajny)", IOC_NOW)],  # brackets: never shown
            "zh": [Candidate("爪哇红翅鵙鹛", IOC_NOW)],  # 鵙: traditional, not for China
        }
    )
    china = an_area("cn", ("zh", "pl"))
    assert names_in_languages(shrike_babbler, china, True, set(), extra=extra)[1] == {
        "zh": "红翅贝鸟鹛",
        "pl": "Wróbel",
    }


def test_portuguese_speaking_regions_but_portugal_hong_kong_and_macao_keep_the_2021_lists_bird_names():
    from build_species_packs import IOC_2021_KEPT, ExtraNames, names_in_languages

    portuguese = ["ao", "br", "cv", "gw", "mz", "st", "tl"]  # all but Portugal (docs/36, 12.8)
    assert sorted(IOC_2021_KEPT) == sorted([*portuguese, "hk", "mo"])
    sparrow = {"pt": [Candidate("pardal", IOC_2021)]}
    extra = ExtraNames(
        ioc={
            "pt": [Candidate("pardal-de-telhado", IOC_NOW)],
            "pt-PT": [Candidate("pardal-comum", IOC_NOW)],
        }
    )
    for region in portuguese:
        ln, lp = names_in_languages(sparrow, an_area(region, ("pt",)), True, set(), extra=extra)
        assert lp == {"pt": "Pardal"} and ln == ["Pardal", "Pardal-de-telhado"], region
    portugal = names_in_languages(sparrow, an_area("pt", ("pt",)), True, set(), extra=extra)
    assert portugal[1] == {"pt": "Pardal-comum"}  # Portugal's own column of the current list
    # where Brazil has no name, the current list's fills the gap
    assert names_in_languages({}, an_area("br", ("pt",)), True, set(), extra=extra)[1] == {
        "pt": "Pardal-de-telhado"
    }
    kingfisher = {"zh": [Candidate("白胸翡翠", IOC_2021)]}
    extra = ExtraNames(ioc={"zh-Hant": [Candidate("蒼翡翠", IOC_NOW)]})
    for region, name in (("hk", "白胸翡翠"), ("mo", "白胸翡翠"), ("tw", "蒼翡翠")):
        shown = names_in_languages(kingfisher, an_area(region, ("zh",)), True, set(), extra=extra)
        assert shown[1] == {"zh": name}


def test_newer_sources_only_fill_gaps_then_wikipedia_titles_last():
    from build_species_packs import WIKIPEDIA, ExtraNames, names_in_languages

    hedgehog = {"de": [Candidate("Igel", "A red list")]}
    extra = ExtraNames(
        more={
            "de": [Candidate("Braunbrustigel", f"Catalogue of Life: {i}") for i in range(3)],
            "ja": [
                Candidate("ヨーロッパハリネズミ", "Catalogue of Life: 1"),
                Candidate("ナミハリネズミ", "Wikidata"),
                Candidate("ナミハリネズミ", "Catalogue of Life: 2"),
            ],
        },
        titles={
            "ja": [Candidate("ハリネズミ", WIKIPEDIA)],
            "ko": [Candidate("고슴도치", WIKIPEDIA)],
        },
    )
    ln, lp = names_in_languages(
        hedgehog, an_area("xx", ("de", "ja", "ko")), False, set(), extra=extra
    )
    # today's name stays, however many newer sources agree on another; a gap takes the
    # name most of them agree on; a Wikipedia title only where nothing else has a name
    assert lp == {"de": "Igel", "ja": "ナミハリネズミ", "ko": "고슴도치"}
    assert ln == [
        "Igel",
        "Braunbrustigel",
        "ヨーロッパハリネズミ",
        "ナミハリネズミ",
        "ハリネズミ",
        "고슴도치",
    ]
    # a bird's gap takes the IOC list's name before others agreed on
    extra = ExtraNames(
        ioc={"ko": [Candidate("고슴도치새", IOC_NOW)]},
        more={"ko": [Candidate("다른새", "Wikidata"), Candidate("다른새", "Catalogue of Life: 1")]},
    )
    assert names_in_languages({}, an_area("kr", ("ko",)), True, set(), extra=extra)[1] == {
        "ko": "고슴도치새"
    }
    # search gets newer names only as the region writes them: no traditional ones in China
    extra = ExtraNames(
        more={
            "zh": [
                Candidate("苏里南石鲶", "Catalogue of Life"),
                Candidate("蘇里南石鯰", "Wikidata"),
            ]
        }
    )
    china, taiwan = an_area("cn", ("zh",)), an_area("tw", ("zh",))
    assert names_in_languages({}, china, False, set(), extra=extra)[0] == ["苏里南石鲶"]
    assert names_in_languages({}, taiwan, False, set(), extra=extra)[0] == ["蘇里南石鯰"]
    # ... but today's search names stay as they are
    today = {"zh": [Candidate("蘇里南石鯰", "A list")]}
    assert names_in_languages(today, china, False, set(), extra=extra)[0] == [
        "蘇里南石鯰",
        "苏里南石鲶",
    ]
    # Serbian in Latin letters, even if more sources write it in Cyrillic
    extra = ExtraNames(
        more={
            "sr": [
                Candidate("Црвендаћ", "Catalogue of Life: 1"),
                Candidate("Црвендаћ", "Wikidata"),
                Candidate("Crvendać", "Catalogue of Life: 2"),
            ]
        }
    )
    assert names_in_languages({}, an_area("rs", ("sr",)), True, set(), extra=extra)[1] == {
        "sr": "Crvendać"
    }


def test_latin_americas_spanish_gaps_take_the_name_most_sources_agree_on():
    from build_species_packs import ExtraNames, names_in_languages

    extra = ExtraNames(
        ioc={"es": [Candidate("Aura gallipavo", IOC_NOW)]},
        more={
            "es": [
                Candidate("Zopilote aura", "Catalogue of Life: 1"),
                Candidate("Zopilote aura", "Wikidata"),
            ]
        },
    )
    assert names_in_languages({}, an_area("mx", ("es",)), True, set(), extra=extra)[1] == {
        "es": "Zopilote aura"
    }
    assert names_in_languages({}, an_area("es", ("es",)), True, set(), extra=extra)[1] == {
        "es": "Aura gallipavo"  # Spain: the IOC list's, as for its other birds
    }
    # and Mexico's name today stays, though the IOC list now has a newer one
    today = {
        "es": [
            Candidate("Zopilote aura", "A list from Mexico"),
            Candidate("Zopilote aura", "A list from Argentina"),
            Candidate("Aura gallipavo", IOC_2021),
        ]
    }
    extra = ExtraNames(ioc={"es": [Candidate("Aura cabecirroja", IOC_NOW)]})
    assert names_in_languages(today, an_area("mx", ("es",)), True, set(), extra=extra)[1] == {
        "es": "Zopilote aura"
    }


def test_without_newer_names_a_species_names_are_as_before():
    from build_species_packs import local_names, local_preferred, names_in_languages

    belgium = {
        "fr": [
            Candidate("Rougegorge familier", "Belgian Species List"),
            Candidate("Rouge-gorge", "A"),
        ],
        "nl": [Candidate("Roodborst", "Belgian Species List")],
    }
    languages = ("fr", "nl", "de")
    ln, lp = names_in_languages(belgium, an_area("be", languages), True, {"Robin"})
    assert lp == local_preferred(belgium, languages, "be", True)
    texts = {lang: [c.name for c in cs] for lang, cs in belgium.items()}
    assert ln == local_names(texts, languages, {"Robin"})
    assert names_in_languages({}, an_area("be", languages), True, set()) == (None, None)


def test_a_european_record_carries_its_local_names(tmp_path):
    from build_species_packs import EUROPE_NAMES, write_manifests

    taxon = {
        "canonicalName": "Phoenicurus ochruros",
        "scientificName": "Phoenicurus ochruros (S.G.Gmelin, 1774)",
        "kingdom": "Animalia",
        "class": "Aves",
    }
    rec = record(2492546, 50, taxon, [], [], EUROPE_NAMES, "Black Redstart", ["Rougequeue noir"])
    assert rec["c"] == "Black Redstart" and rec["ln"] == ["Rougequeue noir"]
    assert "lp" not in rec  # no name to show: no field
    shown = {"fr": "Rougequeue noir"}
    rec = record(
        2492546, 50, taxon, [], [], EUROPE_NAMES, "Black Redstart", ["Rougequeue noir"], shown
    )
    assert rec["lp"] == {"fr": "Rougequeue noir"}
    # Three lists, each with only the regions its versions know
    packs = [{"region": r} for r in ("fr", "tr", "us-oh", "ca-on", "au-tas", "nz")]
    write_manifests(tmp_path, {"format": 1, "packs": packs})
    import json

    def regions(name: str) -> list[str]:
        listed = json.loads((tmp_path / name).read_text(encoding="utf-8"))["packs"]
        return [p["region"] for p in listed]

    assert regions("manifest-3.json") == ["fr", "tr", "us-oh", "ca-on", "au-tas", "nz"]
    assert regions("manifest-2.json") == ["fr", "us-oh"]  # 1.6.0: no Turkey, no Canada...
    assert regions("manifest.json") == ["us-oh"]  # 1.1 to 1.5


def test_european_russia_is_west_of_the_urals():
    from build_species_packs import european_countries

    areas = {a.region: a for a in european_countries()}
    assert areas["ru-eu"].filters == (("country", "RU"), ("decimalLongitude", "19,60"))
    assert areas["ru"].filters == (("country", "RU"),)  # all of Russia
    assert areas["tr"].filters == (("country", "TR"),) and areas["tr"].languages == ("tr",)


def test_the_uk_lists_names_are_read_by_species_and_kingdom():
    from build_species_packs import uk_names

    names = uk_names()  # the UK list built into Thicket
    assert names[("erithacus rubecula", "animalia")] == "Robin"
    assert len(names) > 10_000


def test_the_uk_name_is_found_when_the_genus_differs():
    """GBIF's Sylvia curruca is the UK list's Curruca curruca: Lesser Whitethroat, not
    GBIF's Grey Whitethroat (the rule Thicket links them by, taxa.link_renamed)."""
    from build_species_packs import uk_name_for, uk_names

    uk = uk_names()
    assert uk_name_for(uk, "Sylvia curruca", "Animalia", ["Curruca curruca curruca"]) == (
        "Lesser Whitethroat"
    )
    assert uk_name_for(uk, "Erithacus rubecula", "Animalia", []) == "Robin"
    invented = {
        ("curruca communis", "animalia"): "Whitethroat",
        ("synonym", "sylvia communis", "animalia"): {"Whitethroat"},
        ("jasminum humile", "plantae"): "Italian Jasmine",
    }
    assert uk_name_for(invented, "Sylvia communis", "Animalia", []) == "Whitethroat"
    # a synonym that changes the species' own word isn't trusted
    assert uk_name_for(invented, "Chrysojasminum fruticans", "Plantae", ["Jasminum humile"]) is None


# ---- Canada, Australia and New Zealand (docs/24-canada-australia-nz-plan.md) ---------
def pretend_gbif(monkeypatch, areas: dict[str, str]):
    """GBIF's GADM areas: id -> name (a made-up answer, never the internet)."""
    import build_species_packs

    def get_json(path, params=None):
        if path == "occurrence/search":
            counts = [{"name": gid, "count": 1} for gid in [*areas, "USA.27_1"]]
            return {"facets": [{"counts": counts}]}
        return {"name": areas[path.removeprefix("geocode/gadm/")]}

    monkeypatch.setattr(build_species_packs, "get_json", get_json)


def test_species_pages_are_asked_a_few_at_a_time_with_a_short_wait(monkeypatch):
    """docs/26 step 3: each page once, in order, and a stalled one isn't waited on for
    the 3 minutes a big search may need."""
    import build_species_packs as b

    asked = []

    def get_json(path, params=None, timeout=180):
        asked.append((path, timeout))
        return {"key": int(path.removeprefix("species/"))}

    monkeypatch.setattr(b, "get_json", get_json)
    pages = b.species_pages([5, 3, 9])
    assert list(pages) == [5, 3, 9] and pages[3] == {"key": 3}
    assert sorted(asked) == [(f"species/{k}", b.SPECIES_PAGE_TIMEOUT) for k in (3, 5, 9)]
    assert b.SPECIES_PAGE_TIMEOUT < 180 and b.LOOKUPS_AT_ONCE > 1
    assert b.species_pages([]) == {}


def test_australias_states_with_jervis_bay_in_new_south_wales(monkeypatch):
    from build_species_packs import australian_states

    names = [
        "Ashmore and Cartier Islands",
        "Australian Capital Territory",
        "Coral Sea Islands Territory",
        "Jervis Bay Territory",
        "New South Wales",
        "Northern Territory",
        "Queensland",
        "South Australia",
        "Tasmania",
        "Victoria",
        "Western Australia",
    ]
    pretend_gbif(monkeypatch, {f"AUS.{i + 1}_1": n for i, n in enumerate(names)})
    areas = {a.region: a for a in australian_states()}
    assert len(areas) == 8  # the remote reefs are left out
    assert areas["au-nsw"].filters == (
        ("country", "AU"),
        ("gadmLevel1Gid", "AUS.4_1"),  # Jervis Bay Territory
        ("gadmLevel1Gid", "AUS.5_1"),
    )
    assert areas["au-tas"].name == "Tasmania" and areas["au-tas"].group == "Australia"


def test_canadas_provinces_match_gadms_accented_names(monkeypatch):
    from build_species_packs import canadian_provinces

    from wildlife.domain.regions import PROVINCE_CODES

    names = [n if n != "Quebec" else "Québec" for n in PROVINCE_CODES]  # as GADM has it
    pretend_gbif(monkeypatch, {f"CAN.{i + 1}_1": n for i, n in enumerate(names)})
    areas = {a.region: a for a in canadian_provinces()}
    assert len(areas) == 13
    assert areas["ca-qc"].name == "Quebec" and areas["ca-qc"].languages == ("fr",)
    assert areas["ca-on"].languages == () and areas["ca-on"].style.home == ("CA", "US")


def test_an_area_gbif_has_but_thicket_doesnt_stops_the_build(monkeypatch):
    import pytest
    from build_species_packs import canadian_provinces

    pretend_gbif(monkeypatch, {"CAN.1_1": "Alberta", "CAN.99_1": "Somewhere New"})
    with pytest.raises(SystemExit, match="Somewhere New"):
        canadian_provinces()


def test_regions_are_chosen_by_code_or_group(monkeypatch):
    import build_species_packs as b

    def made_up(prefix, group, codes):
        return lambda: [b.Area(f"{prefix}{c}", c, (), group) for c in codes]

    monkeypatch.setattr(
        b,
        "SOURCES_OF_AREAS",
        (
            ("us", "United States", made_up("us-", "United States", ["oh", "ca"])),
            ("canada", "Canada", made_up("ca-", "Canada", ["on", "qc"])),
            ("australia", "Australia", made_up("au-", "Australia", ["tas"])),
            ("nz", "New Zealand", made_up("", "New Zealand", ["nz"])),
            ("europe", "Europe", made_up("", "Europe", ["fr", "ie"])),
            (
                "latin-america",
                "Latin America and the Caribbean",
                made_up("", "Latin America and the Caribbean", ["br", "cr"]),
            ),
            ("africa", "Africa", made_up("", "Africa", ["za", "ke"])),
            ("middle-east", "Middle East", made_up("", "Middle East", ["il"])),
            ("asia", "Asia", made_up("", "Asia", ["jp", "cn"])),
        ),
    )
    regions = lambda asked: [a.region for a in b.chosen_areas(asked)]  # noqa: E731
    assert regions("ca-on,nz,fr") == ["ca-on", "nz", "fr"]
    assert regions("canada") == ["ca-on", "ca-qc"]
    assert regions("australia,us-oh") == ["us-oh", "au-tas"]
    assert regions("cr,ie") == ["ie", "cr"]  # bare codes: Europe's or Latin America's
    assert regions("latin-america") == ["br", "cr"]
    assert regions("ke,cr,fr") == ["fr", "cr", "ke"]  # Africa's bare codes too
    assert regions("africa") == ["za", "ke"]
    assert regions("asia,il") == ["il", "jp", "cn"]
    assert regions("middle-east") == ["il"]
    assert len(regions(None)) == 15
    import pytest

    with pytest.raises(SystemExit, match="ca-zz"):
        regions("ca-zz")


def test_australian_birds_get_ioc_and_australian_names():
    from build_species_packs import AUSTRALIA_NAMES, CANADA_NAMES

    magpie = [
        Candidate("Australian Magpie", "IOC World Bird List"),
        Candidate("Magpie", "Some other list", "AU"),
        Candidate("Australasian Magpie", "The Clements Checklist"),
    ]
    assert choose_names(magpie, True, AUSTRALIA_NAMES)[0] == "Magpie"  # Australians' own
    jay = [
        Candidate("Canada Jay", "The Clements Checklist"),
        Candidate("Grey Jay", "IOC World Bird List"),
    ]
    assert choose_names(jay, True, CANADA_NAMES)[0] == "Canada Jay"  # as eBird has it


def test_australia_and_new_zealand_spell_grey_the_british_way():
    from build_species_packs import AUSTRALIA_NAMES, US_NAMES

    fox = [Candidate("Gray-headed Flying Fox", "Catalogue of Life")]
    assert choose_names(fox, False, AUSTRALIA_NAMES)[0] == "Grey-headed Flying Fox"
    assert choose_names(fox, False, US_NAMES)[0] == "Gray-headed Flying Fox"
    whale = [Candidate("Gray's Beaked Whale", "Catalogue of Life")]  # named after Mr Gray
    assert choose_names(whale, False, AUSTRALIA_NAMES)[0] == "Gray's Beaked Whale"


def test_australias_rainbow_lorikeet_is_the_iocs_species_not_gbifs():
    """GBIF keeps the Rainbow and Coconut Lorikeets as one species; Australian (and the UK
    list's) Rainbow Lorikeets are Trichoglossus moluccanus, with GBIF's key for that name,
    so they never join the UK list's Coconut Lorikeet."""
    from build_species_packs import AUSTRALIA, EUROPE, PREFERRED, as_known_there

    lorikeet = {
        "canonicalName": "Trichoglossus haematodus",
        "scientificName": "Trichoglossus haematodus (Linnaeus, 1771)",
        "scientificNameAuthorship": "(Linnaeus, 1771)",
        "kingdom": "Animalia",
        "class": "Aves",
    }
    key, taxon, synonyms = as_known_there(2479686, lorikeet, ["Psittacus haematodus"], AUSTRALIA)
    assert (key, taxon["canonicalName"], synonyms) == (2479694, "Trichoglossus moluccanus", [])
    assert taxon["scientificNameAuthorship"] == "(Gmelin, 1788)"
    assert PREFERRED[AUSTRALIA][taxon["canonicalName"]] == "Rainbow Lorikeet"
    assert as_known_there(2479686, lorikeet, [], EUROPE) == (2479686, lorikeet, [])


def test_north_america_gets_the_aoss_newer_names():
    from build_species_packs import CANADA, PREFERRED, US

    for group in (US, CANADA):
        assert PREFERRED[group]["Perisoreus canadensis"] == "Canada Jay"
        assert PREFERRED[group]["Rhynchophanes mccownii"] == "Thick-billed Longspur"
        assert PREFERRED[group]["Larus canus"] == "Common Gull"  # North America's: Short-billed


def test_latin_america_is_cut_by_country_and_named_the_ioc_way():
    from build_species_packs import LATIN_AMERICA_NAMES, latin_american_countries

    areas = {a.region: a for a in latin_american_countries()}
    assert len(areas) == 52
    assert areas["gf"].filters == (("country", "GF"),)  # French Guiana: not in France's pack
    assert areas["br"].languages == ("pt",) and areas["br"].style is LATIN_AMERICA_NAMES
    kite = [
        Candidate("Gray-headed Kite", "The Clements Checklist"),
        Candidate("Grey-headed Kite", "IOC World Bird List"),
    ]
    assert choose_names(kite, True, LATIN_AMERICA_NAMES)[0] == "Grey-headed Kite"
    hummer = [
        Candidate("Rufous-tailed Hummingbird", "IOC World Bird List"),
        Candidate("Amazilia Hummingbird", "Some other list", "GB"),
    ]
    assert choose_names(hummer, True, LATIN_AMERICA_NAMES)[0] == "Rufous-tailed Hummingbird"


def test_africa_is_cut_by_country_and_named_the_ioc_way():
    from build_species_packs import AFRICA_NAMES, african_countries

    areas = {a.region: a for a in african_countries()}
    assert len(areas) == 60
    assert areas["re"].filters == (("country", "RE"),)  # Réunion: not in France's pack
    assert areas["ma"].languages == ("ar", "fr") and areas["ma"].style is AFRICA_NAMES
    go_away = [
        Candidate("Gray Go-away-bird", "The Clements Checklist"),
        Candidate("Grey Go-away-bird", "IOC World Bird List"),
    ]
    assert choose_names(go_away, True, AFRICA_NAMES)[0] == "Grey Go-away-bird"


def test_the_middle_east_and_asia_are_cut_by_country_and_named_the_ioc_way():
    from build_species_packs import ASIA_NAMES, asian_countries, middle_eastern_countries

    middle_east = {a.region: a for a in middle_eastern_countries()}
    asia = {a.region: a for a in asian_countries()}
    assert (len(middle_east), len(asia)) == (14, 34)
    assert asia["tw"].filters == (("country", "TW"),) and asia["hk"].filters == (("country", "HK"),)
    assert asia["jp"].languages == ("ja",) and asia["jp"].style is ASIA_NAMES
    assert middle_east["il"].languages == ("he", "ar") and middle_east["il"].style is ASIA_NAMES
    woodpecker = [
        Candidate("Gray-headed Woodpecker", "The Clements Checklist"),
        Candidate("Grey-headed Woodpecker", "IOC World Bird List"),
    ]
    assert choose_names(woodpecker, True, ASIA_NAMES)[0] == "Grey-headed Woodpecker"


def test_the_name_most_sources_agree_on_comes_first():
    """docs/28 step 2: the Catalogue of Life gives the Giant Panda six names, "Bamboo Bear"
    first; most sources say "Giant Panda". The old first name stays searchable."""
    from build_species_packs import ASIA_NAMES

    col = "Catalogue of Life Checklist"
    panda = [
        Candidate("Bamboo Bear", col),
        Candidate("Hong-chun-bao", col),
        Candidate("Great Panda", col),
        Candidate("Panda Bear", col),
        Candidate("White Bear", col),
        Candidate("Giant Panda", col),
        Candidate("Giant Panda", "Mammal Species of the World"),
        Candidate("Giant Panda", "The IUCN Red List of Threatened Species"),
        Candidate("giant panda", "NCBI Taxonomy"),
        Candidate("Great Panda", "Phthiraptera.myspecies.info"),
    ]
    shown, others = choose_names(panda, False, ASIA_NAMES)
    assert shown == "Giant Panda" and "Bamboo Bear" in others and len(others) == 3
    # A name that would drop out of the three kept is put back first
    many = [Candidate("Old Pick", col)] + [
        Candidate(name, source)
        for name in ("Aa", "Bb", "Cc", "Dd")
        for source in (col, "Mammal Species of the World")
    ]
    assert choose_names(many, False, ASIA_NAMES) == ("Aa", ["Old Pick", "Bb", "Cc"])
    # The trusted order still comes first: a lone IOC name beats a popular other one
    heron = [
        Candidate("Gray Heron", "The Clements Checklist"),
        Candidate("Gray Heron", "Catalogue of Life Checklist"),
        Candidate("Grey Heron", "IOC World Bird List"),
    ]
    assert choose_names(heron, True, ASIA_NAMES)[0] == "Grey Heron"


# ---- species counts from a GBIF SQL download (docs/29-pacific-antarctica-plan.md, step 1)
def test_each_region_is_made_of_the_downloads_areas():
    import build_species_packs as b

    def area(region, *filters):
        return b.Area(region, region, filters, "Europe")

    assert b.sql_areas(area("fr", ("country", "FR"))) == ("FR",)
    nsw = area(
        "au-nsw", ("country", "AU"), ("gadmLevel1Gid", "AUS.5_1"), ("gadmLevel1Gid", "AUS.4_1")
    )
    assert b.sql_areas(nsw) == ("AUS.5_1", "AUS.4_1")  # Jervis Bay joins New South Wales
    assert b.sql_areas(area("ru-eu", *b.SPECIAL_FILTERS["ru-eu"])) == ("RU-EU",)
    assert b.sql_areas(area("ru", ("country", "RU"))) == ("RU", "RU-EU")  # all of Russia
    # the query names the same parts, and counts the same kinds of record as before
    assert "'RU-EU'" in b.COUNTS_SQL and "decimallongitude >= 19" in b.COUNTS_SQL
    assert all(f"'{kind}'" in b.COUNTS_SQL for kind in b.COUNTED)


def test_only_openly_licensed_records_are_counted():
    """docs/39, section 1: the query run on a small table standing in for GBIF's."""
    import sqlite3

    import build_species_packs as b

    db = sqlite3.connect(":memory:")
    db.execute(
        "CREATE TABLE occurrence (countrycode, level1gid, decimallongitude, occurrencestatus, "
        "basisofrecord, license, specieskey)"
    )
    link = "http://creativecommons.org/licenses/by{}/4.0/legalcode"
    for licence in (
        *("CC0_1_0", "CC_BY_4_0", link.format("")),  # open: counted
        *("CC_BY_NC_4_0", link.format("-nc"), "UNSPECIFIED", "UNSUPPORTED", None),  # not
    ):
        db.execute(
            "INSERT INTO occurrence VALUES ('FR', NULL, 2, 'DETECTED', 'OBSERVATION', ?, 7)",
            (licence,),
        )
    sql = b.COUNTS_SQL.replace(b.SQL_SPECIES, "specieskey")  # SQLite has no nested columns
    assert db.execute(sql).fetchall() == [("FR", 7, 3)]


def test_a_download_that_counted_every_record_is_refused(monkeypatch):
    """The packs' credit says "CC0 or CC BY 4.0": never on numbers from before docs/39."""
    import build_species_packs as b

    def answer(sql):
        info = {"key": "1", "status": "SUCCEEDED", "totalRecords": 9, "request": {"sql": sql}}
        monkeypatch.setattr(b, "get_json", lambda path, params=None: info)
        return info

    info = answer(b.COUNTS_SQL)
    assert b.counts_download("1") == info
    answer(b.COUNTS_SQL.replace(f" AND {b.SQL_OPEN}", ""))
    with pytest.raises(SystemExit, match="openly licensed"):
        b.counts_download("1")


def test_counts_are_summed_over_a_regions_areas_then_the_few_dropped():
    import build_species_packs as b

    areas = [
        b.Area("ru", "Russia", (("country", "RU"),), "Europe"),
        b.Area("ru-eu", "Western Russia", b.SPECIAL_FILTERS["ru-eu"], "Europe"),
        b.Area("fr", "France", (("country", "FR"),), "Europe"),
    ]
    rows = [
        ("RU-EU", 1, 3),  # 3 + 2: enough for all of Russia, not for the west alone
        ("RU", 1, 2),
        ("RU-EU", 2, 40),
        ("FR", 3, 4),  # too few
        ("FR", 4, 5),
        ("DE", 5, 99),  # no pack asked for
    ]
    assert b.area_counts(rows, areas, 5) == {"ru": {1: 5, 2: 40}, "ru-eu": {2: 40}, "fr": {4: 5}}


def test_a_downloads_table_is_read_from_its_zip(tmp_path):
    import zipfile

    import build_species_packs as b

    path = tmp_path / "0001234-261204120000000.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "0001234-261204120000000.csv",
            "area\tspecieskey\trecords\nFR\t2481174\t1720\n\t5\t9\nUSA.5_1\t5231190\t12\n",
        )
    assert list(b.download_rows(path)) == [("FR", 2481174, 1720), ("USA.5_1", 5231190, 12)]


def test_the_download_is_waited_for_until_gbif_has_made_it(monkeypatch):
    import build_species_packs as b

    answers = iter(["PREPARING", "RUNNING", "RUNNING", "SUCCEEDED"])
    monkeypatch.setattr(
        b,
        "get_json",
        lambda path, params=None: {
            "key": path.split("/")[-1],
            "status": next(answers),
            "totalRecords": 3_500_000,
        },
    )
    monkeypatch.setattr(b.time, "sleep", lambda s: None)
    assert b.wait_for_download("0001234")["status"] == "SUCCEEDED"

    # an empty table means the query matched nothing (as 'PRESENT' did): never build from it
    monkeypatch.setattr(
        b, "get_json", lambda path, params=None: {"status": "SUCCEEDED", "totalRecords": 0}
    )
    with pytest.raises(SystemExit, match="no rows"):
        b.wait_for_download("0001234")

    monkeypatch.setattr(b, "get_json", lambda path, params=None: {"status": "FAILED"})
    with pytest.raises(SystemExit, match="didn't work"):
        b.wait_for_download("0001234")


def test_without_a_gbif_account_or_a_download_the_builder_says_what_it_needs(monkeypatch):
    import build_species_packs as b

    monkeypatch.delenv("GBIF_USER", raising=False)
    monkeypatch.delenv("GBIF_PASSWORD", raising=False)
    with pytest.raises(SystemExit, match="GBIF_USER"):
        b.counts_download(None)


def test_gbif_asking_us_to_slow_down_is_waited_out_not_a_failure(monkeypatch):
    import io
    import urllib.error

    import build_species_packs as b

    answers = [429] * 6 + [200]  # more than the 5 tries a real failure gets
    waits = []

    def urlopen(request, timeout):
        code = answers.pop(0)
        if code == 429:
            headers = {"Retry-After": "2"} if len(answers) == 1 else {}
            raise urllib.error.HTTPError(request.full_url, 429, "Too Many Requests", headers, None)
        return io.BytesIO(b'{"ok": true}')

    monkeypatch.setattr(b.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(b.time, "sleep", waits.append)
    assert b.get_json("occurrence/search") == {"ok": True}
    assert waits == [5, 10, 15, 20, 25, 2]  # longer each time, or as long as GBIF says


def test_the_pacific_and_antarctica_are_cut_by_country_and_named_the_ioc_way():
    """docs/29: one pack per place, by its own country code; IOC bird names, spelt the
    British way; the northern islands are Europe's, but not in 1.6.0's list."""
    import build_species_packs as b
    from build_species_packs import ASIA_NAMES, EUROPE_NAMES, antarctica, in_1_6_0, pacific_islands

    pacific = {a.region: a for a in pacific_islands()}
    south = {a.region: a for a in antarctica()}
    assert (len(pacific), sorted(south)) == (24, ["aq", "hm"])
    assert pacific["fj"].filters == (("country", "FJ"),) and pacific["fj"].languages == ("fj",)
    assert pacific["um"].filters == (("country", "UM"),)
    assert pacific["pf"].languages == ("fr", "ty") and pacific["pf"].style is ASIA_NAMES
    assert south["aq"].filters == (("country", "AQ"),) and south["aq"].style is ASIA_NAMES
    for area in (*pacific.values(), *south.values()):
        assert b.sql_areas(area) == (area.region.upper(),)
    isle_of_man = next(a for a in b.european_countries() if a.region == "im")
    assert isle_of_man.style is EUROPE_NAMES and isle_of_man.languages == ("gv",)
    for code in ("gl", "sj", "ax", "im", "je", "gg", "pm", "fj", "aq"):
        assert not in_1_6_0(code), code
    assert in_1_6_0("fr") and in_1_6_0("fo")
    plover = [
        Candidate("Pacific Golden-Plover", "The Clements Checklist"),
        Candidate("Pacific Golden Plover", "IOC World Bird List"),
    ]
    assert choose_names(plover, True, ASIA_NAMES)[0] == "Pacific Golden Plover"


def test_thicket_shows_the_credits_written_in_the_manifests():
    """The pack list's credits (docs/36, section 7): GBIF's, then the newer names'
    sources, each one Thicket shows. GBIF's isn't the one packs had before docs/39:
    Thicket adds to that one that some of their records are non-commercial."""
    import build_extra_names
    from build_species_packs import CREDITS

    from wildlife.data.repositories.taxa import GBIF_CREDIT
    from wildlife.services.species_packs import read_credits

    written = [*CREDITS, *build_extra_names.CREDITS]
    assert read_credits(written) == tuple(written)
    assert "CC0 or CC BY 4.0" in CREDITS[0] and GBIF_CREDIT not in CREDITS


def test_thicket_accepts_the_addresses_written_in_the_manifests():
    """Thicket offers a pack only if its address is a release file of its GitHub account
    (services/species_packs.RELEASE_FILE, docs/35): every region's, as written here."""
    from wildlife.domain.regions import REGIONS
    from wildlife.services.species_packs import RELEASE_FILE

    for region in REGIONS:
        assert RELEASE_FILE.fullmatch(f"{DOWNLOADS}/packs-2026-12-2/{region}.jsonl.gz"), region
