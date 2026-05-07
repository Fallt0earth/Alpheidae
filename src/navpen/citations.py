"""Citation model. Every numeric field traceable to a source carries this type."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any


@dataclass(frozen=True, slots=True)
class Citation:
    """A single source attribution.

    Attributes:
        source: Human-readable citation, e.g. "Okun, Hstfrmla.php §IV.A".
        url: Optional URL where the source can be found.
        retrieved: Date the URL was last verified, if known.
        notes: Optional caveats (e.g. "Okun has revised this; see kbismarck thread").
    """

    source: str
    url: str | None = None
    retrieved: date | None = None
    notes: str | None = None

    @classmethod
    def from_yaml(cls, data: dict[str, Any]) -> Citation:
        """Build from a parsed YAML dict (handles missing keys gracefully)."""
        retrieved_raw = data.get("retrieved")
        if retrieved_raw is None:
            retrieved: date | None = None
        elif isinstance(retrieved_raw, date):
            retrieved = retrieved_raw
        else:
            retrieved = date.fromisoformat(str(retrieved_raw))
        return cls(
            source=str(data["source"]),
            url=data.get("url"),
            retrieved=retrieved,
            notes=data.get("notes"),
        )

    def to_text(self) -> str:
        """Single-line plain-text form for audit logs."""
        parts = [self.source]
        if self.url:
            parts.append(f"<{self.url}>")
        if self.retrieved:
            parts.append(f"(retr. {self.retrieved.isoformat()})")
        return " ".join(parts)


@dataclass(frozen=True, slots=True)
class CitedValue:
    """A scalar (or other simple) value bundled with its provenance.

    Used inside data records where the value itself is the primary content but the
    source needs to ride along into the runtime Result for audit display.
    """

    value: Any
    sources: tuple[Citation, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        # Normalize sources to a tuple even if a list was passed
        if not isinstance(self.sources, tuple):
            object.__setattr__(self, "sources", tuple(self.sources))


def merge_citations(*groups: list[Citation] | tuple[Citation, ...]) -> list[Citation]:
    """De-duplicate citations across multiple groups, preserving first-seen order."""
    seen: set[tuple[str, str | None]] = set()
    out: list[Citation] = []
    for group in groups:
        for c in group:
            key = (c.source, c.url)
            if key in seen:
                continue
            seen.add(key)
            out.append(c)
    return out
