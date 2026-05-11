"""CSV loader + module-level registry for KD drag tables.

CSV format (see data/drag_tables/*.csv):

    # Free-form header comments (one per line, leading '#').
    mach,cd
    0.5,0.0825
    0.7,0.0825
    ...

The loader is lazy + cached: first call to `load_drag_table(name)`
parses the CSV; subsequent calls return the cached DragTable.
"""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from alpheidae.ballistics.kd.models import DragTable
from alpheidae.data.packaging import data_root


def _drag_table_dir() -> Path:
    return data_root() / "drag_tables"


def available_tables() -> list[str]:
    """Return the names of all CSV-backed drag tables (uppercase, alphabetical)."""
    d = _drag_table_dir()
    if not d.is_dir():
        return []
    return sorted(p.stem.upper() for p in d.glob("*.csv"))


def load_drag_table(name: str) -> DragTable:
    """Load a drag table by name (case-insensitive: 'kd8' = 'KD8').

    Raises FileNotFoundError if the CSV does not exist; ValueError if
    the table is malformed (non-monotonic Mach axis, NaN values, etc.).
    """
    return _load_canonical(name.upper())


@lru_cache(maxsize=None)
def _load_canonical(canonical: str) -> DragTable:
    csv_path = _drag_table_dir() / f"{canonical.lower()}.csv"
    if not csv_path.exists():
        raise FileNotFoundError(
            f"drag table {canonical!r} not found at {csv_path}; "
            f"available: {available_tables()}"
        )

    citation_lines: list[str] = []
    mach: list[float] = []
    cd: list[float] = []

    with csv_path.open("r", newline="", encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.rstrip("\r\n")
            if not line:
                continue
            if line.startswith("#"):
                citation_lines.append(line.lstrip("# ").rstrip())
                continue
            # First non-comment row is the header
            if not mach and line.lower().startswith("mach"):
                continue
            parts = list(csv.reader([line]))[0]
            if len(parts) != 2:
                raise ValueError(
                    f"{csv_path.name}: malformed row {line!r} (expected 2 columns)"
                )
            try:
                m_val = float(parts[0])
                cd_val = float(parts[1])
            except ValueError as e:
                raise ValueError(f"{csv_path.name}: bad number in row {line!r}: {e}") from e
            mach.append(m_val)
            cd.append(cd_val)

    if len(mach) < 2:
        raise ValueError(f"{csv_path.name}: drag table needs >= 2 rows, got {len(mach)}")

    # Monotonic Mach axis required for the linear-interp scan
    for i in range(1, len(mach)):
        if mach[i] <= mach[i - 1]:
            raise ValueError(
                f"{csv_path.name}: Mach axis not strictly increasing at row {i}: "
                f"{mach[i - 1]} -> {mach[i]}"
            )
    for i, c in enumerate(cd):
        if c <= 0 or c > 2.0:  # paranoia: real-world Cd is ~0.04..0.4
            raise ValueError(
                f"{csv_path.name}: Cd out of plausible range at row {i}: {c}"
            )

    citation = " | ".join(citation_lines) if citation_lines else f"see {csv_path}"

    return DragTable(
        name=canonical,
        mach=tuple(mach),
        cd=tuple(cd),
        citation=citation,
    )
