"""Plain data containers shared by the sources, the merge step and the CLI."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class SourceRecord:
    """What one upstream catalogue said about one ISBN.

    Sources fill only the fields they know; missing means ``None`` (or an
    empty list), never a guess.
    """

    source: str
    isbn13: str
    title: Optional[str] = None
    subtitle: Optional[str] = None
    authors: List[str] = field(default_factory=list)
    publishers: List[str] = field(default_factory=list)
    publish_year: Optional[int] = None
    publish_date: Optional[str] = None
    language: Optional[str] = None
    description: Optional[str] = None
    cover_url: Optional[str] = None
    cover_rank: int = 0
    page_count: Optional[int] = None
    subjects: List[str] = field(default_factory=list)
    source_url: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SourceRecord":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class BookRecord:
    """The merged record returned to callers."""

    isbn13: str
    isbn10: Optional[str] = None
    title: Optional[str] = None
    subtitle: Optional[str] = None
    authors: List[str] = field(default_factory=list)
    author_keys: List[str] = field(default_factory=list)
    publishers: List[str] = field(default_factory=list)
    publisher_keys: List[str] = field(default_factory=list)
    publish_year: Optional[int] = None
    publish_date: Optional[str] = None
    language: Optional[str] = None
    description: Optional[str] = None
    cover_url: Optional[str] = None
    cover_source: Optional[str] = None
    page_count: Optional[int] = None
    subjects: List[str] = field(default_factory=list)
    sources: List[Dict[str, Any]] = field(default_factory=list)
    found: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    # Convenience accessors -------------------------------------------------
    @property
    def primary_author(self) -> Optional[str]:
        return self.authors[0] if self.authors else None

    @property
    def primary_publisher(self) -> Optional[str]:
        return self.publishers[0] if self.publishers else None
