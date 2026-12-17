"""Names from newer sources for the species packs (scripts/build_extra_names.py, docs/36),
on made-up data: no internet, and none of the real files."""

import email.message
import gzip
import json
import sys
import urllib.error
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import build_extra_names as x
from build_species_packs import FAMILY_LIST, Candidate, read_extra_names

IOC = "Multilingual IOC World Bird List, v15.2"


def test_names_are_tidied_and_those_no_font_shows_left_out():
    assert x.clean("  Verdier   d’Europe ") == "Verdier d'Europe"
    assert x.clean("\ufeffTitirijí roig") == "Titirijí roig"  # a byte-order mark
    assert x.clean("Kapkorallen\u00adschlange") == "Kapkorallenschlange"  # a soft hyphen
    assert x.clean("苏里南石\ue321鲶") is None  # a private character: a box on screen
    assert x.clean("জাবা দ্বীম\u09a9য") is None  # no character at all: garbled
    assert x.clean("طاووسک سینه\u200cسفید") == "طاووسک سینه\u200cسفید"  # Persian spelling
    assert x.clean("   ") is None


def test_the_ioc_lists_columns_become_the_regions_languages():
    header = [
        *("seq", "Order", "Family", "IOC_15.2", "English", "French", "Chinese"),
        *("Chinese (Traditional)", "Portuguese (Lusophone)", "Portuguese (Portuguese)"),
        *("Esperanto", "French (Gaudin)", "Norwegian"),
    ]
    rows = [
        header,
        [
            *("1", "PASSERIFORMES", "Fringillidae", "Chloris  chloris", "European Greenfinch"),
            *("Verdier d’Europe", "欧金翅雀", "歐金翅雀", "verdilhão", "verdilhão-comum"),
            *("Verdzaso", "Verdier", "Grønnfink"),
        ],
        ["2", "", "", "Ardea intermedia", "Medium Egret", "", "中白鹭", "藍嘴黑頂鷺"],
        ["3", "", "", "", "a row with no species"],
    ]
    version, names = x.ioc_names(rows)
    assert version == "15.2"
    assert names["Chloris chloris"] == {
        "fr": ["Verdier d'Europe"],  # the apostrophe people type, so search finds it
        "zh": ["欧金翅雀"],
        "zh-Hant": ["歐金翅雀"],  # its traditional Chinese, for Taiwan, Hong Kong and Macao
        "pt": ["verdilhão"],
        "pt-PT": ["verdilhão-comum"],  # Portugal's
        "no": ["Grønnfink"],
    }  # no English, Esperanto or second French list
    # a cell known to be wrong (Capped Heron's name) is left out, the rest kept
    assert names["Ardea intermedia"] == {"zh": ["中白鹭"]}
    assert len(names) == 2


def test_the_ioc_lists_citation_has_its_year_and_doi():
    sources = [
        ["Multilingual IOC 15.2 World Bird List"],
        ["Gill F, D Donsker & P Rasmussen  (Eds). 2026. IOC World Bird List (v15.2). doi : ..."],
    ]
    assert x.ioc_citation(sources, "15.2") == (
        "Gill F, D Donsker & P Rasmussen (Eds). 2026. IOC World Bird List (v15.2), "
        "multilingual version, https://doi.org/10.14344/IOC.ML.15.2, CC BY 3.0"
    )
    assert x.ioc_citation([], "16.1").startswith("Gill F, D Donsker & P Rasmussen (Eds). IOC")


def test_a_spreadsheet_is_read_with_the_standard_library(tmp_path):
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    path = tmp_path / "list.xlsx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "xl/sharedStrings.xml",
            f"<sst {ns}><si><t>seq</t></si><si><r><t>Ru</t></r><r><t>ch</t></r></si></sst>",
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            f"<worksheet {ns}><sheetData>"
            '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c>'
            '<c r="D1" t="inlineStr"><is><t>inline</t></is></c></row>'
            '<row r="2"><c r="B2"><v>42</v></c><c r="C2" t="s"/></row>'
            "</sheetData></worksheet>",
        )
    # shared text (even in pieces), text in the cell, numbers, gaps and empty cells
    assert list(x.xlsx_rows(path)) == [["seq", "Ruch", "", "inline"], ["", "42", ""]]


def a_backbone() -> x.Backbone:
    return x.Backbone(
        kingdom={1: "Animalia", 2: "Animalia", 3: "Animalia", 4: "Plantae", 5: ""},
        canonical={1: "Erithacus rubecula"},
        by_name={"erithacus rubecula": {1}, "pica pica": {3, 4}, "bubulcus ibis": {2}},
        by_synonym={
            "motacilla rubecula": {1},
            "merula vulgaris": {2, 3},
            "bubulcus coromandus": {2},
        },
    )


def test_a_name_is_matched_to_one_species_never_a_guess_between_two():
    backbone = a_backbone()
    assert backbone.match("Erithacus rubecula", "Animalia") == 1
    assert backbone.match("erithacus RUBECULA") == 1  # capitals don't matter
    assert backbone.match("Erithacus rubecula", "Plantae") is None  # another kingdom
    assert backbone.match("Pica pica", "Animalia") == 3  # the kingdom tells them apart
    assert backbone.match("Pica pica") is None  # ... else it's a guess
    assert backbone.match("Motacilla rubecula", "Animalia") == 1  # an older name
    assert backbone.match("Merula vulgaris", "Animalia") is None  # older name of two
    assert backbone.match("Nobody knows", "Animalia") is None


def test_a_species_the_ioc_list_has_split_gets_none_of_its_names():
    names = {
        "Bubulcus ibis": {"zh": ["西牛背鹭"]},
        "Bubulcus coromandus": {"zh": ["牛背鹭"]},  # GBIF's Bubulcus ibis, too
        "Erithacus rubecula": {"ja": ["ヨーロッパコマドリ"], "de": ["Rotkehlchen"]},
        "Nowhere known": {"ja": ["ナシ"]},
    }
    assert x.match_ioc(names, a_backbone(), IOC) == {
        1: [("ja", "ヨーロッパコマドリ", IOC), ("de", "Rotkehlchen", IOC)]
    }


def test_the_backbone_is_read_for_the_names_and_species_asked_about(tmp_path):
    path = tmp_path / "backbone.zip"
    columns = "taxonID\tacceptedNameUsageID\ttaxonomicStatus\ttaxonRank\tcanonicalName\tkingdom"
    taxa = [
        "1\t\taccepted\tspecies\tErithacus rubecula\tAnimalia",
        "2\t\taccepted\tspecies\tTurdus merula\tAnimalia",
        "20\t\taccepted\tgenus\tTurdus\tAnimalia",
        "3\t\taccepted\tspecies\tPica pica\tAnimalia",
        "4\t\taccepted\tspecies\tPica pica\tPlantae",
        "5\t1\tsynonym\tspecies\tMotacilla rubecula\tAnimalia",
        "6\t20\tsynonym\tspecies\tTurdus vulgaris\tAnimalia",  # an older name of a genus
        "7\t2\tsynonym\tspecies\tMerula vulgaris\tAnimalia",
        "8\t3\thomotypic synonym\tspecies\tMerula vulgaris\tAnimalia",
    ]
    vernacular = [
        "taxonID\tvernacularName\tlanguage\tsource",
        "1\tRobin\ten\tA bird list",
        "1\tRotkehlchen\tde\tA bird list",
        "3\tMagpie\ten\tA bird list",
        # A list named after a family: English, French, German, Spanish, then other names,
        # some of them local ones
        "2\tBlackbird\ten\tTurdidae",
        "2\tMerle noir\ten\tTurdidae",
        "2\tAmsel\ten\tTurdidae",
        "2\tMirlo común\ten\tTurdidae",
        "2\tMerel\ten\tTurdidae",
    ]
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Taxon.tsv", "\n".join([columns, *taxa]) + "\n")
        z.writestr("VernacularName.tsv", "\n".join(vernacular) + "\n")
    asked = {
        "erithacus rubecula",
        "pica pica",
        "motacilla rubecula",
        "turdus vulgaris",
        "merula vulgaris",
    }
    backbone = x.read_backbone(path, asked, keys={2})
    assert backbone.kingdom == {1: "Animalia", 2: "Animalia", 3: "Animalia", 4: "Plantae"}
    assert backbone.canonical == {
        1: "Erithacus rubecula",
        2: "Turdus merula",
        3: "Pica pica",
        4: "Pica pica",
    }
    assert backbone.by_name == {"erithacus rubecula": {1}, "pica pica": {3, 4}}
    assert backbone.by_synonym == {"motacilla rubecula": {1}, "merula vulgaris": {2, 3}}
    # None of such a list's names count as English here: "Amsel" and "Merel" are titles
    # to keep (docs/36, section 13). Which lists they are is the pack builder's to say.
    assert x.english_names(path, {1, 2}) == {1: ["Robin"]}
    assert x.FAMILY_LIST.pattern == FAMILY_LIST.pattern


def a_catalogue(tmp_path) -> Path:
    path = tmp_path / "col.zip"
    vernacular = [
        "col:taxonID\tcol:sourceID\tcol:name\tcol:transliteration\tcol:language\tcol:preferred",
        "T1\t1005\tRotkehlchen\t\tdeu\t",
        "T1\t\t欧亚鸲\t\tcmn\t",  # Mandarin: Chinese
        "T1\t1005\tRobin\t\teng\t",  # not a region's language
        "T2\t1005\tKos\t\tpol\t",
        "T3\t7\tHausrotschwanz\t\tdeu\t",
        "T4\t7\tUnterart\t\tdeu\t",
        "T5\t7\tZweifel\t\tdeu\t",
    ]
    usages = [
        "col:ID\tcol:alternativeID\tcol:sourceID\tcol:parentID\tcol:status\tcol:scientificName\tcol:rank\tcol:kingdom",
        "T1\t\t\t\taccepted\tErithacus rubecula\tspecies\tAnimalia",
        "T2\t\t\t\tprovisionally accepted\tTurdus merula\tspecies\tAnimalia",
        "T3\t\t\t\taccepted\tPhoenicurus novus\tspecies\tAnimalia",  # unknown to the Backbone
        "S3\t\t\tT3\tsynonym\tPhoenicurus ochruros\tspecies\tAnimalia",  # ... but this it knows
        "T4\t\t\t\taccepted\tErithacus rubecula melophilus\tsubspecies\tAnimalia",
        "T5\t\t\t\taccepted\tDubius dubius\tspecies\tAnimalia",
        "S5\t\t\tT5\tsynonym\tErithacus rubecula\tspecies\tAnimalia",  # older names of two
        "S6\t\t\tT5\tsynonym\tTurdus merula\tspecies\tAnimalia",
        "S7\t\t\tT1\tambiguous synonym\tTurdus merula\tspecies\tAnimalia",
    ]
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "metadata.yaml", "---\nkey: 317037\ndoi: 10.48580/test\nversion: 2026-11-20 XR\n"
        )
        z.writestr("VernacularName.tsv", "\n".join(vernacular) + "\n")
        z.writestr("NameUsage.tsv", "\n".join(usages) + "\n")
    return path


def test_catalogue_of_life_names_are_matched_by_name_or_an_older_name(tmp_path):
    col = x.col_names(a_catalogue(tmp_path), {"de", "pl", "zh", "nb"})
    assert (
        col.citation
        == "Catalogue of Life (2026-11-20 XR), https://doi.org/10.48580/test, CC BY 4.0"
    )
    assert set(col.species) == {"T1", "T2", "T3", "T5"}  # species only, with names
    backbone = x.Backbone(
        kingdom={1: "Animalia", 2: "Animalia", 3: "Animalia"},
        by_name={"erithacus rubecula": {1}, "turdus merula": {2}, "phoenicurus ochruros": {3}},
    )
    assert x.match_col(col, backbone) == {
        1: [
            ("de", "Rotkehlchen", "Catalogue of Life: 1005"),
            ("zh", "欧亚鸲", "Catalogue of Life"),
        ],
        2: [("pl", "Kos", "Catalogue of Life: 1005")],
        3: [("de", "Hausrotschwanz", "Catalogue of Life: 7")],
    }  # not T5's: its older names are two species' names


def test_wikidatas_answers_are_read_in_the_regions_languages(tmp_path):
    path = tmp_path / "common-names.tsv"
    path.write_text(
        "?g\t?name\n"
        '"4238"\t"Langkäfer"@de\n'
        '"4238"\t"Long beetle"@en\n'
        '"17"\t"欧亚鸲"@zh-hans\n'
        '"17"\t"Crvendać"@sr-el\n'
        '"18"\t"Argentinosaurus ("Argentina lizard")"@de\n'
        '"x"\t"Kein Schlüssel"@de\n'
        '"19"\t"Verdier d’Europe"@fr\n',
        encoding="utf-8",
    )
    assert list(x.read_wikidata(path, {"de", "zh", "sr", "fr"})) == [
        (4238, "de", "Langkäfer"),
        (17, "zh", "欧亚鸲"),  # Chinese's variants are Chinese
        (17, "sr", "Crvendać"),  # Serbian in Latin letters
        (18, "de", 'Argentinosaurus ("Argentina lizard")'),
        (19, "fr", "Verdier d'Europe"),
    ]


def test_wikidata_is_asked_every_languages_titles():
    queries = x.wikidata_queries(["sr", "zh", "de"])
    assert list(queries) == ["common-names", "labels-de", "labels-sr", "labels-zh"]
    assert 'IN ("de")' in queries["labels-de"]
    assert '"sr-el"' in queries["labels-sr"] and '"zh-hant"' in queries["labels-zh"]
    assert all(
        "FILTER(STR(?label) != STR(?s))" in q
        for name, q in queries.items()
        if name != "common-names"
    )


def test_wikidata_is_asked_one_query_at_a_time_waiting_when_told(tmp_path, monkeypatch):
    (tmp_path / "common-names.tsv").write_text("?g\t?name\n", encoding="utf-8")  # already here
    asked, slept = [], []

    class Answer:
        def __init__(self, body: bytes):
            self.body = body

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, n):
            body, self.body = self.body, b""
            return body

    def urlopen(request, timeout):
        asked.append((request.full_url, dict(request.header_items())))
        if "%22aa%22" in request.full_url and len(asked) == 1:
            headers = email.message.Message()
            headers["Retry-After"] = "7"
            raise urllib.error.HTTPError(request.full_url, 429, "Too Many Requests", headers, None)
        if "%22bb%22" in request.full_url:
            raise urllib.error.URLError("no network")
        return Answer(b"?g\t?label\n")

    monkeypatch.setattr(x.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(x.time, "sleep", slept.append)
    assert x.fetch_wikidata(tmp_path, ["aa", "bb"], attempts=2) == ["labels-bb"]
    # waited as asked, paused before the next query, and gave up on one that kept failing
    assert slept == [7, x.QUERY_PAUSE, 60]
    assert (tmp_path / "labels-aa.tsv").read_text(encoding="utf-8") == "?g\t?label\n"
    assert not (tmp_path / "labels-bb.tsv").exists() and not list(tmp_path.glob("*.part"))
    assert len(asked) == 4  # common names weren't asked again
    headers = asked[0][1]
    assert headers["User-agent"] == x.AGENT and headers["Accept"] == "text/tab-separated-values"


def test_a_title_that_only_spells_out_a_latin_name_is_left_out():
    spelt_out = [
        ("हिमेंटोपस हिमेंटोपस", "Himantopus himantopus", []),  # Hindi: the scientific name
        ("लिटिल कॉर्मोरेंट", "Microcarbo niger", ["Little Cormorant"]),  # ... the English
        ("Σολανόν το ελαιαγνόφυλλον", "Solanum elaeagnifolium", []),  # Greek
        ("ヘテロシグマ・アカシオ", "Heterosigma akashiwo", []),  # Japanese
        ("클로스트리디움 페르프링겐스", "Clostridium perfringens", []),  # Korean
        ("Ematurga atomaria", "Ematurga atomaria", []),  # Italian: the scientific name again
        ("Phyllitis scolopendrium", "Asplenium scolopendrium", []),  # ... or an older one
        ("Little cormorant", "Microcarbo niger", ["Little Cormorant"]),  # Swahili: the English
    ]
    for name, scientific, english in spelt_out:
        assert x.spells_out(name, scientific, english), name
    names = [
        ("मैना", "Acridotheres tristis", ["Common Myna"]),
        ("Δασοψάλτης", "Phylloscopus sibilatrix", ["Wood Warbler"]),
        ("サザンカ", "Camellia sasanqua", []),  # short: often where the Latin came from
        ("Dąb szypułkowy", "Quercus robur", ["English Oak"]),
        ("Weißstorch", "Ciconia ciconia", ["White Stork"]),  # sounds like English, but isn't
        ("Rotkehlchen", "Erithacus rubecula", ["Robin"]),
        ("白頭翁", "Pycnonotus sinensis", ["Light-vented Bulbul"]),  # characters: no sounds
    ]
    for name, scientific, english in names:
        assert not x.spells_out(name, scientific, english), name
    assert x.latin_skeleton("Weißstorch") == "vstrk"  # ß is s, w sounds v


def test_wikipedia_titles_are_kept_unless_spelt_out():
    backbone = x.Backbone(
        kingdom={1: "Animalia", 2: "Plantae"}, canonical={1: "Himantopus himantopus"}
    )
    titles = [
        (1, "hi", "हिमेंटोपस हिमेंटोपस"),
        (1, "ja", "セイタカシギ"),
        (2, "ja", "サザンカ"),
        (9, "ja", "ナニカ"),  # not a species
    ]
    kept, left_out = x.wikipedia_titles(titles, backbone, {1: ["Black-winged Stilt"]})
    assert kept == {1: [("ja", "セイタカシギ", "Wikipedia")], 2: [("ja", "サザンカ", "Wikipedia")]}
    assert left_out == {"hi": 1}


def test_the_names_file_is_the_same_for_the_same_names_and_the_builder_reads_it(tmp_path):
    ioc = {5: [("de", "Brachvogel", IOC), ("zh-Hant", "白腰杓鷸", IOC)]}
    col = {
        5: [
            ("fr", "Courlis cendré", "Catalogue of Life: 2"),
            ("de", "Großer Brachvogel", "Catalogue of Life: 1"),
        ],
        6: [("ja", "ダイシャクシギ", "Catalogue of Life: 1")],
    }
    wikidata = {
        5: [("de", "Großer Brachvogel", "Wikidata"), ("de", "Großer Brachvogel", "Wikidata")]
    }
    titles = {5: [("de", "Großer Brachvogel", "Wikipedia")]}
    about = {"citation": "Names in more languages: A; B.", "credits": ["A, CC0", "B, CC0"]}
    one, two = tmp_path / "one.jsonl.gz", tmp_path / "two.jsonl.gz"
    assert x.write_names(one, about, titles, wikidata, col, ioc) == x.write_names(
        two, about, ioc, col, wikidata, titles
    )
    assert one.read_bytes() == two.read_bytes()
    lines = [json.loads(line) for line in gzip.decompress(one.read_bytes()).splitlines()]
    assert lines[0] == {"about": about}
    assert lines[1] == {
        "k": 5,
        "n": [  # the IOC list's first, then Catalogue of Life's, Wikidata's, Wikipedia's
            ["de", "Brachvogel", IOC],
            ["zh-Hant", "白腰杓鷸", IOC],
            ["de", "Großer Brachvogel", "Catalogue of Life: 1"],
            ["fr", "Courlis cendré", "Catalogue of Life: 2"],
            ["de", "Großer Brachvogel", "Wikidata"],  # once
            ["de", "Großer Brachvogel", "Wikipedia"],
        ],
    }
    read, extra = read_extra_names(one, wanted={5}, languages={"de", "zh"})
    assert read == about  # the citation, and the credits Thicket shows
    assert set(extra) == {5}  # only the species wanted
    assert extra[5].ioc == {
        "de": [Candidate("Brachvogel", IOC)],
        "zh-Hant": [Candidate("白腰杓鷸", IOC)],
    }
    assert extra[5].more == {
        "de": [
            Candidate("Großer Brachvogel", "Catalogue of Life: 1"),
            Candidate("Großer Brachvogel", "Wikidata"),
        ]
    }  # no French: not one of the languages
    assert extra[5].titles == {"de": [Candidate("Großer Brachvogel", "Wikipedia")]}


@pytest.mark.parametrize("language", ["sr", "zh", "pt", "no", "nb", "nn", "ja", "sw", "hi"])
def test_every_language_the_names_are_for_is_a_regions(language):
    assert language in x.region_languages()
    assert "en" not in x.region_languages()
