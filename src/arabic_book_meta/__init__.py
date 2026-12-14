"""arabic-book-meta - Arabic book metadata by ISBN, with real Arabic normalization.

Quick start::

    from arabic_book_meta import fetch, normalize_author

    book = fetch("9789770930847")
    print(book.title, book.authors, book.publish_year, book.cover_url)

    normalize_author("نجيب محفوظ") == normalize_author("Naguib Mahfouz")  # True
"""

from __future__ import annotations

from .cache import JsonCache, default_cache_path
from .fetcher import BookNotFound, FetchFailed, fetch, fetch_many
from .isbn import (
    InvalidISBN,
    clean_isbn,
    format_isbn13,
    is_valid_isbn10,
    is_valid_isbn13,
    to_isbn10,
    to_isbn13,
)
from .merge import merge_authors, pick_title
from .models import BookRecord, SourceRecord
from .normalize import (
    has_arabic,
    normalize_arabic,
    normalize_author,
    normalize_publisher,
    normalize_title,
    transliterate_arabic,
)

__version__ = "0.1.0"

__all__ = [
    "fetch",
    "fetch_many",
    "BookNotFound",
    "FetchFailed",
    "BookRecord",
    "SourceRecord",
    "JsonCache",
    "default_cache_path",
    "normalize_arabic",
    "normalize_author",
    "normalize_publisher",
    "normalize_title",
    "transliterate_arabic",
    "has_arabic",
    "merge_authors",
    "pick_title",
    "clean_isbn",
    "to_isbn13",
    "to_isbn10",
    "is_valid_isbn10",
    "is_valid_isbn13",
    "format_isbn13",
    "InvalidISBN",
    "__version__",
]
