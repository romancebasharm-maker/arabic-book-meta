# arabic-book-meta

Arabic book metadata by ISBN: title, authors, publisher, year, cover, language and
description, pulled from Google Books and Open Library, merged, and cleaned up with
normalization that actually understands Arabic spelling.

The problem it solves: Arabic book data is a mess. One author appears as
`نجيب محفوظ`, `نجيب محفوظ.` and `Naguib Mahfouz`. One publisher appears as
`دار الشروق`, `Dar El-Shorouk` and `DAR AL SHOROUK`. Covers are missing. ISBNs
arrive with Arabic-Indic digits, hyphens, or an `ISBN:` prefix. This library turns
that noise into one record with one identity key per author and per imprint.

Pure standard library. No dependencies. Python 3.9+.

---

## Install

```bash
git clone https://github.com/romancebasharm-maker/arabic-book-meta.git
cd arabic-book-meta
pip install .
```

For development:

```bash
pip install -e ".[test]"
```

Not on PyPI yet; install from the repository.

## Command line

```bash
python -m arabic_book_meta 9789776541054
```

```json
{
  "isbn13": "9789776541054",
  "isbn10": "9776541054",
  "title": "أماريتا",
  "subtitle": null,
  "authors": ["عمرو عبد الحميد"],
  "author_keys": ["bd hmd mr"],
  "publishers": ["عصير الكتب"],
  "publisher_keys": ["ktb sr"],
  "publish_year": 2016,
  "publish_date": "Apr 11, 2016",
  "language": null,
  "description": null,
  "cover_url": "https://covers.openlibrary.org/b/id/10860011-L.jpg",
  "cover_source": "openlibrary",
  "page_count": 324,
  "subjects": [],
  "sources": [
    {"source": "openlibrary", "found": true, "url": "https://openlibrary.org/isbn/9789776541054", "cover": true},
    {"source": "google_books", "found": false, "error": "Quota exceeded ...", "status": 429}
  ],
  "found": true
}
```

Several ISBNs at once, and the normalization helpers:

```bash
python -m arabic_book_meta 9789770930847 9789770950685 --refresh
python -m arabic_book_meta --normalize-author "Naguib Mahfouz"
python -m arabic_book_meta --normalize-publisher "دار الشروق"
python -m arabic_book_meta --normalize-text "أَحْمَد  شَوْقِي"
```

Options: `--sources google_books,openlibrary`, `--no-cache`, `--refresh`,
`--cache-file PATH`, `--cache-ttl DAYS`, `--no-cover-check`, `--indent N`.

Exit code is `0` when the ISBN resolved and `1` when it did not; the JSON body
carries the reason either way.

## Python API

```python
from arabic_book_meta import fetch, normalize_author, normalize_arabic

book = fetch("9789776541054")
print(book.title)            # أماريتا
print(book.authors)          # ['عمرو عبد الحميد']
print(book.publishers)       # ['عصير الكتب']
print(book.publish_year)     # 2016
print(book.cover_url)        # https://covers.openlibrary.org/b/id/10860011-L.jpg
print(book.author_keys)      # ['bd hmd mr']

normalize_author("نجيب محفوظ") == normalize_author("Naguib Mahfouz")   # True
normalize_arabic("أَحْمَد")                                            # 'احمد'
```

`fetch()` raises `BookNotFound` when no catalogue knows the ISBN, and `FetchFailed`
when every catalogue was unreachable (quota, network). A partial failure is not an
exception: the record's `sources` list says which source failed and why.

Useful parameters:

```python
fetch("9789776541054",
      sources=["openlibrary"],      # skip Google Books
      use_cache=True,               # default; JSON cache on disk
      refresh=False,                # True: ignore cached values and refetch
      verify_cover=True,            # HEAD-check the cover URL so it never 404s
      timeout=20.0)
```

## What normalization does

| Input | Output | Rule |
| --- | --- | --- |
| `أحمد إبراهيم آدم` | `احمد ابراهيم ادم` | أ إ آ ٱ → ا |
| `مدرسة` | `مدرسه` | ة → ه |
| `مصطفى` | `مصطفي` | ى → ي |
| `أَحْمَد` | `احمد` | tashkeel removed |
| `مـــحـــمــود` | `محمود` | tatweel removed |
| `١٢٣` / `۱۲۳` | `123` | Arabic-Indic and Persian digits → ASCII |

`normalize_author()` goes further and produces one key for one person, across
spellings and scripts:

```python
normalize_author("نجيب محفوظ")        # 'mhfz njb'
normalize_author("نجيب محفوظ.")       # 'mhfz njb'
normalize_author("محفوظ، نجيب")       # 'mhfz njb'
normalize_author("Naguib Mahfouz")    # 'mhfz njb'
normalize_author("توفيق الحكيم") == normalize_author("Tawfiq al-Hakim")     # True
normalize_author("إحسان عبد القدوس") == normalize_author("Ihsan Abdel Quddous")  # True
```

How: Arabic is transliterated to loose Latin, then both sides drop vowels and fold
the consonants that different spelling systems render differently (ج as *j* or *g*,
ق as *q* or *k*, ط as *t*, ذ/ظ as *z*, p → b, v → f), honorifics and the definite
article are removed, and the remaining consonant skeleton is sorted, so word order
does not matter either. It is a dedupe key, not a display name: keep the original
string for anything a human reads. Keys are fuzzy on purpose, so two different
people with very similar short names can collide; that is the trade you accept for
matching `Naguib Mahfouz` to `نجيب محفوظ`.

`normalize_publisher()` uses the same machinery, so `دار الشروق`,
`Dar El-Shorouk` and `دار الشروق / Dar El-Shorouk` collapse to one key.
`normalize_title()` gives a comparison key for titles.

## Sources and merging

Two sources, queried in this order, each cached separately:

- **Google Books** - `https://www.googleapis.com/books/v1/volumes?q=isbn:...`
- **Open Library** - `https://openlibrary.org/isbn/<isbn>.json` plus the author and
  work records it points at, and the work-level search index when the edition
  record is thin

Merge rules (documented in `merge.py`, tested in `tests/test_merge.py`):

- **title** - an Arabic-script title beats a transliterated one; otherwise the
  higher-priority source wins, otherwise the longer string.
- **authors / publishers** - union in priority order, deduplicated by identity key,
  keeping the Arabic spelling for display.
- **cover** - the biggest verified image wins (Google's original scan, then
  Open Library's `-L`, then `-M`), and the URL is HEAD-checked so it never 404s.
- **description** - the longest non-empty text.
- **language** - `ar` if any source says Arabic.
- **year / date / page count** - first source that has the field.

Missing stays missing. If Open Library's edition record has no publisher, the
record has no publisher: the library does not borrow an imprint from another
edition of the same work, and does not guess a language from the title script.

### Google Books quota

The Google Books endpoint works without a key but shares one global anonymous
quota, which does run dry. When that happens the adapter reports
`"found": false` with `"status": 429` and a reason in the record's `sources` list,
and the merge continues with Open Library. The same applies in the other
direction if Open Library is down.

To use your own quota:

```bash
export GOOGLE_BOOKS_API_KEY="..."
```

## Cache and rate limits

- JSON cache at `~/.cache/arabic-book-meta/cache.json` (override with
  `--cache-file` or `ARABIC_BOOK_META_CACHE`), written atomically, bounded to 5000
  entries. Hits last 30 days, misses 1 day. Set `ARABIC_BOOK_META_NO_CACHE=1` or
  pass `--no-cache` to disable.
- Requests are spaced per host (0.5s for `openlibrary.org`, 0.2s for
  `www.googleapis.com` and `covers.openlibrary.org`), so a batch of lookups stays
  polite. `Retry-After` is honoured on 429, with bounded retries; a daily quota
  error is treated as permanent instead of being retried in a loop.

## Tests

```bash
pytest                  # 84 tests, live tests included
pytest -m "not live"    # 54 offline tests, no network
```

The live suite is the part that matters for this domain: it looks up 11 real
Egyptian ISBNs (نجيب محفوظ, أحمد خالد توفيق, يوسف زيدان, أحمد مراد,
عمرو عبد الحميد, مصطفى محمود, رضوى عاشور, إحسان عبد القدوس) from دار الشروق,
مكتبة مصر, عصير الكتب and المصرية اللبنانية, and asserts that a title, an author
identity key, a publisher, a year and (for 8+) a working cover URL actually come
back. Offline tests cover ISBN checksums, normalization, the merge rules, the cache
TTL behaviour, retry/quota handling and the fetch orchestration with fake sources.

## Limitations

- Coverage of Arabic ISBNs in both catalogues is uneven. Egyptian editions
  imported from bulk scans often have a title and author but no publisher, no
  description and no language. Those fields come back `null`.
- The Google Books anonymous quota is frequently exhausted; expect Open Library to
  be the working source most of the time.
- The author key is a fuzzy identity, not a name authority record. For production
  author disambiguation, feed the keys into your own registry.
- No Arabic-language source (e.g. a national library) is queried yet. That is the
  obvious next source to add.

## Contributing

Issues and pull requests are welcome, especially: more Arabic-language sources,
better transliteration edge cases, and real ISBNs that come back empty so they can
become test cases.

```bash
pip install -e ".[test]"
pytest -m "not live"     # fast loop
pytest                   # before you open a PR
```

## License

MIT. See [LICENSE](LICENSE).

---

# بالعربي

**arabic-book-meta** مكتبة بايثون لبيانات الكتب العربية عن طريق ISBN: العنوان،
المؤلفون، الناشر، السنة، الغلاف، اللغة، والوصف، من Google Books وOpen Library،
مع دمج النتائج وتطبيع عربي حقيقي.

المشكلة اللي بتحلّها: بيانات الكتب العربية فوضى. المؤلف الواحد بيظهر
`نجيب محفوظ` و`نجيب محفوظ.` و`Naguib Mahfouz`، والناشر الواحد بيظهر
`دار الشروق` و`Dar El-Shorouk`، والأغلفة ناقصة، والـISBN بييجي بأرقام هندية
أو بشرطات أو بكلمة `ISBN:`.

## التثبيت

```bash
git clone https://github.com/romancebasharm-maker/arabic-book-meta.git
cd arabic-book-meta
pip install .
```

مفيش اعتماديات خارجية، بايثون ٣.٩ وأحدث. (المكتبة مش على PyPI لسه، ثبّتها من المستودع.)

## الاستخدام

```bash
python -m arabic_book_meta 9789776541054        # يطبع JSON
python -m arabic_book_meta 9789770930847 9789770950685
python -m arabic_book_meta --normalize-author "Naguib Mahfouz"
```

```python
from arabic_book_meta import fetch, normalize_author

book = fetch("9789776541054")
print(book.title, book.authors, book.publishers, book.publish_year, book.cover_url)

normalize_author("نجيب محفوظ") == normalize_author("Naguib Mahfouz")  # True
```

## التطبيع

- توحيد الألف: أ إ آ ٱ ← ا
- التاء المربوطة ← ه، الألف المقصورة ← ي
- شيل التشكيل والتطويل
- الأرقام العربية/الهندية ← أرقام إنجليزية
- `normalize_author()` ترجّع مفتاح واحد للمؤلف الواحد مهما اختلفت طريقة كتابته
  بالعربي أو بالإنجليزي (مثال: `نجيب محفوظ` و`Naguib Mahfouz` ← `mhfz njb`)
- `normalize_publisher()` بتوحّد أسماء الناشرين، و`normalize_title()` بتدي مفتاح
  مقارنة للعناوين

## المصادر والدمج

المصدران بيتسألوا بالترتيب (Google Books ثم Open Library)، وكل مصدر بيتخزن في
الكاش لوحده. عند الدمج: العنوان العربي بيكسب على المنقول بحروف لاتينية،
المؤلفون والناشرون بيتوحّدوا بمفتاح واحد مع الاحتفاظ بالكتابة العربية، وأكبر
غلاف متاح بيكسب بعد التأكد إن رابطه شغال فعلًا. الحقول الناقصة تفضل ناقصة: لو
سجل الطبعة مش فيه ناشر، النتيجة مش هتخترع ناشر من طبعة تانية.

حصة Google Books المجانية من غير مفتاح بتخلص بسرعة؛ ساعتها النتيجة بتقول
`"found": false` مع `"status": 429` في قائمة `sources`، والدمج بيكمل بـOpen
Library. لو عندك مفتاح: `export GOOGLE_BOOKS_API_KEY="..."`.

## الكاش والحدود

كاش JSON في `~/.cache/arabic-book-meta/cache.json` (٣٠ يوم للنتائج، يوم للنتائج
الفاضية)، وتباعد بين الطلبات لكل خدمة (٠.٥ ثانية لـOpen Library) عشان منضربش
الـAPI كل مرة ومنزعّجش الخدمات.

## الاختبارات

```bash
pytest                  # ٨٤ اختبار، منها اختبارات حقيقية على الشبكة
pytest -m "not live"    # ٥٤ اختبار من غير شبكة
```

اختبارات الشبكة بتجيب ١١ كتاب مصري حقيقي (نجيب محفوظ، أحمد خالد توفيق، يوسف
زيدان، أحمد مراد، عمرو عبد الحميد، مصطفى محمود، رضوى عاشور، إحسان عبد القدوس)
من دور نشر مصرية، وبتتأكد إن العنوان والمؤلف والناشر والسنة والغلاف راجعين فعلًا.

## الترخيص

MIT، شوف ملف [LICENSE](LICENSE).
