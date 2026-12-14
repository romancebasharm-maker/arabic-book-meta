"""The public entry point: ``fetch(isbn)``."""

from __future__ import annotations

import os
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .cache import JsonCache
from .http import HttpClient, SourceError, SourceUnavailable
from .isbn import to_isbn13
from .merge import SOURCE_PRIORITY, merge
from .models import BookRecord, SourceRecord
from .sources import SOURCES

__all__ = ["fetch", "fetch_many", "BookNotFound", "FetchFailed", "DEFAULT_SOURCES"]

DEFAULT_SOURCES: Sequence[str] = SOURCE_PRIORITY


class BookNotFound(LookupError):
    """No configured source knows this ISBN."""

    def __init__(self, isbn13: str, notes: Optional[List[Dict[str, Any]]] = None) -> None:
        super().__init__(f"no metadata found for ISBN {isbn13}")
        self.isbn13 = isbn13
        self.notes = notes or []


class FetchFailed(RuntimeError):
    """Every source failed for a reason that is not "unknown ISBN"."""

    def __init__(self, isbn13: str, notes: List[Dict[str, Any]]) -> None:
        super().__init__(f"all sources failed for ISBN {isbn13}")
        self.isbn13 = isbn13
        self.notes = notes


def fetch(
    isbn: str,
    *,
    sources: Optional[Iterable[str]] = None,
    use_cache: bool = True,
    refresh: bool = False,
    cache: Optional[JsonCache] = None,
    client: Optional[HttpClient] = None,
    timeout: float = 20.0,
    verify_cover: bool = True,
    api_keys: Optional[Dict[str, str]] = None,
) -> BookRecord:
    """Fetch merged metadata for one ISBN.

    >>> book = fetch("9789770930847")          # doctest: +SKIP
    >>> book.title                             # doctest: +SKIP
    'السكرية al Sukariah'
    """
    isbn13 = to_isbn13(isbn)
    selected = [name for name in (sources or DEFAULT_SOURCES)]
    unknown = [name for name in selected if name not in SOURCES]
    if unknown:
        raise ValueError(f"unknown source(s): {', '.join(unknown)}; known: {', '.join(SOURCES)}")

    client = client or HttpClient(timeout=timeout)
    if cache is None:
        cache = JsonCache(enabled=use_cache and os.environ.get("ARABIC_BOOK_META_NO_CACHE") != "1")

    records: List[SourceRecord] = []
    notes: List[Dict[str, Any]] = []
    failures = 0

    for name in selected:
        key = f"{name}:{isbn13}"
        if use_cache and not refresh:
            cached = cache.get(key)
            if cached is not None:
                if cached.get("found"):
                    records.append(SourceRecord.from_dict(cached["record"]))
                continue

        adapter = SOURCES[name]
        kwargs: Dict[str, Any] = {"verify_cover": verify_cover}
        if api_keys and name in api_keys:
            kwargs["api_key"] = api_keys[name]
        try:
            record = adapter(isbn13, client, **kwargs)
        except SourceUnavailable as exc:
            failures += 1
            notes.append({"source": name, "found": False, "error": exc.message, "status": exc.status})
            continue
        except SourceError as exc:
            failures += 1
            notes.append({"source": name, "found": False, "error": exc.message})
            continue

        if record is None:
            notes.append({"source": name, "found": False, "error": None})
            if use_cache:
                cache.set(key, {"found": False, "record": None})
            continue

        if use_cache:
            cache.set(key, {"found": True, "record": record.to_dict()})
        records.append(record)

    if not records:
        if failures == len(selected):
            raise FetchFailed(isbn13, notes)
        raise BookNotFound(isbn13, notes)

    return merge(isbn13, records, notes)


def fetch_many(isbns: Iterable[str], **kwargs: Any) -> List[Any]:
    """Fetch several ISBNs; per-ISBN errors come back as ``{"error": ...}``."""
    results: List[Any] = []
    for isbn in isbns:
        try:
            results.append(fetch(isbn, **kwargs).to_dict())
        except (BookNotFound, FetchFailed) as exc:
            results.append(
                {
                    "isbn": isbn,
                    "found": False,
                    "error": str(exc),
                    "sources": getattr(exc, "notes", []),
                }
            )
    return results
