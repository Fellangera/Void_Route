from __future__ import annotations

import re
from typing import Optional

COUNTRY_CODES = {
    "us": "us", "usa": "us", "сша": "us", "united states": "us", "america": "us",
    "ru": "ru", "russia": "ru", "россия": "ru", "рф": "ru",
    "fi": "fi", "finland": "fi", "финляндия": "fi",
    "de": "de", "germany": "de", "германия": "de",
    "nl": "nl", "netherlands": "nl", "нидерланды": "nl",
    "fr": "fr", "france": "fr", "франция": "fr",
    "gb": "gb", "uk": "gb", "england": "gb", "великобритания": "gb",
    "jp": "jp", "japan": "jp", "япония": "jp",
    "sg": "sg", "singapore": "sg", "сингапур": "sg",
    "hk": "hk", "hong kong": "hk", "гонконг": "hk",
    "au": "au", "australia": "au", "австралия": "au",
    "ca": "ca", "canada": "ca", "канада": "ca",
    "se": "se", "sweden": "se", "швеция": "se",
    "no": "no", "norway": "no", "норвегия": "no",
    "ch": "ch", "switzerland": "ch", "швейцария": "ch",
    "at": "at", "austria": "at", "австрия": "at",
    "pl": "pl", "poland": "pl", "польша": "pl",
    "cz": "cz", "czech": "cz", "чехия": "cz",
    "tr": "tr", "turkey": "tr", "турция": "tr",
    "ua": "ua", "ukraine": "ua", "украина": "ua",
    "kz": "kz", "kazakhstan": "kz", "казахстан": "kz",
    "lt": "lt", "lithuania": "lt", "литва": "lt",
    "lv": "lv", "latvia": "lv", "латвия": "lv",
    "ee": "ee", "estonia": "ee", "эстония": "ee",
    "it": "it", "italy": "it", "италия": "it",
    "es": "es", "spain": "es", "испания": "es",
    "pt": "pt", "portugal": "pt", "португалия": "pt",
    "ro": "ro", "romania": "ro", "румыния": "ro",
    "bg": "bg", "bulgaria": "bg", "болгария": "bg",
    "rs": "rs", "serbia": "rs", "сербия": "rs",
    "kr": "kr", "korea": "kr", "южная корея": "kr",
    "cn": "cn", "china": "cn", "китай": "cn",
    "in": "in", "india": "in", "индия": "in",
    "br": "br", "brazil": "br", "бразилия": "br",
    "mx": "mx", "mexico": "mx", "мексика": "mx",
    "ar": "ar", "argentina": "ar", "аргентина": "ar",
    "ae": "ae", "uae": "ae", "dubai": "ae", "дубай": "ae",
    "il": "il", "israel": "il", "израиль": "il",
    "md": "md", "moldova": "md", "молдова": "md",
    "am": "am", "armenia": "am", "армения": "am",
    "ge": "ge", "georgia": "ge", "грузия": "ge",
    "az": "az", "azerbaijan": "az", "азербайджан": "az",
    "by": "by", "belarus": "by", "беларусь": "by",
    "uz": "uz", "uzbekistan": "uz", "узбекистан": "uz",
    "th": "th", "thailand": "th", "таиланд": "th",
    "vn": "vn", "vietnam": "vn", "вьетнам": "vn",
    "id": "id", "indonesia": "id", "индонезия": "id",
    "my": "my", "malaysia": "my", "малайзия": "my",
    "za": "za", "south africa": "za", "южная африка": "za",
    "ng": "ng", "nigeria": "ng", "нигерия": "ng",
    "eg": "eg", "egypt": "eg", "египет": "eg",
    "sk": "sk", "slovakia": "sk", "словакия": "sk",
    "hu": "hu", "hungary": "hu", "венгрия": "hu",
    "hr": "hr", "croatia": "hr", "хорватия": "hr",
    "si": "si", "slovenia": "si", "словения": "si",
    "ba": "ba", "bosnia": "ba", "босния": "ba",
    "mk": "mk", "macedonia": "mk", "македония": "mk",
    "al": "al", "albania": "al", "албания": "al",
    "is": "is", "iceland": "is", "исландия": "is",
    "ie": "ie", "ireland": "ie", "ирландия": "ie",
    "dk": "dk", "denmark": "dk", "дания": "dk",
    "be": "be", "belgium": "be", "бельгия": "be",
    "lu": "lu", "luxembourg": "lu", "люксембург": "lu",
    "nz": "nz", "new zealand": "nz", "новая зеландия": "nz",
    "ph": "ph", "philippines": "ph", "филиппины": "ph",
    "tw": "tw", "taiwan": "tw", "тайвань": "tw",
    "xk": "xk", "kosovo": "xk", "косово": "xk",
    "ps": "ps", "palestine": "ps", "палестина": "ps",
    "pk": "pk", "pakistan": "pk", "пакистан": "pk",
    "bd": "bd", "bangladesh": "bd", "бангладеш": "bd",
    "lk": "lk", "sri lanka": "lk", "шри-ланка": "lk",
    "np": "np", "nepal": "np", "непал": "np",
    "mm": "mm", "myanmar": "mm", "мьянма": "mm",
    "kh": "kh", "cambodia": "kh", "камбоджа": "kh",
    "ir": "ir", "iran": "ir", "иран": "ir",
    "iq": "iq", "iraq": "iq", "ирак": "iq",
    "sa": "sa", "saudi arabia": "sa", "саудовская аравия": "sa",
    "jo": "jo", "jordan": "jo", "иордания": "jo",
    "lb": "lb", "lebanon": "lb", "ливан": "lb",
    "cy": "cy", "cyprus": "cy", "кипр": "cy",
    "mt": "mt", "malta": "mt", "мальта": "mt",
    "cl": "cl", "chile": "cl", "чили": "cl",
    "co": "co", "colombia": "co", "колумбия": "co",
    "pe": "pe", "peru": "pe", "перу": "pe",
    "ve": "ve", "venezuela": "ve", "венесуэла": "ve",
}


SPECIAL_KINDS = {
    "auto": (
        "автовыбор", "автоматический выбор", "автоматически", "auto select",
        "auto-select", "autoselect", "best server", "best ping", "smart",
        "автоподбор", "оптимальный",
    ),
    "whitelist": (
        "whitelist", "white list", "белый список", "белых список", "вайтлист",
    ),
}


def detect_special_kind(remark: str) -> Optional[str]:
    if not remark:
        return None
    low = remark.lower()
    for kind, keywords in SPECIAL_KINDS.items():
        if any(kw in low for kw in keywords):
            return kind
    return None


def extract_country_code(remark: str) -> str:
    if not remark:
        return "un"

    spaced = re.sub(r"(?<=[a-zа-я])(?=[A-ZА-Я])", " ", remark)
    low = spaced.lower()

    norm = re.sub(r"[-_|.,/\\]+", " ", low)
    for token in norm.split():
        if token in COUNTRY_CODES:
            return COUNTRY_CODES[token]

    for key, code in COUNTRY_CODES.items():
        if " " in key and key in low:
            return code

    long_keys = sorted(
        (k for k in COUNTRY_CODES if len(k) >= 4 and " " not in k),
        key=len, reverse=True,
    )
    for key in long_keys:
        if key in low:
            return COUNTRY_CODES[key]

    short_keys = sorted(
        (k for k in COUNTRY_CODES if len(k) < 4),
        key=len, reverse=True,
    )
    for key in short_keys:
        pattern = rf"(?<![a-zа-я]){re.escape(key)}(?![a-zа-я])"
        if re.search(pattern, low):
            return COUNTRY_CODES[key]

    return "un"


def clean_remark(remark: str, code: str = "") -> str:
    original = remark.strip()
    if not original:
        return original

    resolved = code or extract_country_code(original)
    if resolved and resolved != "un":
        low = original.lower()
        aliases = sorted(
            (k for k, v in COUNTRY_CODES.items() if v == resolved and len(k) <= 3),
            key=len, reverse=True,
        )
        for alias in aliases:
            if low.startswith(alias):
                next_char = original[len(alias):len(alias) + 1]
                if next_char.isalpha() and next_char.islower():
                    continue
                rest = original[len(alias):]
                rest = re.sub(r'^[\s\-_|]+\d{1,3}(?=[\s\-_|]|$)', '', rest)
                rest = rest.strip(' \t-_|')
                if rest:
                    return rest
                break

    cleaned = re.sub(r'^[A-Z]{2}[\w\-]*\s+', '', original)
    cleaned = re.sub(r'^[🇦-🇿]{2}\s*', '', cleaned)
    return cleaned.strip() or original


def ru_plural(n: int, one: str, few: str, many: str) -> str:
    n_abs = abs(n) % 100
    n1 = n_abs % 10
    if 11 <= n_abs <= 14:
        return many
    if n1 == 1:
        return one
    if 2 <= n1 <= 4:
        return few
    return many
