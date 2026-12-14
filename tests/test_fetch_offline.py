"""Behaviour of ``fetch`` itself, with fake catalogues (no network)."""

import pytest

from arabic_book_meta import BookNotFound, FetchFailed, JsonCache, SourceRecord, fetch
from arabic_book_meta import fetcher
from arabic_book_meta.http import SourceUnavailable


def fake(source, **kwargs):
    def adapter(isbn13, client, *, verify_cover=True, api_key=None):
        return SourceRecord(source=source, isbn13=isbn13, **kwargs)

    return adapter


def test_fetch_merges_both_sources(monkeypatch):
    monkeypatch.setitem(fetcher.SOURCES, "google_books", fake("google_books", title="Al-Sukkariyya"))
    monkeypatch.setitem(fetcher.SOURCES, "openlibrary", fake("openlibrary", title="السكرية", authors=["نجيب محفوظ"]))
    book = fetch("978-977-09-3084-7", use_cache=False)
    assert book.isbn13 == "9789770930847"
    assert book.title == "السكرية"
    assert book.authors == ["نجيب محفوظ"]
    assert [s["source"] for s in book.sources] == ["google_books", "openlibrary"]


def test_unavailable_source_is_reported_not_fatal(monkeypatch):
    def quota(isbn13, client, *, verify_cover=True, api_key=None):
        raise SourceUnavailable("google_books", "Quota exceeded", status=429, permanent=True)

    monkeypatch.setitem(fetcher.SOURCES, "google_books", quota)
    monkeypatch.setitem(fetcher.SOURCES, "openlibrary", fake("openlibrary", title="السكرية"))
    book = fetch("9789770930847", use_cache=False)
    note = [s for s in book.sources if s["source"] == "google_books"][0]
    assert note["found"] is False
    assert note["status"] == 429
    assert book.title == "السكرية"


def test_cache_prevents_a_second_network_call(monkeypatch, tmp_path):
    calls = []

    def counting(isbn13, client, *, verify_cover=True, api_key=None):
        calls.append(isbn13)
        return SourceRecord(source="openlibrary", isbn13=isbn13, title="السكرية")

    monkeypatch.setitem(fetcher.SOURCES, "openlibrary", counting)
    cache = JsonCache(tmp_path / "cache.json")
    first = fetch("9789770930847", sources=["openlibrary"], cache=cache)
    second = fetch("9789770930847", sources=["openlibrary"], cache=cache)
    assert len(calls) == 1
    assert first.title == second.title == "السكرية"
    assert cache.hits == 1


def test_refresh_bypasses_the_cache(monkeypatch, tmp_path):
    calls = []

    def counting(isbn13, client, *, verify_cover=True, api_key=None):
        calls.append(isbn13)
        return SourceRecord(source="openlibrary", isbn13=isbn13, title="السكرية")

    monkeypatch.setitem(fetcher.SOURCES, "openlibrary", counting)
    cache = JsonCache(tmp_path / "cache.json")
    fetch("9789770930847", sources=["openlibrary"], cache=cache)
    fetch("9789770930847", sources=["openlibrary"], cache=cache, refresh=True)
    assert len(calls) == 2


def test_unknown_isbn_raises_book_not_found(monkeypatch):
    monkeypatch.setitem(fetcher.SOURCES, "openlibrary", lambda isbn13, client, **kw: None)
    with pytest.raises(BookNotFound):
        fetch("9789770930847", sources=["openlibrary"], use_cache=False)


def test_all_sources_down_raises_fetch_failed(monkeypatch):
    def down(isbn13, client, **kw):
        raise SourceUnavailable("openlibrary", "network error: offline")

    monkeypatch.setitem(fetcher.SOURCES, "openlibrary", down)
    with pytest.raises(FetchFailed):
        fetch("9789770930847", sources=["openlibrary"], use_cache=False)


def test_unknown_source_name_is_rejected():
    with pytest.raises(ValueError):
        fetch("9789770930847", sources=["nope"], use_cache=False)


def test_invalid_isbn_is_rejected_before_any_request():
    with pytest.raises(ValueError):
        fetch("12345", use_cache=False)
