import pytest

from arabic_book_meta import (
    InvalidISBN,
    clean_isbn,
    is_valid_isbn10,
    is_valid_isbn13,
    to_isbn10,
    to_isbn13,
)


def test_clean_strips_hyphens_spaces_and_prefix():
    assert clean_isbn("ISBN 978-977-09-3084-7") == "9789770930847"
    assert clean_isbn("  isbn-13: 9789770930847 ") == "9789770930847"
    assert clean_isbn("9770930849") == "9770930849"


def test_clean_converts_arabic_indic_digits():
    arabic = "\u0669\u0667\u0668\u0669\u0667\u0667\u0660\u0669\u0663\u0660\u0668\u0664\u0667"
    assert clean_isbn(arabic) == "9789770930847"


def test_isbn10_and_isbn13_validation():
    assert is_valid_isbn10("9770930849")
    assert is_valid_isbn13("9789770930847")
    assert not is_valid_isbn13("9789770930848")  # wrong check digit
    assert not is_valid_isbn10("9770930848")
    assert not is_valid_isbn13("123")
    assert not is_valid_isbn10(None)


def test_isbn10_to_13_roundtrip():
    assert to_isbn13("977-09-3084-9") == "9789770930847"
    assert to_isbn10("9789770930847") == "9770930849"
    assert to_isbn10(to_isbn13("9770930849")) == "9770930849"


def test_isbn10_check_digit_can_be_x():
    # 097522980X is a real ISBN-10 whose check digit is X.
    assert is_valid_isbn10("097522980X")
    assert to_isbn13("097522980X") == "9780975229804"


def test_bad_isbn_raises():
    with pytest.raises(InvalidISBN):
        to_isbn13("9789770930848")
    with pytest.raises(InvalidISBN):
        to_isbn13("not an isbn")
