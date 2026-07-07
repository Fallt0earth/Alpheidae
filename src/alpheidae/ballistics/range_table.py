"""Range-table interpolation and sweep helpers.

Two responsibilities:
  1. Look up V_strike and angle-of-fall (AoF) at a given range from a published
     BuOrd/Admiralty range table, with linear (default) or cubic-spline interp.
  2. Sweep a kernel over a range axis to feed the pen-vs-range chart.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Iterable

from alpheidae.calc.result import Applicability
from alpheidae.data.models import RangeTable, RangeTableRow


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
    extrapolating = range_yd < rmin or range_yd > rmax
    audit: list[str] = []
    if extrapolating:
        audit.append(
            f"WARNING: range {range_yd:.0f} yd is outside the table "
            f"[{rmin:.0f}, {rmax:.0f}]; value linearly extrapolated from the "
            "two end rows"
        )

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
    if range_yd > rmax and len(rows) >= 2:
        # Above table max the scan runs off the end (i_below = len-1, span 0,
        # silently clamping to the last row). Extrapolate from the last two
        # rows instead, symmetric with the below-min leg.
        i_below = len(rows) - 2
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
        if extrapolating:
            interp_label = "extrapolated"
        elif method == "linear":
            interp_label = "linear"
        else:
            interp_label = "linear (cubic fallback)"
        return BallisticLookup(
            range_yd=range_yd, vstrike_fps=v_strike, aof_deg=aof,
            interpolation=interp_label,
            near_max_range=near_max, audit=audit,
        )

    # Cubic Hermite across 4 rows (i-1, i, i+1, i+2) with finite-difference
    # tangents scaled by the ACTUAL range spacing. The uniform-knot
    # Catmull-Rom form ((-y0+y2)/2 tangents) assumes equally spaced rows;
    # published range tables end with an irregular max-range row (e.g. Iowa
    # ..., 40000, 42345), which would bias the tangents exactly where the
    # AoF curve is steepest.
    p0 = rows[i_below - 1]
    p1 = rows[i_below]
    p2 = rows[i_below + 1]
    p3 = rows[i_below + 2]
    span = p2.range_yd - p1.range_yd
    t = 0.0 if span == 0 else (range_yd - p1.range_yd) / span

    def _hermite(y0: float, y1: float, y2: float, y3: float, t: float) -> float:
        # Non-uniform finite-difference tangents at p1 and p2, expressed in
        # units of the [p1, p2] span (t-space).
        h01 = p1.range_yd - p0.range_yd
        h12 = p2.range_yd - p1.range_yd
        h23 = p3.range_yd - p2.range_yd
        if h12 == 0:
            return y1
        m1 = 0.5 * ((y1 - y0) / h01 + (y2 - y1) / h12) * h12 if h01 > 0 else (y2 - y1)
        m2 = 0.5 * ((y2 - y1) / h12 + (y3 - y2) / h23) * h12 if h23 > 0 else (y2 - y1)
        t2 = t * t
        t3 = t2 * t
        return (
            (2 * t3 - 3 * t2 + 1) * y1
            + (t3 - 2 * t2 + t) * m1
            + (-2 * t3 + 3 * t2) * y2
            + (t3 - t2) * m2
        )

    v_strike = _hermite(p0.vstrike_fps, p1.vstrike_fps, p2.vstrike_fps, p3.vstrike_fps, t)
    aof = _hermite(p0.aof_deg, p1.aof_deg, p2.aof_deg, p3.aof_deg, t)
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
                # Kernels signal refusal two ways that never raise: a Result
                # frame full of NaN (FACEHARD/Krupp/M79) or a computed-anyway
                # Result carrying Applicability.REFUSE (De Marre outside its
                # validity envelope). Both must gap the chart with a reason,
                # not plot as valid points.
                level = getattr(
                    getattr(kresult, "applicability", None), "level", None,
                )
                if math.isnan(nbl) or level is Applicability.REFUSE:
                    msg = getattr(
                        getattr(kresult, "applicability", None), "message", "",
                    )
                    nbl = None
                    hbl = None
                    refused = True
                    reason = msg or "kernel refused"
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
