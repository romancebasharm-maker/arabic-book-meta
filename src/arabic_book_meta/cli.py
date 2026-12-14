"""Command line interface: ``python -m arabic_book_meta <isbn>``."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict, List, Optional

from . import __version__
from .cache import JsonCache, default_cache_path
from .fetcher import DEFAULT_SOURCES, BookNotFound, FetchFailed, fetch
from .normalize import normalize_arabic, normalize_author, normalize_publisher, normalize_title


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="arabic-book-meta",
        description="Fetch and normalize Arabic book metadata by ISBN.",
        epilog="examples:\n"
        "  python -m arabic_book_meta 9789770930847\n"
        "  python -m arabic_book_meta 9789770930847 9789770950685 --refresh\n"
        "  python -m arabic_book_meta --normalize-author \"نجيب محفوظ\"\n"
        "  python -m arabic_book_meta --normalize-text \"أَحْمَد  شَوْقِي\"\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("isbn", nargs="*", help="one or more ISBN-10 / ISBN-13 values")
    parser.add_argument("--sources", default=",".join(DEFAULT_SOURCES),
                        help=f"comma separated source order (default: {','.join(DEFAULT_SOURCES)})")
    parser.add_argument("--no-cache", action="store_true", help="do not read or write the local cache")
    parser.add_argument("--refresh", action="store_true", help="ignore cached values, refetch, and update them")
    parser.add_argument("--cache-file", default=None, help=f"cache path (default: {default_cache_path()})")
    parser.add_argument("--cache-ttl", type=int, default=None, metavar="DAYS",
                        help="how long cached records stay fresh (default: 30 days)")
    parser.add_argument("--no-cover-check", action="store_true",
                        help="skip the HEAD request that verifies cover URLs exist")
    parser.add_argument("--indent", type=int, default=2, help="JSON indent (default: 2)")
    parser.add_argument("--normalize-author", metavar="NAME", help="print the author identity key for NAME")
    parser.add_argument("--normalize-publisher", metavar="NAME", help="print the publisher key for NAME")
    parser.add_argument("--normalize-title", metavar="TEXT", help="print the normalized title for TEXT")
    parser.add_argument("--normalize-text", metavar="TEXT", help="print normalize_arabic(TEXT)")
    parser.add_argument("--version", action="version", version=f"arabic-book-meta {__version__}")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    indent = args.indent if args.indent and args.indent > 0 else None

    if args.normalize_author is not None:
        print(json.dumps({"input": args.normalize_author,
                          "key": normalize_author(args.normalize_author)},
                         ensure_ascii=False, indent=indent))
        return 0
    if args.normalize_publisher is not None:
        print(json.dumps({"input": args.normalize_publisher,
                          "key": normalize_publisher(args.normalize_publisher)},
                         ensure_ascii=False, indent=indent))
        return 0
    if args.normalize_title is not None:
        print(json.dumps({"input": args.normalize_title,
                          "key": normalize_title(args.normalize_title)},
                         ensure_ascii=False, indent=indent))
        return 0
    if args.normalize_text is not None:
        print(json.dumps({"input": args.normalize_text,
                          "key": normalize_arabic(args.normalize_text)},
                         ensure_ascii=False, indent=indent))
        return 0

    if not args.isbn:
        build_parser().print_help(sys.stderr)
        return 2

    cache = JsonCache(
        path=args.cache_file,
        enabled=not args.no_cache,
        **({"ttl": args.cache_ttl * 86400} if args.cache_ttl else {}),
    )
    sources = [name.strip() for name in args.sources.split(",") if name.strip()]

    results: List[Dict[str, Any]] = []
    exit_code = 0
    for isbn in args.isbn:
        try:
            record = fetch(
                isbn,
                sources=sources,
                use_cache=not args.no_cache,
                refresh=args.refresh,
                cache=cache,
                verify_cover=not args.no_cover_check,
            )
            results.append(record.to_dict())
        except (BookNotFound, FetchFailed) as exc:
            exit_code = 1
            results.append({
                "isbn": isbn,
                "found": False,
                "error": str(exc),
                "sources": getattr(exc, "notes", []),
            })
        except ValueError as exc:  # bad ISBN
            exit_code = 1
            results.append({"isbn": isbn, "found": False, "error": str(exc)})

    payload: Any = results[0] if len(results) == 1 else results
    print(json.dumps(payload, ensure_ascii=False, indent=indent))
    return exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
