"""Species names in a region's own languages (docs/31-local-names-plan.md): the
languages' names, and the order names are sorted in."""

from __future__ import annotations

import unicodedata
from functools import lru_cache

from wildlife.domain.regions import REGIONS

# Every language a region lists (domain/regions.py), as Settings › Region › Names shows it
LANGUAGE_NAMES = {
    "af": "Afrikaans",
    "ar": "Arabic",
    "az": "Azerbaijani",
    "be": "Belarusian",
    "bg": "Bulgarian",
    "bi": "Bislama",
    "bn": "Bengali",
    "bs": "Bosnian",
    "ca": "Catalan",
    "ch": "Chamorro",
    "cs": "Czech",
    "da": "Danish",
    "de": "German",
    "dz": "Dzongkha",
    "el": "Greek",
    "es": "Spanish",
    "et": "Estonian",
    "eu": "Basque",
    "fa": "Persian",
    "fi": "Finnish",
    "fj": "Fijian",
    "fo": "Faroese",
    "fr": "French",
    "ga": "Irish",
    "gl": "Galician",
    "gv": "Manx",
    "ha": "Hausa",
    "he": "Hebrew",
    "hi": "Hindi",
    "hr": "Croatian",
    "hu": "Hungarian",
    "hy": "Armenian",
    "id": "Indonesian",
    "is": "Icelandic",
    "it": "Italian",
    "ja": "Japanese",
    "ka": "Georgian",
    "kk": "Kazakh",
    "kl": "Greenlandic",
    "km": "Khmer",
    "ko": "Korean",
    "lb": "Luxembourgish",
    "ln": "Lingala",
    "lo": "Lao",
    "lt": "Lithuanian",
    "lv": "Latvian",
    "mg": "Malagasy",
    "mh": "Marshallese",
    "mi": "Māori",
    "mk": "Macedonian",
    "mn": "Mongolian",
    "ms": "Malay",
    "mt": "Maltese",
    "my": "Burmese",
    "ne": "Nepali",
    "nl": "Dutch",
    "no": "Norwegian",
    "ny": "Chichewa",
    "pl": "Polish",
    "pt": "Portuguese",
    "ro": "Romanian",
    "ru": "Russian",
    "rw": "Kinyarwanda",
    "si": "Sinhala",
    "sk": "Slovak",
    "sl": "Slovenian",
    "sm": "Samoan",
    "so": "Somali",
    "sq": "Albanian",
    "sr": "Serbian",
    "sv": "Swedish",
    "sw": "Swahili",
    "ta": "Tamil",
    "th": "Thai",
    "tl": "Filipino",
    "to": "Tongan",
    "tr": "Turkish",
    "ty": "Tahitian",
    "uk": "Ukrainian",
    "ur": "Urdu",
    "uz": "Uzbek",
    "vi": "Vietnamese",
    "wo": "Wolof",
    "zh": "Chinese",
}
# GBIF's three codes for Norwegian: packs give one name, under "no"
NORWEGIAN = ("no", "nb", "nn")
TRADITIONAL_CHINESE = frozenset({"tw", "hk", "mo"})  # the rest write simplified characters


def language_name(code: str) -> str:
    return LANGUAGE_NAMES.get(code, code)


def name_languages(region: str) -> tuple[str, ...]:
    """The languages a region's pack can name species in, in the region's order:
    Belgium's ('fr', 'nl', 'de'). Norwegian's codes count as one. None for the UK, the
    US and a region this version doesn't know."""
    found = REGIONS.get(region)
    if found is None:
        return ()
    codes = ("no" if code in NORWEGIAN else code for code in found.languages)
    return tuple(dict.fromkeys(codes))


def cjk_script(region: str | None, language: str | None) -> str | None:
    """The Chinese, Japanese or Korean writing on screen, if any, with a region's names
    shown in `language` (None: English, beside the other name in the region's first
    language, as in the profile): "ja", "ko", "zh-Hant" (traditional characters: Taiwan,
    Hong Kong, Macao) or "zh-Hans" (simplified: China, Singapore, Malaysia). None for
    Malaysia's species in Malay, and for a region with none of them."""
    languages = name_languages(region) if region else ()
    code = language or next(iter(languages), None)
    if code in ("ja", "ko"):
        return code
    if code == "zh":
        return "zh-Hant" if region in TRADITIONAL_CHINESE else "zh-Hans"
    return None


# ---- sorting names ---------------------------------------------------------------------
# Swedish and Finnish put å, ä and ö after z, as letters of their own; Danish and
# Norwegian put æ, ø and å there. Each also files its neighbours' letters with them.
# ("{", "|" and "}" are the characters after z.)
_SWEDISH = {"å": "{", "ä": "|", "æ": "|", "ö": "}", "ø": "}"}
_DANISH = {"æ": "{", "ä": "{", "ø": "|", "ö": "|", "å": "}"}
_AFTER_Z = {"sv": _SWEDISH, "fi": _SWEDISH, "da": _DANISH, "no": _DANISH}
# Letters that aren't an accented letter, but are filed as one or two plain ones
_PLAIN = {"œ": "oe", "æ": "ae", "ø": "o", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "ı": "i"}


def _accent(ch: str) -> bool:
    """An accent on a letter (é = e + ´), or the voicing mark on Japanese kana (ガ = カ + ゙)."""
    return "̀" <= ch <= "ͯ" or ch in "゙゚"


@lru_cache(maxsize=65_536)
def sort_key(name: str | None, language: str | None = None) -> str | None:
    """How a name sorts: without capitals or accents, so "Étourneau sansonnet" comes
    with the E's, not after Z ("etourneau sansonnet"). In Swedish, Finnish, Danish and
    Norwegian the letters those languages put after z stay there ("Ängspiplärka" after
    "Zebra"). Other scripts keep their own order (Japanese kana as in a dictionary)."""
    if name is None:
        return None
    after = _AFTER_Z.get(language or "", {})
    text = "".join(
        after.get(ch) or _PLAIN.get(ch, ch) for ch in unicodedata.normalize("NFC", name).casefold()
    )
    return "".join(ch for ch in unicodedata.normalize("NFKD", text) if not _accent(ch))
