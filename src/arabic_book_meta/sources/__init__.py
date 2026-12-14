"""Upstream catalogue adapters.

Each adapter exposes ``fetch(isbn13, client) -> SourceRecord | None`` and
raises :class:`arabic_book_meta.http.SourceUnavailable` when the catalogue
itself is refusing service (quota, outage). A ``None`` return means "this
catalogue does not know this ISBN".
"""

from __future__ import annotations

from typing import Callable, Dict, List

from . import google_books, openlibrary

__all__ = ["google_books", "openlibrary", "SOURCES", "source_names"]

SOURCES: Dict[str, Callable] = {
    "google_books": google_books.fetch,
    "openlibrary": openlibrary.fetch,
}


def source_names() -> List[str]:
    return list(SOURCES)
