"""Field-by-field merge of several catalogue records into one book.

The rules are boring on purpose, because a merge that surprises you is worse
than a merge that misses a field:

* ``title`` - an Arabic-script title beats a transliterated one (the whole
  point of this library), otherwise the higher-priority source wins, otherwise
  the longer string wins.
* ``authors`` / ``publishers`` - union in source-priority order, deduplicated
  with :func:`normalize_author` / :func:`normalize_publisher`, so
  "نجيب محفوظ" and "Naguib Mahfouz" appear once - and the Arabic spelling is
  the one kept for display.
* ``cover_url`` - the biggest verified image wins (see ``cover_rank``).
* ``description`` - the longest non-empty text wins.
* ``language`` - ``ar`` wins if any source says Arabic.
* ``publish_year`` / ``publish_date`` / ``page_count`` - first source that has
  the field, in priority order.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from .isbn import to_isbn10
from .models import BookRecord, SourceRecord
from .normalize import has_arabic, normalize_author, normalize_publisher

__all__ = ["merge", "SOURCE_PRIORITY", "merge_authors", "pick_title"]

SOURCE_PRIORITY: Sequence[str] = ("google_books", "openlibrary")


def _priority(record: SourceRecord) -> int:
    try:
        return SOURCE_PRIORITY.index(record.source)
    except ValueError:
        return len(SOURCE_PRIORITY)


def merge(isbn13: str, records: Sequence[SourceRecord], notes: Optional[List[Dict[str, Any]]] = None) -> BookRecord:
    """Combine ``records`` (any order) into one :class:`BookRecord`."""
    ordered = sorted(records, key=_priority)
    book = BookRecord(isbn13=isbn13, isbn10=to_isbn10(isbn13))

    book.title = pick_title([r.title for r in ordered])
    book.subtitle = _first(lambda r: r.subtitle, ordered)

    authors, author_keys = _collect(
        [name for record in ordered for name in record.authors], normalize_author
    )
    book.authors, book.author_keys = authors, author_keys

    publishers, publisher_keys = _collect(
        [name for record in ordered for name in record.publishers], normalize_publisher
    )
    book.publishers, book.publisher_keys = publishers, publisher_keys

    book.publish_year = _first(lambda r: r.publish_year, ordered)
    book.publish_date = _first(lambda r: r.publish_date, ordered)
    book.page_count = _first(lambda r: r.page_count, ordered)

    languages = [r.language for r in ordered if r.language]
    book.language = "ar" if "ar" in languages else (languages[0] if languages else None)

    descriptions = [r.description for r in ordered if r.description]
    book.description = max(descriptions, key=len) if descriptions else None

    cover = _best_cover(ordered)
    if cover is not None:
        book.cover_url, book.cover_source = cover.cover_url, cover.source

    subjects: List[str] = []
    for record in ordered:
        for subject in record.subjects:
            if subject not in subjects:
                subjects.append(subject)
    book.subjects = subjects[:25]

    book.sources = [
        {
            "source": r.source,
            "found": True,
            "url": r.source_url,
            "cover": bool(r.cover_url),
        }
        for r in ordered
    ]
    if notes:
        book.sources.extend(notes)
    book.found = True
    return book


def merge_authors(names: Sequence[str]) -> List[Dict[str, str]]:
    """Group display names that share one identity key.

    >>> merge_authors(["نجيب محفوظ", "Naguib Mahfouz", "أحمد خالد توفيق"])
    [{'key': 'mhfz njb', 'names': ['نجيب محفوظ', 'Naguib Mahfouz']}, {'key': 'hmd kld tfk', 'names': ['أحمد خالد توفيق']}]
    """
    grouped: Dict[str, List[str]] = {}
    for name in names:
        key = normalize_author(name)
        if not key:
            continue
        grouped.setdefault(key, [])
        if name not in grouped[key]:
            grouped[key].append(name)
    return [{"key": key, "names": names} for key, names in grouped.items()]


def pick_title(titles: Sequence[Optional[str]]) -> Optional[str]:
    """Choose the best title from a priority-ordered list of candidates."""
    candidates = [t.strip() for t in titles if t and t.strip()]
    if not candidates:
        return None
    arabic = [t for t in candidates if has_arabic(t)]
    pool = arabic or candidates
    return max(pool, key=len)


def _collect(names: Sequence[str], key_fn) -> Tuple[List[str], List[str]]:
    """Deduplicate names by identity key, keeping the Arabic spelling."""
    order: List[str] = []
    display: Dict[str, str] = {}
    for name in names:
        key = key_fn(name)
        if not key:
            continue
        if key not in display:
            order.append(key)
            display[key] = name
        elif has_arabic(name) and not has_arabic(display[key]):
            display[key] = name
    return [display[key] for key in order], order


def _first(getter, records: Sequence[SourceRecord]):
    for record in records:
        value = getter(record)
        if value not in (None, "", []):
            return value
    return None


def _best_cover(records: Sequence[SourceRecord]) -> Optional[SourceRecord]:
    best: Optional[SourceRecord] = None
    for record in records:
        if not record.cover_url:
            continue
        if best is None or record.cover_rank > best.cover_rank:
            best = record
    return best
