"""Arabic text normalization and the author/publisher identity keys.

Three jobs, in order of ambition:

1. :func:`normalize_arabic` - one spelling for Arabic text: unify alef forms,
   ta marbuta -> ha, alef maqsura -> ya, drop tashkeel and tatweel, convert
   Arabic-Indic digits to ASCII.
2. :func:`normalize_title` / :func:`normalize_publisher` - dedupe keys for
   titles and imprints ("دار الشروق" == "Dar El-Shorouk").
3. :func:`normalize_author` - one key for one person across spellings and
   scripts: "نجيب محفوظ", "نجيب محفوظ." and "Naguib Mahfouz" all collapse to
   the same key.

The author key is a consonant skeleton: Arabic names are transliterated to
loose Latin, then both sides drop vowels and fold consonants that Arabic
spelling systems render differently (ج/گ as j or g, ق as q or k, ط as t,
ذ/ظ as z ...). That is deliberately fuzzy - it is a dedupe key, not a
display name - so keep the original string for anything a human reads.
"""

from __future__ import annotations

import re
import unicodedata

__all__ = [
    "normalize_arabic",
    "normalize_title",
    "normalize_publisher",
    "normalize_author",
    "transliterate_arabic",
    "has_arabic",
]

_TASHKEEL = re.compile(
    "[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u08d3-\u08e1\u08e3-\u08ff\ufb51]"
)
_TATWEEL = re.compile("\u0640+")
_DIGITS = str.maketrans(
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
    "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9",
    "01234567890123456789",
)
_ALEF = re.compile("[\u0622\u0623\u0625\u0671\u0672\u0673]")
_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)
_SPACES = re.compile(r"\s+")
_LATIN_MARKS = re.compile("[\u0300-\u036f]")

_ARABIC_RANGE = re.compile("[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]")


def has_arabic(text: str) -> bool:
    """True when ``text`` contains at least one Arabic-script letter."""
    return bool(_ARABIC_RANGE.search(text or ""))


def normalize_arabic(
    text: str,
    *,
    unify_alef: bool = True,
    ta_marbuta_to_ha: bool = True,
    alef_maqsura_to_ya: bool = True,
    strip_tashkeel: bool = True,
    strip_tatweel: bool = True,
    arabic_digits_to_ascii: bool = True,
    collapse_whitespace: bool = True,
) -> str:
    """Normalize Arabic text to a single canonical spelling.

    >>> normalize_arabic("أَحْمَد  شَوْقِي")
    'احمد شوقي'
    >>> normalize_arabic("مدرسة")
    'مدرسه'
    >>> normalize_arabic("مصطفى")
    'مصطفي'
    >>> normalize_arabic("\u0661\u0662\u0663")
    '123'
    """
    if not text:
        return ""
    out = unicodedata.normalize("NFKC", str(text))
    if strip_tatweel:
        out = _TATWEEL.sub("", out)
    if strip_tashkeel:
        out = _TASHKEEL.sub("", out)
    if unify_alef:
        out = _ALEF.sub("\u0627", out)  # أ إ آ ٱ -> ا
    if alef_maqsura_to_ya:
        out = out.replace("\u0649", "\u064a")  # ى -> ي
    if ta_marbuta_to_ha:
        out = out.replace("\u0629", "\u0647")  # ة -> ه
    if arabic_digits_to_ascii:
        out = out.translate(_DIGITS)
    if collapse_whitespace:
        out = _SPACES.sub(" ", out).strip()
    return out


# --- identity keys -----------------------------------------------------------

_HONORIFICS_AR = (
    "الدكتور",
    "الدكتورة",
    "الأستاذ",
    "الاستاذ",
    "الأستاذة",
    "المهندس",
    "الشيخ",
    "د",
    "أ",
    "ا",
    "م",
)
_HONORIFICS_EN = (
    "dr",
    "dr.",
    "prof",
    "prof.",
    "professor",
    "mr",
    "mr.",
    "mrs",
    "ms",
    "by",
    "author",
    "edited",
    "editor",
    "translator",
    "translated",
)
# Words that describe the role of an imprint rather than identify it.
_PUBLISHER_STOPWORDS = {
    # Arabic
    "دار",
    "الدار",
    "مؤسسه",
    "مؤسسة",
    "شركه",
    "شركة",
    "هيئه",
    "هيئة",
    "الهيئه",
    "الهيئة",
    "مطبوعات",
    "منشورات",
    "نشر",
    "للنشر",
    "للتوزيع",
    "والتوزيع",
    "الكتاب",
    "كتاب",
    "عامه",
    "العامه",
    # Latin
    "dar",
    "al",
    "el",
    "the",
    "and",
    "for",
    "of",
    "press",
    "publishing",
    "publishers",
    "publisher",
    "publish",
    "house",
    "books",
    "book",
    "editions",
    "edition",
    "est",
    "established",
    "co",
    "company",
    "ltd",
    "inc",
}

_AR_TO_LATIN = {
    "\u0627": "a",  # ا
    "\u0628": "b",  # ب
    "\u062a": "t",  # ت
    "\u062b": "t",  # ث
    "\u062c": "j",  # ج
    "\u062d": "h",  # ح
    "\u062e": "k",  # خ
    "\u062f": "d",  # د
    "\u0630": "z",  # ذ
    "\u0631": "r",  # ر
    "\u0632": "z",  # ز
    "\u0633": "s",  # س
    "\u0634": "sh",  # ش
    "\u0635": "s",  # ص
    "\u0636": "d",  # ض
    "\u0637": "t",  # ط
    "\u0638": "z",  # ظ
    "\u0639": "",  # ع - often written as a vowel or dropped
    "\u063a": "gh",  # غ
    "\u0641": "f",  # ف
    "\u0642": "k",  # ق
    "\u0643": "k",  # ك
    "\u0644": "l",  # ل
    "\u0645": "m",  # م
    "\u0646": "n",  # ن
    "\u0647": "h",  # ه
    "\u0648": "w",  # و
    "\u064a": "y",  # ي
    "\u0621": "",  # ء
    "\u0624": "",  # ؤ
    "\u0626": "",  # ئ
    "\u0629": "",  # ة
    "\u0649": "y",  # ى
    "\u06cc": "y",  # ی
    "\u06a9": "k",  # ک
    "\u06af": "g",  # گ
    "\u067e": "p",  # پ
    "\u0686": "sh",  # چ
    "\u0698": "z",  # ژ
    "\u06be": "h",  # ھ
    "\u0640": "",  # ـ
}

# Latin digraphs, folded before single letters are read.
_DIGRAPHS = (
    ("kh", "k"),
    ("gh", "G"),
    ("sh", "S"),
    ("ch", "S"),
    ("th", "t"),
    ("dh", "z"),
    ("ph", "f"),
    ("ck", "k"),
    ("ou", "u"),
    ("oo", "u"),
    ("ee", "i"),
    ("ie", "i"),
    ("aa", "a"),
)

_VOWELS = set("aeiouyw")  # و/ي are long vowels here: محفوظ/mahfouz, يوسف/youssef
_CONSONANT_FOLD = {
    "g": "j",  # Gamal / Jamal
    "q": "k",
    "c": "k",
    "p": "b",  # Arabic has no /p/
    "v": "f",  # Egyptian Arabic uses ف for /v/
    "x": "ks",
    "j": "j",
    "z": "z",
    "s": "s",
    "G": "gh",
    "S": "sh",
}


def transliterate_arabic(text: str) -> str:
    """Loose Latin transliteration of Arabic letters (letters only).

    >>> transliterate_arabic("نجيب محفوظ")
    'njyb mHfwZ'.lower().replace('h','h')
    """
    out = []
    for ch in text:
        out.append(_AR_TO_LATIN.get(ch, ch))
    return "".join(out)


def _latin_skeleton(word: str) -> str:
    w = unicodedata.normalize("NFKD", word)
    w = re.sub(r"\babd[a-z]?l\b", "abd", w.lower())
    w = _LATIN_MARKS.sub("", w).lower()
    for digraph, repl in _DIGRAPHS:
        w = w.replace(digraph, repl)
    chars = []
    for ch in w:
        if ch in _VOWELS:
            continue
        if not ch.isalnum():
            continue
        chars.append(_CONSONANT_FOLD.get(ch, ch))
    out = "".join(chars)
    # Collapse doubled consonants (Mohammed / محمد both -> mhmd).
    out = re.sub(r"(.)\1+", r"\1", out)
    # Final h is written or dropped at random (صالح / Saleh, طه / Taha,
    # حمزة / Hamza), so it carries no identity information.
    if len(out) >= 2 and out.endswith("h"):
        out = out[:-1]
    return out


def _tokenize(text: str) -> list[str]:
    text = unicodedata.normalize("NFKC", text or "")
    text = _TASHKEEL.sub("", text)
    text = _TATWEEL.sub("", text)
    text = _PUNCT.sub(" ", text)
    return [t for t in text.split() if t]



def _latin_for_token(token: str) -> str:
    """Latin skeleton input for one token, with the definite article removed."""
    if has_arabic(token):
        text = normalize_arabic(token)
        if text == "\u0627\u0644":
            return ""
        if len(text) >= 4 and text.startswith("\u0627\u0644"):  # ال prefix
            text = text[2:]
        return transliterate_arabic(text)
    if token.strip(".").lower() in {"al", "el", "ul"}:
        return ""
    return token

def _strip_honorifics(tokens: list[str]) -> list[str]:
    cleaned: list[str] = []
    for tok in tokens:
        bare = tok.strip(".").lower()
        if bare in _HONORIFICS_EN:
            continue
        if normalize_arabic(bare) in {normalize_arabic(h) for h in _HONORIFICS_AR}:
            continue
        cleaned.append(tok)
    return cleaned or tokens


def _name_skeleton(text: str, *, sort_tokens: bool) -> str:
    tokens = _strip_honorifics(_tokenize(text))
    keys: list[str] = []
    for tok in tokens:
        for piece in _latin_for_token(tok).split():
            key = _latin_skeleton(piece)
            if key:
                keys.append(key)
    if sort_tokens:
        keys = sorted(dict.fromkeys(keys))
    else:
        keys = list(dict.fromkeys(keys))
    return " ".join(keys)


def normalize_author(name: str, *, sort_tokens: bool = True) -> str:
    """Return a script- and spelling-independent key for an author name.

    >>> normalize_author("نجيب محفوظ") == normalize_author("Naguib Mahfouz")
    True
    >>> normalize_author("نجيب محفوظ.") == normalize_author("نجيب محفوظ")
    True
    >>> normalize_author("يوسف زيدان") == normalize_author("Youssef Zidan")
    True
    >>> normalize_author("نجيب محفوظ") == normalize_author("أحمد خالد توفيق")
    False
    """
    if not name:
        return ""
    return _name_skeleton(str(name), sort_tokens=sort_tokens)


def normalize_publisher(name: str) -> str:
    """Return a dedupe key for a publisher/imprint name.

    >>> normalize_publisher("دار الشروق") == normalize_publisher("Dar El-Shorouk")
    True
    >>> normalize_publisher("دار الشروق / Dar El-Shorouk") == normalize_publisher("دار الشروق")
    True
    """
    if not name:
        return ""
    tokens = [
        t
        for t in _tokenize(name)
        if normalize_arabic(t.strip(".").lower()) not in _PUBLISHER_STOPWORDS
        and t.strip(".").lower() not in _PUBLISHER_STOPWORDS
    ]
    keys: list[str] = []
    for tok in tokens:
        for piece in _latin_for_token(tok).split():
            key = _latin_skeleton(piece)
            if key:
                keys.append(key)
    return " ".join(sorted(dict.fromkeys(keys)))


def normalize_title(title: str) -> str:
    """Return a comparison key for a title (keeps words, drops noise).

    >>> normalize_title("ملحمة الحرافيش") == normalize_title("ملحمة  الحرافيش!")
    True
    """
    if not title:
        return ""
    text = normalize_arabic(title)
    text = _PUNCT.sub(" ", text)
    text = text.casefold()
    return _SPACES.sub(" ", text).strip()
