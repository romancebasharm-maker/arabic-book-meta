from arabic_book_meta import (
    has_arabic,
    normalize_arabic,
    normalize_author,
    normalize_publisher,
    normalize_title,
)


# --- normalize_arabic -------------------------------------------------------

def test_alef_forms_unified():
    assert normalize_arabic("أحمد إبراهيم آدم") == "احمد ابراهيم ادم"


def test_ta_marbuta_and_alef_maqsura():
    assert normalize_arabic("مدرسة") == "مدرسه"
    assert normalize_arabic("مصطفى") == "مصطفي"


def test_tashkeel_and_tatweel_removed():
    assert normalize_arabic("أَحْمَد") == "احمد"
    assert normalize_arabic("مـــحـــمـــود") == "محمود"


def test_arabic_indic_digits_to_ascii():
    assert normalize_arabic("\u0661\u0662\u0663") == "123"
    assert normalize_arabic("\u06f2\u06f0\u06f2\u06f6") == "2026"


def test_whitespace_collapsed_and_empty_safe():
    assert normalize_arabic("  نجيب   محفوظ  ") == "نجيب محفوظ"
    assert normalize_arabic("") == ""
    assert normalize_arabic(None) == ""


def test_normalize_arabic_is_idempotent():
    once = normalize_arabic("أَحْمَد شَوْقِي")
    assert normalize_arabic(once) == once


# --- normalize_author -------------------------------------------------------

def test_same_author_across_spellings_and_scripts():
    mahfouz = normalize_author("نجيب محفوظ")
    assert mahfouz == normalize_author("نجيب محفوظ.")
    assert mahfouz == normalize_author("محفوظ، نجيب")
    assert mahfouz == normalize_author("Naguib Mahfouz")
    assert mahfouz == normalize_author("NAGIB MAHFUZ")
    assert mahfouz == normalize_author("د. نجيب محفوظ")


def test_different_authors_stay_apart():
    assert normalize_author("نجيب محفوظ") != normalize_author("أحمد خالد توفيق")
    assert normalize_author("مصطفى محمود") != normalize_author("محمد صادق")


def test_transliteration_handles_diacritics_and_articles():
    assert normalize_author("توفيق الحكيم") == normalize_author("Tawfiq al-Hakim")
    assert normalize_author("جمال الغيطاني") == normalize_author("Gamal al-Ghitani")
    assert normalize_author("إحسان عبد القدوس") == normalize_author("Ihsan Abdel Quddous")


def test_mixed_script_author_string():
    # Open Library stores "Youssef Zidan / يوسف زيدان" as one name.
    assert normalize_author("Youssef Zidan / يوسف زيدان") == normalize_author("يوسف زيدان")


def test_empty_author():
    assert normalize_author("") == ""
    assert normalize_author("...") == ""


def test_author_key_is_stable_and_lowercase_ascii():
    key = normalize_author("نجيب محفوظ")
    assert key.isascii()
    assert key == key.lower()
    assert " " in key  # two-name key


# --- publisher / title ------------------------------------------------------

def test_publisher_variants_collapse():
    shorouk = normalize_publisher("دار الشروق")
    assert shorouk == normalize_publisher("Dar El-Shorouk")
    assert shorouk == normalize_publisher("دار الشروق / Dar El-Shorouk")
    assert shorouk == normalize_publisher("DAR AL SHOROUK")
    assert shorouk != normalize_publisher("مكتبة مصر")


def test_title_key_ignores_punctuation_and_spacing():
    assert normalize_title("ملحمة الحرافيش") == normalize_title("ملحمة  الحرافيش!")
    assert normalize_title("أولاد حارتنا") == normalize_title("اولاد حارتنا")


def test_has_arabic():
    assert has_arabic("نجيب محفوظ")
    assert not has_arabic("Naguib Mahfouz")
