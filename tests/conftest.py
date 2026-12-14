"""Shared fixtures.

Live tests hit Google Books and Open Library for real. Set
``ARABIC_BOOK_META_OFFLINE=1`` (or run ``pytest -m "not live"``) to skip them.
"""

from __future__ import annotations

import os

import pytest

LIVE = os.environ.get("ARABIC_BOOK_META_OFFLINE") != "1"


def pytest_collection_modifyitems(config, items):
    if LIVE:
        return
    skip = pytest.mark.skip(reason="ARABIC_BOOK_META_OFFLINE=1")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)
