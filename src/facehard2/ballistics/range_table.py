"""Range-table interpolation and sweep helpers.

Two responsibilities:
  1. Look up V_strike and angle-of-fall (AoF) at a given range from a published
     BuOrd/Admiralty range table, with linear (default) or cubic-spline interp.
  2. Sweep a kernel over a range axis to feed the pen-vs-range chart.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from facehard2.data.models import RangeTable, RangeTableRow


@dataclass(frozen=True, slots=True)
class BallisticLookup:
    """Result of a range-table lookup."""

    range_yd: float
    vstrike_fps: float
    aof_deg: float
    interpolation: str            # "linear" | "cubic" | "exact" | "extrapolated"
    near_max_range: bool          # True if range is in upper 10% of table
    audit: list[str]


@dataclass(frozen=True, slots=True)
class RangeTableMiss:
    """Returned when the requested range is outside the table's coverage."""

    reason: str                   # "below table" | "above max range"
    range_yd: float
    table_min: float
    table_max: float


def lookup(
    table: RangeTable,
    range_yd: float,
    method: str = "linear",
    extrapolate: bool = False,
) -> BallisticLookup | RangeTableMiss:
    """Interpolate V_strike and AoF at the given range from a sorted range table.

    Methods:
      - "linear": linear interp between bracketing rows (default; fastest).
      - "cubic": Catmull-Rom-like cubic spline using 4 surrounding rows when
        available; falls back to linear at table endpoints.

    If `extrapolate=False` (default), out-of-table queries return RangeTableMiss.
    """
    rows = list(table.rows)
    if not rows:
        return RangeTableMiss(reason="empty table", range_yd=range_yd,
                              table_min=0.0, table_max=0.0)
    rmin = rows[0].range_yd
    rmax = rows[-1].range_yd

    if range_yd < rmin and not extrapolate:
        return RangeTableMiss(reason="below table", range_yd=range_yd,
                              table_min=rmin, table_max=rmax)
    if range_yd > rmax and not extrapolate:
        return RangeTableMiss(reason="above max range", range_yd=range_yd,
                              table_min=rmin, table_max=rmax)

    near_max = range_yd > rmin + 0.9 * (rmax - rmin)
    audit: list[str] = []

    # Exact-match fast path
    for row in rows:
        if abs(row.range_yd - range_yd) < 1e-9:
            return BallisticLookup(
                range_yd=range_yd,
                vstrike_fps=row.vstrike_fps,
                aof_deg=row.aof_deg,
                interpolation="exact",
                near_max_range=near_max,
                audit=audit,
            )

    # Find bracketing indices
    i_below = 0
    for i, row in enumerate(rows):
        if row.range_yd <= range_yd:
            i_below = i
        else:
            break
    i_above = min(i_below + 1, len(rows) - 1)
    r_below = rows[i_below]
    r_above = rows[i_above]

    if method == "linear" or i_below + 2 >= len(rows) or i_below < 1:
        # Linear: bracket-row interpolation
        span = r_above.range_yd - r_below.range_yd
        if span == 0:
            v_strike = r_below.vstrike_fps
            aof = r_below.aof_deg
        else:
            frac = (range_yd - r_below.range_yd) / span
            v_strike = r_below.vstrike_fps + frac * (r_above.vstrike_fps - r_below.vstrike_fps)
            aof = r_below.aof_deg + frac * (r_above.aof_deg - r_below.aof_deg)
        if near_max:
            audit.append(
                f"NOTE: range {range_yd:.0f} yd is in upper 10% of table "
                f"({rmax:.0f} yd max); AoF curves steeply here, consider cubic interp"
            )
        return BallisticLookup(
            range_yd=range_yd, vstrike_fps=v_strike, aof_deg=aof,
            interpolation="linear" if method == "linear" else "linear (cubic fallback)",
            near_max_range=near_max, audit=audit,
        )

    # Cubic Catmull-Rom across 4 rows (i-1, i, i+1, i+2)
    p0 = rows[i_below - 1]
    p1 = rows[i_below]
    p2 = rows[i_below + 1]
    p3 = rows[i_below + 2]
    span = p2.range_yd - p1.range_yd
    t = 0.0 if span == 0 else (range_yd - p1.range_yd) / span

    def _catmull(y0: float, y1: float, y2: float, y3: float, t: float) -> float:
        # Standard Catmull-Rom interpolation in [p1, p2]
        t2 = t * t
        t3 = t2 * t
        return 0.5 * (
            (2 * y1)
            + (-y0 + y2) * t
            + (2 * y0 - 5 * y1 + 4 * y2 - y3) * t2
            + (-y0 + 3 * y1 - 3 * y2 + y3) * t3
        )

    v_strike = _catmull(p0.vstrike_fps, p1.vstrike_fps, p2.vstrike_fps, p3.vstrike_fps, t)
    aof = _catmull(p0.aof_deg, p1.aof_deg, p2.aof_deg, p3.aof_deg, t)
    return BallisticLookup(
        range_yd=range_yd, vstrike_fps=v_strike, aof_deg=aof,
        interpolation="cubic",
        near_max_range=near_max, audit=audit,
    )


# ----- Sweep for pen-vs-range chart -----------------------------------------


@dataclass(frozen=True, slots=True)
class SweepPoint:
    """One (range, V_strike, AoF, NBL, HBL) point for the chart."""

    range_yd: float
    vstrike_fps: float
    aof_deg: float
    nbl_fps: float | None
    hbl_fps: float | None
    refused: bool
    refusal_reason: str | None


def sweep_range(
    table: RangeTable,
    ranges_yd: Iterable[float],
    build_inputs: Callable[[BallisticLookup], object],
    compute: Callable[[object], object],
    method: str = "linear",
) -> list[SweepPoint]:
    """Run `compute(build_inputs(lookup))` across each range and collect Result.

    `build_inputs` takes a BallisticLookup and returns whatever the kernel
    accepts (typically ShotInputs). `compute` takes that and returns Result
    or BoundedResult. Out-of-table ranges produce SweepPoint with refused=True.
    """
    out: list[SweepPoint] = []
    for r in ranges_yd:
        result = lookup(table, r, method=method)
        if isinstance(result, RangeTableMiss):
            out.append(SweepPoint(
                range_yd=r, vstrike_fps=float("nan"), aof_deg=float("nan"),
                nbl_fps=None, hbl_fps=None,
                refused=True, refusal_reason=result.reason,
            ))
            continue
        try:
            inputs_obj = build_inputs(result)
            kresult = compute(inputs_obj)
            # Duck-type: Result has naval_limit_fps; BoundedResult has nbl_low/high
            if hasattr(kresult, "naval_limit_fps"):
                nbl = float(kresult.naval_limit_fps)
                hbl = float(kresult.holing_limit_fps)
                refused = False
                reason = None
            else:
                nbl = None  # bounded result — skip on chart
                hbl = None
                refused = True
                reason = "unsourced PQF (bounded result)"
        except (ValueError, NotImplementedError) as e:
            nbl = None
            hbl = None
            refused = True
            reason = str(e)
        out.append(SweepPoint(
            range_yd=r, vstrike_fps=result.vstrike_fps, aof_deg=result.aof_deg,
            nbl_fps=nbl, hbl_fps=hbl,
            refused=refused, refusal_reason=reason,
        ))
    return out
