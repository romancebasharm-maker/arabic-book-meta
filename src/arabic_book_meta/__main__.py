"""Allow ``python -m arabic_book_meta``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
