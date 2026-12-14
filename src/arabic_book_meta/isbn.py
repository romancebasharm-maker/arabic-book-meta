"""ISBN validation and conversion helpers.

Handles the messy input real Arabic catalogues produce: Arabic-Indic and
Persian digits, hyphens, spaces, an ``ISBN:`` prefix, ISBN-10 with an ``X``
check digit, and ISBN-10/ISBN-13 conversion.
"""

from __future__ import annotations

import re

__all__ = [
    "InvalidISBN",
    "clean_isbn",
    "is_valid_isbn10",
    "is_valid_isbn13",
    "to_isbn13",
    "to_isbn10",
    "format_isbn13",
]

# Arabic-Indic (٠-٩) and Persian/Urdu (۰-۹) digits.
_DIGITS = str.maketrans(
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
    "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9",
    "01234567890123456789",
)

_PREFIX = re.compile(r"^\s*isbn(?:-1[03])?\s*[:\-]?\s*", re.IGNORECASE)
_SEPARATORS = re.compile(r"[\s\-_.\u2010\u2011\u2012\u2013\u2014\u2015/,;:]+")


class InvalidISBN(ValueError):
    """Raised when a string is not a usable ISBN-10 or ISBN-13."""


def clean_isbn(value: object) -> str:
    """Return the bare digits (and a trailing ``X``) of an ISBN-like string.

    >>> clean_isbn("ISBN 978-977-09-3084-7")
    '9789770930847'
    >>> clean_isbn("\u0669\u0667\u0668\u0669\u0667\u0667\u0660\u0669\u0663\u0660\u0668\u0664\u0667")
    '9789770930847'
    """
    if value is None:
        raise InvalidISBN("ISBN is required")
    text = str(value).translate(_DIGITS).strip()
    text = _PREFIX.sub("", text)
    text = _SEPARATORS.sub("", text)
    return text.upper()


def is_valid_isbn10(value: object) -> bool:
    """True when ``value`` is a valid ISBN-10 (check digit aware)."""
    try:
        s = clean_isbn(value)
    except InvalidISBN:
        return False
    if len(s) != 10 or not s[:9].isdigit() or not (s[9].isdigit() or s[9] == "X"):
        return False
    total = sum((10 - i) * (10 if ch == "X" else int(ch)) for i, ch in enumerate(s))
    return total % 11 == 0


def is_valid_isbn13(value: object) -> bool:
    """True when ``value`` is a valid ISBN-13 (EAN-13 check digit aware)."""
    try:
        s = clean_isbn(value)
    except InvalidISBN:
        return False
    if len(s) != 13 or not s.isdigit():
        return False
    total = sum((1 if i % 2 == 0 else 3) * int(ch) for i, ch in enumerate(s))
    return total % 10 == 0


def to_isbn13(value: object) -> str:
    """Return the ISBN-13 form of ``value``; raise :class:`InvalidISBN` if bad.

    >>> to_isbn13("977-09-3084-9")
    '9789770930847'
    """
    s = clean_isbn(value)
    if len(s) == 13:
        if not is_valid_isbn13(s):
            raise InvalidISBN(f"bad ISBN-13 check digit: {value!r}")
        return s
    if len(s) == 10:
        if not is_valid_isbn10(s):
            raise InvalidISBN(f"bad ISBN-10 check digit: {value!r}")
        body = "978" + s[:9]
        check = (10 - sum((1 if i % 2 == 0 else 3) * int(ch) for i, ch in enumerate(body)) % 10) % 10
        return body + str(check)
    raise InvalidISBN(f"not an ISBN: {value!r}")


def to_isbn10(value: object) -> str | None:
    """Return the ISBN-10 form of ``value``, or ``None`` for 979-prefixed books.

    >>> to_isbn10("9789770930847")
    '9770930849'
    """
    s = to_isbn13(value)
    if not s.startswith("978"):
        return None
    body = s[3:12]
    total = sum((10 - i) * int(ch) for i, ch in enumerate(body))
    check = (11 - total % 11) % 11
    return body + ("X" if check == 10 else str(check))


def format_isbn13(value: object) -> str:
    """Return a display ISBN-13 (no hyphens are invented, groups stay unknown)."""
    return to_isbn13(value)
