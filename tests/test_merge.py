from arabic_book_meta import BookRecord, SourceRecord, merge_authors, normalize_author, pick_title
from arabic_book_meta.merge import merge


def rec(source, **kwargs):
    return SourceRecord(source=source, isbn13=kwargs.pop("isbn13", "9789770930847"), **kwargs)


def test_arabic_title_wins_over_transliterated_one():
    google = rec("google_books", title="Al-Sukkariyya")
    openlibrary = rec("openlibrary", title="السكرية")
    book = merge("9789770930847", [google, openlibrary])
    assert book.title == "السكرية"


def test_longer_title_wins_within_same_script():
    google = rec("google_books", title="السكرية")
    openlibrary = rec("openlibrary", title="السكرية al Sukariah")
    book = merge("9789770930847", [google, openlibrary])
    assert book.title == "السكرية al Sukariah"


def test_pick_title_handles_empty():
    assert pick_title([None, "", "  "]) is None
    assert pick_title(["كتاب", None]) == "كتاب"


def test_authors_are_merged_and_deduplicated_by_key():
    google = rec("google_books", authors=["Naguib Mahfouz"])
    openlibrary = rec("openlibrary", authors=["نجيب محفوظ", "Naguib Mahfouz."])
    book = merge("9789770930847", [google, openlibrary])
    # One person, one entry, and the Arabic spelling is the one kept.
    assert book.authors == ["نجيب محفوظ"]
    assert book.author_keys == [normalize_author("نجيب محفوظ")]


def test_publishers_are_deduplicated_across_spellings():
    google = rec("google_books", publishers=["Dar El-Shorouk"])
    openlibrary = rec("openlibrary", publishers=["دار الشروق", "Dar El Shorouk"])
    book = merge("9789770930847", [google, openlibrary])
    assert book.publishers == ["دار الشروق"]
    assert len(book.publisher_keys) == 1


def test_largest_cover_wins():
    google = rec("google_books", cover_url="https://g/small.jpg", cover_rank=300)
    openlibrary = rec("openlibrary", cover_url="https://ol/large.jpg", cover_rank=900)
    book = merge("9789770930847", [google, openlibrary])
    assert book.cover_url == "https://ol/large.jpg"
    assert book.cover_source == "openlibrary"


def test_longest_description_wins():
    google = rec("google_books", description="short")
    openlibrary = rec("openlibrary", description="a much longer description of the book")
    book = merge("9789770930847", [google, openlibrary])
    assert book.description == "a much longer description of the book"


def test_arabic_language_wins_and_first_value_fills_rest():
    google = rec("google_books", language="en", publish_year=1992)
    openlibrary = rec("openlibrary", language="ar", publish_year=1985, page_count=400)
    book = merge("9789770930847", [google, openlibrary])
    assert book.language == "ar"
    assert book.publish_year == 1992  # source priority decides conflicts
    assert book.page_count == 400


def test_missing_fields_stay_empty_and_isbn10_derived():
    book = merge("9789770930847", [rec("openlibrary")])
    assert book.title is None
    assert book.authors == []
    assert book.cover_url is None
    assert book.isbn10 == "9770930849"
    assert book.found is True


def test_source_notes_are_kept():
    notes = [{"source": "google_books", "found": False, "error": "quota", "status": 429}]
    book = merge("9789770930847", [rec("openlibrary", title="كتاب")], notes)
    assert book.sources[-1]["error"] == "quota"


def test_merge_authors_groups_identities():
    grouped = merge_authors(["نجيب محفوظ", "Naguib Mahfouz", "أحمد خالد توفيق"])
    assert len(grouped) == 2
    assert grouped[0]["names"] == ["نجيب محفوظ", "Naguib Mahfouz"]
