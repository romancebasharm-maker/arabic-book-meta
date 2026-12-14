"""A tiny JSON cache so repeat lookups never hit the network twice.

One file, one JSON object, written atomically. Keys look like
``openlibrary:9789770930847``. Hits live for ``ttl`` seconds, misses for
``miss_ttl`` (a book that is not in a catalogue today may be there next
month, so misses expire sooner).
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Optional

__all__ = ["JsonCache", "default_cache_path"]

CACHE_VERSION = 1
DEFAULT_TTL = 30 * 24 * 3600  # 30 days
DEFAULT_MISS_TTL = 24 * 3600  # 1 day


def default_cache_path() -> Path:
    override = os.environ.get("ARABIC_BOOK_META_CACHE")
    if override:
        return Path(override).expanduser()
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base).expanduser() if base else Path.home() / ".cache"
    return root / "arabic-book-meta" / "cache.json"


class JsonCache:
    """Bounded, TTL-based JSON cache. Safe to construct with ``enabled=False``."""

    def __init__(
        self,
        path: Optional[os.PathLike | str] = None,
        *,
        ttl: int = DEFAULT_TTL,
        miss_ttl: int = DEFAULT_MISS_TTL,
        enabled: bool = True,
        max_entries: int = 5000,
        clock=time.time,
    ) -> None:
        self.path = Path(path) if path is not None else default_cache_path()
        self.ttl = ttl
        self.miss_ttl = miss_ttl
        self.enabled = enabled
        self.max_entries = max_entries
        self._clock = clock
        self._data: Optional[Dict[str, Any]] = None
        self.hits = 0
        self.misses = 0

    # -- storage -----------------------------------------------------------
    def _load(self) -> Dict[str, Any]:
        if self._data is not None:
            return self._data
        data: Dict[str, Any] = {"version": CACHE_VERSION, "entries": {}}
        if self.enabled and self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and isinstance(loaded.get("entries"), dict):
                    data = loaded
                    data["version"] = loaded.get("version", CACHE_VERSION)
            except (ValueError, OSError):
                data = {"version": CACHE_VERSION, "entries": {}}
        self._data = data
        return data

    def _save(self) -> None:
        if not self.enabled:
            return
        data = self._load()
        entries = data["entries"]
        if len(entries) > self.max_entries:
            # Drop the least recently written entries.
            ordered = sorted(entries.items(), key=lambda kv: kv[1].get("stored_at", 0))
            for key, _ in ordered[: len(entries) - self.max_entries]:
                entries.pop(key, None)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=str(self.path.parent), delete=False, suffix=".tmp"
        )
        try:
            json.dump(data, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        finally:
            handle.close()
        os.replace(handle.name, self.path)

    # -- public API --------------------------------------------------------
    def get(self, key: str) -> Optional[Dict[str, Any]]:
        """Return the cached value, or ``None`` when absent or expired."""
        if not self.enabled:
            self.misses += 1
            return None
        entry = self._load()["entries"].get(key)
        if not entry:
            self.misses += 1
            return None
        age = self._clock() - float(entry.get("stored_at", 0))
        ttl = self.miss_ttl if entry.get("miss") else self.ttl
        if age > ttl:
            self._load()["entries"].pop(key, None)
            self.misses += 1
            return None
        self.hits += 1
        return entry.get("value")

    def set(self, key: str, value: Optional[Dict[str, Any]], *, ttl: Optional[int] = None) -> None:
        """Store ``value``; ``None`` records a miss with the shorter TTL."""
        if not self.enabled:
            return
        self._load()["entries"][key] = {
            "stored_at": self._clock(),
            "miss": value is None,
            "value": value,
            "ttl": ttl if ttl is not None else self.ttl,
        }
        self._save()

    def delete(self, key: str) -> None:
        if self._load()["entries"].pop(key, None) is not None:
            self._save()

    def clear(self) -> None:
        self._data = {"version": CACHE_VERSION, "entries": {}}
        self._save()

    def __len__(self) -> int:
        return len(self._load()["entries"])

    def __contains__(self, key: str) -> bool:
        return self.get(key) is not None

    def stats(self) -> Dict[str, Any]:
        return {
            "path": str(self.path),
            "enabled": self.enabled,
            "entries": len(self._load()["entries"]) if self.enabled else 0,
            "hits": self.hits,
            "misses": self.misses,
        }
