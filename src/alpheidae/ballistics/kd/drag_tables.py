"""CSV loader + module-level registry for KD drag tables.

A drag-table file is an image of the listing's M()/K() arrays
(Ballistics_Jurens_1984_Original.BAS:130-200), one array slot per row:

    # Free-form header comments (one per line, leading '#').
    slot,mach,kd
    0,0.3,0.0825        <- M(0) = 0.3 : K(0) = 0.0825
    1,0.5,0.0825
    ...
    36,2.5,0.111
    37,0,0              <- a slot the listing never assigns holds 0 (Applesoft)
    ...

Rows must run slot 0, 1, 2, ... with no number skipped, so a slot the
listing leaves unassigned has to be written out as `n,0,0`; it cannot be
dropped. Slots after the last row are unassigned too (the rest of DIM 50)
and are not written. `DragTable.cd_at` then runs the listing's own search
loop over these arrays - see its docstring for what that does at the KD8
hole, below the first anchor and above the last.

The loader is lazy + cached: first call to `load_drag_table(name)` parses
the CSV; subsequent calls return the cached DragTable.
"""

from __future__ import annotations

import csv
from functools import cache
from pathlib import Path

from pydantic import ValidationError

from alpheidae.ballistics.kd.models import BAS_DIM, DragTable
from alpheidae.data.packaging import data_root

_HEADER = ("slot", "mach", "kd")

# Sanity ceiling for a typed-in KD. The largest KD in any table Jurens
# published is ~0.39 (sphere); 2.0 only catches a misplaced decimal point.
_KD_PLAUSIBLE_MAX = 2.0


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

    Raises FileNotFoundError if the CSV does not exist; ValueError if the
    file is malformed (see `parse_drag_table_csv`).
    """
    return _load_canonical(name.upper())


@cache
def _load_canonical(canonical: str) -> DragTable:
    csv_path = _drag_table_dir() / f"{canonical.lower()}.csv"
    if not csv_path.exists():
        raise FileNotFoundError(
            f"drag table {canonical!r} not found at {csv_path}; "
            f"available: {available_tables()}"
        )
    return parse_drag_table_csv(csv_path, canonical)


def parse_drag_table_csv(csv_path: Path, name: str) -> DragTable:
    """Parse one `slot,mach,kd` file into a DragTable (uncached).

    Raises ValueError, naming the file and the row, when: the header is not
    `slot,mach,kd`; a row does not have three fields or a field is not a
    number; the slot numbers do not run 0, 1, 2, ... without a break; there
    are more than 51 rows (the listing's DIM 50); a KD is implausibly large;
    the file ends on an unassigned `n,0,0` row; or the arrays fail the
    DragTable consistency rules (Mach not increasing, a half-assigned slot,
    slots 0/1 unassigned).
    """
    citation_lines: list[str] = []
    mach: list[float] = []
    kd: list[float] = []
    header_seen = False

    with csv_path.open("r", newline="", encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.rstrip("\r\n")
            if not line.strip():
                continue
            if line.startswith("#"):
                citation_lines.append(line.lstrip("# ").rstrip())
                continue
            parts = [p.strip() for p in next(csv.reader([line]))]
            if not header_seen:
                if tuple(p.lower() for p in parts) != _HEADER:
                    raise ValueError(
                        f"{csv_path.name}: header must be {','.join(_HEADER)!r}, "
                        f"got {line!r}"
                    )
                header_seen = True
                continue
            if len(parts) != 3:
                raise ValueError(
                    f"{csv_path.name}: malformed row {line!r} (expected slot,mach,kd)"
                )
            try:
                slot = int(parts[0])
                m_val = float(parts[1])
                k_val = float(parts[2])
            except ValueError as e:
                raise ValueError(f"{csv_path.name}: bad number in row {line!r}: {e}") from e
            if slot != len(mach):
                raise ValueError(
                    f"{csv_path.name}: row {line!r} is slot {slot} but slot {len(mach)} "
                    f"is expected here; write an unassigned slot as '{len(mach)},0,0' "
                    f"rather than leaving it out"
                )
            if slot > BAS_DIM:
                raise ValueError(
                    f"{csv_path.name}: slot {slot} does not exist; the listing DIMs "
                    f"M({BAS_DIM})/K({BAS_DIM})"
                )
            if k_val > _KD_PLAUSIBLE_MAX:
                raise ValueError(
                    f"{csv_path.name}: KD {k_val} in row {line!r} is implausible "
                    f"(> {_KD_PLAUSIBLE_MAX})"
                )
            mach.append(m_val)
            kd.append(k_val)

    if not header_seen:
        raise ValueError(f"{csv_path.name}: no '{','.join(_HEADER)}' header row")
    if len(mach) < 2:
        raise ValueError(f"{csv_path.name}: drag table needs >= 2 slots, got {len(mach)}")
    if kd[-1] == 0:
        raise ValueError(
            f"{csv_path.name}: last row (slot {len(mach) - 1}) is unassigned; "
            f"trailing unassigned slots are implied by DIM {BAS_DIM} and are not written"
        )

    citation = " | ".join(citation_lines) if citation_lines else f"see {csv_path}"

    try:
        return DragTable(name=name, mach=tuple(mach), cd=tuple(kd), citation=citation)
    except ValidationError as e:
        reasons = "; ".join(str(err.get("msg", "invalid")) for err in e.errors())
        raise ValueError(f"{csv_path.name}: {reasons}") from e
