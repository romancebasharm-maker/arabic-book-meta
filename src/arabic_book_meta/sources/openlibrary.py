"""Open Library adapter (Internet Archive).

An ISBN lookup is not one request: the edition gives the ISBN-level facts, the
author records give names, and the work gives the description. The caller
caches the result, and the rate limiter keeps us well inside Open Library's
comfort zone.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from ..http import HttpClient, NotFound, SourceError
from ..models import SourceRecord

NAME = "openlibrary"
BASE = "https://openlibrary.org"
COVERS = "https://covers.openlibrary.org"

_LANGUAGE_MAP = {
    "ara": "ar",
    "eng": "en",
    "fre": "fr",
    "fra": "fr",
    "ger": "de",
    "deu": "de",
    "spa": "es",
    "ita": "it",
    "tur": "tr",
    "per": "fa",
    "fas": "fa",
    "urd": "ur",
    "heb": "he",
}

_TAGS = re.compile(r"<[^>]+>")
_YEAR = re.compile(r"(1[5-9]\d{2}|20\d{2})")


def fetch(isbn13: str, client: HttpClient, *, verify_cover: bool = True) -> Optional[SourceRecord]:
    """Return what Open Library knows about ``isbn13``, or ``None``."""
    try:
        edition = client.get_json(f"{BASE}/isbn/{isbn13}.json", source=NAME)
    except NotFound:
        return None
    if not isinstance(edition, dict):
        raise SourceError(NAME, f"unexpected edition payload for {isbn13}")

    record = SourceRecord(
        source=NAME,
        isbn13=isbn13,
        title=_clean(edition.get("title")),
        subtitle=_clean(edition.get("subtitle")),
        publishers=[_clean(p) for p in _as_list(edition.get("publishers")) if _clean(p)],
        publish_date=_clean(edition.get("publish_date")),
        page_count=_as_int(edition.get("number_of_pages")),
        description=_clean_description(edition.get("description")),
        language=_language(edition),
        source_url=f"{BASE}/isbn/{isbn13}",
    )
    record.publish_year = _year(record.publish_date)

    # Authors: the edition carries keys, the names live on the author records.
    for author in _as_list(edition.get("authors")):
        key = author.get("key") if isinstance(author, dict) else None
        if not key:
            continue
        name = _author_name(key, client)
        if name:
            record.authors.append(name)

    # Work: description, subjects, and a first-publication year fallback.
    for work in _as_list(edition.get("works")):
        key = work.get("key") if isinstance(work, dict) else None
        if not key:
            continue
        try:
            work_data = client.get_json(f"{BASE}{key}.json", source=NAME)
        except (NotFound, SourceError):
            break
        if not isinstance(work_data, dict):
            break
        if not record.description:
            record.description = _clean_description(work_data.get("description"))
        record.subjects = [
            _clean(s) for s in _as_list(work_data.get("subjects")) if _clean(s)
        ][:25]
        if not record.publish_year:
            record.publish_year = _year(_clean(work_data.get("first_publish_date")))
        break

    record.cover_url, record.cover_rank = _cover(edition, isbn13, client, verify_cover=verify_cover)

    # Thin editions (common for Egyptian ISBNs imported from bulk scans) carry
    # no author link at all. The work-level search index still knows the author,
    # the first-publication year and the cover, so borrow those.
    if not record.authors or not record.publish_year or not record.cover_url or not record.language:
        _fill_from_search(isbn13, record, client, verify_cover=verify_cover)
    return record


def _fill_from_search(
    isbn13: str, record: SourceRecord, client: HttpClient, *, verify_cover: bool
) -> None:
    try:
        data = client.get_json(
            f"{BASE}/search.json",
            params={
                "q": f"isbn:{isbn13}",
                "fields": "title,author_name,first_publish_year,language,cover_i",
                "limit": 1,
            },
            source=NAME,
        )
    except (NotFound, SourceError):
        return
    docs = (data or {}).get("docs") or []
    if not docs:
        return
    doc = docs[0]

    if not record.authors:
        record.authors = [_clean(a) for a in doc.get("author_name") or [] if _clean(a)]
    if not record.publish_year:
        record.publish_year = _as_int(doc.get("first_publish_year"))
    if not record.language:
        codes = [_LANGUAGE_MAP.get(c, c) for c in doc.get("language") or [] if isinstance(c, str)]
        if "ar" in codes:
            record.language = "ar"
        elif codes:
            record.language = codes[0]
    if not record.cover_url:
        cover_id = doc.get("cover_i")
        if isinstance(cover_id, int) and cover_id > 0:
            for suffix, rank in (("-L.jpg", 900), ("-M.jpg", 600)):
                url = f"{COVERS}/b/id/{cover_id}{suffix}"
                if not verify_cover or client.exists(url, source=NAME):
                    record.cover_url, record.cover_rank = url, rank
                    break


def _author_name(key: str, client: HttpClient) -> Optional[str]:
    try:
        data = client.get_json(f"{BASE}{key}.json", source=NAME)
    except (NotFound, SourceError):
        return None
    if not isinstance(data, dict):
        return None
    return _clean(data.get("name")) or _clean(data.get("personal_name"))


def _cover(
    edition: Dict[str, Any], isbn13: str, client: HttpClient, *, verify_cover: bool
) -> Tuple[Optional[str], int]:
    """Largest cover Open Library can serve, verified so we never ship a 404."""
    candidates: List[Tuple[str, int]] = []
    for cover_id in _as_list(edition.get("covers")):
        if isinstance(cover_id, int) and cover_id > 0:
            candidates.append((f"{COVERS}/b/id/{cover_id}-L.jpg", 900))
            candidates.append((f"{COVERS}/b/id/{cover_id}-M.jpg", 600))
    candidates.append((f"{COVERS}/b/isbn/{isbn13}-L.jpg", 850))
    candidates.append((f"{COVERS}/b/isbn/{isbn13}-M.jpg", 550))

    for url, rank in candidates:
        if not verify_cover:
            return url, rank
        if client.exists(url, source=NAME):
            return url, rank
    return None, 0


def _language(edition: Dict[str, Any]) -> Optional[str]:
    for entry in _as_list(edition.get("languages")):
        key = entry.get("key") if isinstance(entry, dict) else entry
        if isinstance(key, str):
            code = key.rstrip("/").split("/")[-1]
            return _LANGUAGE_MAP.get(code, code)
    return None


def _clean(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = _TAGS.sub(" ", str(value))
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def _clean_description(value: Any) -> Optional[str]:
    if isinstance(value, dict):
        value = value.get("value")
    return _clean(value)


def _as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _as_int(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _year(value: Optional[str]) -> Optional[int]:
    if not value:
        return None
    match = _YEAR.search(value)
    return int(match.group(1)) if match else None
