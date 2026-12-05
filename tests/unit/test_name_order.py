"""Species names in a region's languages (docs/31-local-names-plan.md): the languages'
names, and the order names sort in."""

from wildlife.domain.names import (
    LANGUAGE_NAMES,
    cjk_script,
    language_name,
    name_languages,
    sort_key,
)
from wildlife.domain.regions import REGIONS


def ordered(names, language=None):
    return sorted(names, key=lambda n: sort_key(n, language))


def test_names_sort_without_capitals_or_accents():
    names = ["Zygène", "étourneau sansonnet", "Écureuil roux", "Effraie des clochers", "Alouette"]
    assert ordered(names) == [
        "Alouette",
        "Écureuil roux",
        "Effraie des clochers",
        "étourneau sansonnet",
        "Zygène",
    ]
    assert sort_key("Œdicnème criard") == "oedicneme criard"
    assert sort_key("Großer Brachvogel") == "grosser brachvogel"
    assert sort_key("Mésange à longue queue") == sort_key("mesange a longue queue")
    assert sort_key("Bażant") == "bazant" and sort_key("Łabędź niemy") == "labedz niemy"
    assert sort_key(None) is None


def test_nordic_languages_keep_their_letters_after_z():
    swedish = ["Ängspiplärka", "Zebrafink", "Ådrig", "Öronvärnfågel", "Alfågel"]
    assert ordered(swedish, "sv") == [
        "Alfågel",
        "Zebrafink",
        "Ådrig",
        "Ängspiplärka",
        "Öronvärnfågel",
    ]
    danish = ["Ågerhøne", "Ørn", "Ænder", "Zebra"]
    assert ordered(danish, "da") == ["Zebra", "Ænder", "Ørn", "Ågerhøne"]
    assert ordered(danish, "no") == ordered(danish, "da")
    # German puts them with their letters
    assert ordered(["Zwergtaucher", "Äskulapnatter", "Amsel"], "de") == [
        "Amsel",
        "Äskulapnatter",
        "Zwergtaucher",
    ]


def test_other_scripts_keep_their_order():
    # Japanese voiced kana with their unvoiced letter, as in a dictionary
    assert sort_key("ガン") == sort_key("カン")
    assert ordered(["ヨーロッパコマドリ", "アオサギ", "カワセミ"], "ja") == [
        "アオサギ",
        "カワセミ",
        "ヨーロッパコマドリ",
    ]
    assert sort_key("原鸽", "zh") == "原鸽"
    assert sort_key("Сорока", "ru") == "сорока"


def test_every_regions_languages_have_names():
    for region in REGIONS.values():
        for code in name_languages(region.code):
            assert code in LANGUAGE_NAMES, (region.code, code)
    assert name_languages("be") == ("fr", "nl", "de")
    assert name_languages("no") == ("no",)  # Norwegian's three codes as one
    assert name_languages("uk") == () and name_languages("us-ca") == ()
    assert name_languages("xx-new") == ()  # a region this version doesn't know
    assert language_name("fr") == "French" and language_name("mi") == "Māori"


def test_the_chinese_japanese_or_korean_on_screen():
    assert cjk_script("jp", "ja") == "ja" and cjk_script("kr", "ko") == "ko"
    assert cjk_script("cn", "zh") == "zh-Hans" and cjk_script("sg", "zh") == "zh-Hans"
    for region in ("tw", "hk", "mo"):
        assert cjk_script(region, "zh") == "zh-Hant"  # traditional characters
    # English names shown: the other name beside them is in the region's first language
    assert cjk_script("jp", None) == "ja" and cjk_script("mo", None) == "zh-Hant"
    assert cjk_script("my", None) is None  # Malay first
    assert cjk_script("my", "ms") is None and cjk_script("mo", "pt") is None
    assert cjk_script("fr", "fr") is None and cjk_script("uk", None) is None
    assert cjk_script(None, None) is None and cjk_script("xx-new", None) is None
