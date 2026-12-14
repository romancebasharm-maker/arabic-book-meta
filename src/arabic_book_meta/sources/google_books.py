"""Google Books adapter.

The public endpoint works without a key but shares a global anonymous quota,
which does run dry ("Queries per day"). When that happens the adapter raises
:class:`SourceUnavailable` with ``permanent=True`` so the caller stops asking
and falls back to Open Library instead of retrying in a loop. Set
``GOOGLE_BOOKS_API_KEY`` (or pass ``api_key=``) to use your own quota.
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Tuple

from ..http import HttpClient, NotFound, SourceError
from ..models import SourceRecord

NAME = "google_books"
API = "https://www.googleapis.com/books/v1/volumes"

# Ranked by the pixel size Google actually serves for each key.
_COVER_RANKS = {
    "extraLarge": 900,
    "large": 800,
    "medium": 575,
    "small": 300,
    "thumbnail": 130,
    "smallThumbnail": 80,
}

_TAGS = re.compile(r"<[^>]+>")


def fetch(
    isbn13: str,
    client: HttpClient,
    *,
    api_key: Optional[str] = None,
    verify_cover: bool = True,
) -> Optional[SourceRecord]:
    """Return what Google Books knows about ``isbn13``, or ``None``."""
    params: Dict[str, Any] = {"q": f"isbn:{isbn13}"}
    key = api_key or os.environ.get("GOOGLE_BOOKS_API_KEY")
    if key:
        params["key"] = key

    try:
        payload = client.get_json(API, params=params, source=NAME)
    except NotFound:
        return None
    if not isinstance(payload, dict):
        raise SourceError(NAME, f"unexpected volume payload for {isbn13}")

    items = payload.get("items") or []
    if not items:
        return None

    volume = _pick_volume(items, isbn13)
    info = volume.get("volumeInfo") or {}

    record = SourceRecord(
        source=NAME,
        isbn13=isbn13,
        title=_clean(info.get("title")),
        subtitle=_clean(info.get("subtitle")),
        authors=[_clean(a) for a in info.get("authors") or [] if _clean(a)],
        publishers=[_clean(p) for p in [info.get("publisher")] if _clean(p)],
        publish_date=_clean(info.get("publishedDate")),
        page_count=info.get("pageCount") if isinstance(info.get("pageCount"), int) else None,
        description=_clean_description(info.get("description")),
        language=_clean(info.get("language")),
        subjects=[_clean(s) for s in info.get("categories") or [] if _clean(s)],
        source_url=(
            f"https://books.google.com/books?id={volume.get('id')}" if volume.get("id") else None
        ),
    )
    record.publish_year = _year(record.publish_date)
    record.cover_url, record.cover_rank = _cover(volume, verify_cover=verify_cover)
    return record


def _pick_volume(items: List[Dict[str, Any]], isbn13: str) -> Dict[str, Any]:
    """Prefer the volume whose own identifiers include the ISBN we asked for."""
    for item in items:
        info = item.get("volumeInfo") or {}
        for identifier in info.get("industryIdentifiers") or []:
            if str(identifier.get("identifier", "")).replace("-", "") == isbn13:
                return item
    return items[0]


def _cover(volume: Dict[str, Any], *, verify_cover: bool) -> Tuple[Optional[str], int]:
    """Largest cover URL Google offers for this volume.

    ``imageLinks`` gives thumbnails; the ``books/content`` endpoint with
    ``zoom=0`` serves the original scan, which is the largest size available.
    """
    info = volume.get("volumeInfo") or {}
    links = info.get("imageLinks") or {}
    best_url, best_rank = None, 0
    for key, rank in _COVER_RANKS.items():
        url = links.get(key)
        if url and rank > best_rank:
            best_url, best_rank = _normalize_image_url(url), rank

    volume_id = volume.get("id")
    if volume_id and best_rank < 950:
        best_url = (
            f"https://books.google.com/books/content?id={volume_id}"
            "&printsec=frontcover&img=1&zoom=0"
        )
        best_rank = 950
    return best_url, best_rank


def _normalize_image_url(url: str) -> str:
    url = url.replace("http://", "https://", 1)
    return re.sub(r"&zoom=\d", "&zoom=0", url)


def _clean(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


def _clean_description(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = _TAGS.sub(" ", str(value))
    text = text.replace("&quot;", '"').replace("&amp;", "&").replace("&#39;", "'")
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def _year(value: Optional[str]) -> Optional[int]:
    if not value:
        return None
    match = re.search(r"(\d{4})", value)
    return int(match.group(1)) if match else None
