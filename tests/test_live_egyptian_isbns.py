"""Live tests against real Egyptian ISBNs.

These call Google Books and Open Library for real. They are the point of the
project: a normalizer that only works on fixtures is not worth shipping, and
Arabic ISBN coverage in the big catalogues is thin enough that only a live run
tells you whether a lookup actually returns a book.

Skip them with ``pytest -m "not live"`` or ``ARABIC_BOOK_META_OFFLINE=1``.
"""

import json
import subprocess
import sys

import pytest

from arabic_book_meta import JsonCache, fetch, normalize_author
from arabic_book_meta.http import HttpClient

pytestmark = pytest.mark.live

# Known Egyptian editions (دار الشروق, مكتبة مصر, عصير الكتب, المصرية اللبنانية).
EGYPTIAN_BOOKS = [
    ("9789770930847", "السكرية", "نجيب محفوظ"),
    ("9789770915349", "أولاد حارتنا", "نجيب محفوظ"),
    ("9789770915226", "ملحمة الحرافيش", "نجيب محفوظ"),
    ("9789773161644", "اللص والكلاب", "نجيب محفوظ"),
    ("9789770933077", "يوتوبيا", "أحمد خالد توفيق"),
    ("9789770950685", "عزازيل", "يوسف زيدان"),
    ("9789770932278", "الفيل الأزرق", "أحمد مراد"),
    ("9789776541054", "أماريتا", "عمرو عبد الحميد"),
    ("9789770810187", "رحلتي من الشك إلى الإيمان", "مصطفى محمود"),
    ("9789770907375", "غرناطة", "رضوى عاشور"),
    ("9789777951326", "الوسادة الخالية", "إحسان عبد القدوس"),
]


@pytest.fixture(scope="module")
def client():
    return HttpClient()


@pytest.fixture(scope="module")
def cache(tmp_path_factory):
    return JsonCache(tmp_path_factory.mktemp("cache") / "cache.json")


@pytest.fixture(scope="module")
def books(client, cache):
    """One live fetch per book for the whole module."""
    return {isbn: fetch(isbn, client=client, cache=cache) for isbn, _, _ in EGYPTIAN_BOOKS}


@pytest.mark.parametrize("isbn,title_hint,author", EGYPTIAN_BOOKS)
def test_book_returns_core_metadata(books, isbn, title_hint, author):
    book = books[isbn]
    assert book.found is True
    assert book.isbn13 == isbn
    assert book.title, f"no title came back for {isbn}"
    assert book.authors, f"no author came back for {isbn}"
    assert isinstance(book.publish_year, int) and 1900 <= book.publish_year <= 2030
    assert normalize_author(author) in book.author_keys, (
        f"{author} not recognised in {book.authors} for {isbn}"
    )


@pytest.mark.parametrize("isbn,title_hint,author", EGYPTIAN_BOOKS)
def test_isbn10_is_derived(books, isbn, title_hint, author):
    book = books[isbn]
    assert book.isbn10 and len(book.isbn10) == 10


def test_publishers_come_back_for_almost_every_book(books):
    # Open Library's edition record for 9789770930847 (السكرية) carries no
    # imprint at all. We report that gap instead of borrowing the publisher of
    # another edition of the same work, so 10 out of 11 is the honest number.
    with_publisher = [isbn for isbn, book in books.items() if book.publishers]
    assert len(with_publisher) >= 10, f"only {len(with_publisher)} publishers: {with_publisher}"


def test_at_least_eight_books_have_covers(books):
    with_cover = [isbn for isbn, book in books.items() if book.cover_url]
    assert len(with_cover) >= 8, f"only {len(with_cover)} covers: {with_cover}"


def test_cover_urls_actually_resolve(client, books):
    checked = 0
    for book in books.values():
        if not book.cover_url:
            continue
        assert book.cover_url.startswith("https://")
        assert client.exists(book.cover_url), f"cover 404: {book.cover_url}"
        checked += 1
    assert checked >= 8


def test_arabic_titles_come_back_in_arabic(books):
    arabic = [b.title for b in books.values() if any("\u0600" <= ch <= "\u06ff" for ch in b.title or "")]
    assert len(arabic) >= 5, f"only {len(arabic)} Arabic titles"


def test_language_is_arabic_where_the_catalogue_knows_it(books):
    assert books["9789770930847"].language == "ar"
    assert books["9789770915349"].language == "ar"


def test_known_work_identity_is_stable_across_editions(books):
    # Four different Mahfouz editions must collapse to one author key.
    keys = {tuple(books[isbn].author_keys) for isbn in
            ("9789770930847", "9789770915349", "9789770915226", "9789773161644")}
    assert len(keys) == 1


def test_google_books_quota_state_is_reported(books):
    """Whatever Google Books answers, the result says so instead of hiding it."""
    sources = {entry["source"]: entry for entry in books["9789770930847"].sources}
    assert "openlibrary" in sources and sources["openlibrary"]["found"] is True
    google = sources.get("google_books")
    assert google is not None
    if not google["found"]:
        assert google.get("error"), "a failed source must carry its reason"


def test_cli_prints_json_for_an_egyptian_isbn():
    result = subprocess.run(
        [sys.executable, "-m", "arabic_book_meta", "9789770930847", "--no-cache", "--no-cover-check"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["isbn13"] == "9789770930847"
    assert payload["title"]
    assert payload["author_keys"]
