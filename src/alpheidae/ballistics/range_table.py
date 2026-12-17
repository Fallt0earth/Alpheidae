"""Range-table interpolation and sweep helpers.

Two responsibilities:
  1. Look up V_strike and angle of fall (AoF) at a given range from a published
     BuOrd/Admiralty range table, by straight-line (default) or cubic
     interpolation between its rows.
  2. Sweep a kernel over a range axis to feed the pen-vs-range chart.

Units are the table's: range in yards, V_strike in ft/s, AoF in degrees below
the horizontal. Rows are sorted and unique by range (enforced by
`alpheidae.data.models.RangeTable`).

How good the two methods are, measured on a smooth 16-inch trajectory family
(KD8, 2,500 ft/s) tabulated like a published table - every 5,000 yd from 5,000
to 40,000 plus a 42,000 yd row just short of maximum range
(tests/test_range_table.py::test_interpolation_error_on_a_smooth_trajectory_family):

* Straight line: reads HIGH everywhere between rows (both curves are convex
  in range), by 2-9 ft/s in V_strike and 0.08-0.35 deg in AoF at mid-interval.
* Cubic: within 0.6 ft/s and 0.04 deg up to 35,000 yd. In the last two
  intervals, where both curves steepen towards maximum range, it is within
  about 3 ft/s and 0.25 deg - still better than the line, but no polynomial
  follows a curve whose slope grows without limit at maximum range.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from alpheidae.calc.result import Applicability, round_half_up
from alpheidae.data.models import RangeTable, RangeTableRow

_METHODS = ("linear", "cubic")


@dataclass(frozen=True, slots=True)
class BallisticLookup:
    """Result of a range-table lookup."""

    range_yd: float
    vstrike_fps: float
    aof_deg: float
    # "exact" | "linear" | "cubic" | "extrapolated" | "linear (cubic fallback)"
    interpolation: str
    near_max_range: bool          # True if range is in upper 10% of table
    audit: list[str]


@dataclass(frozen=True, slots=True)
class RangeTableMiss:
    """Returned when the table cannot give a value at the requested range."""

    # "below table" | "above max range" | "empty table" | "invalid range"
    # | "single-row table cannot be extrapolated"
    # | "table has a non-numeric cell next to this range"
    reason: str
    range_yd: float
    table_min: float
    table_max: float


def _linear(x: float, r0: RangeTableRow, r1: RangeTableRow) -> tuple[float, float]:
    """Straight line through two rows, evaluated at range x (also outside them)."""
    frac = (x - r0.range_yd) / (r1.range_yd - r0.range_yd)
    return (
        r0.vstrike_fps + frac * (r1.vstrike_fps - r0.vstrike_fps),
        r0.aof_deg + frac * (r1.aof_deg - r0.aof_deg),
    )


def _slope_at(xs: list[float], ys: list[float], i: int) -> float:
    """dy/dx at row i from the parabola through three neighbouring rows.

    Interior rows use the row on either side; the first and last rows use
    the two rows inboard of them. Row spacing is taken as it is (published
    tables end on an irregular maximum-range row), and the estimate is exact
    for any quadratic. Needs at least three rows.
    """
    n = len(xs)
    if i == 0:
        a, b, c = 0, 1, 2
    elif i == n - 1:
        a, b, c = n - 1, n - 2, n - 3
    else:
        h_l = xs[i] - xs[i - 1]
        h_r = xs[i + 1] - xs[i]
        d_l = (ys[i] - ys[i - 1]) / h_l
        d_r = (ys[i + 1] - ys[i]) / h_r
        return (h_r * d_l + h_l * d_r) / (h_l + h_r)
    # One-sided three-point slope at row a, using rows b then c beyond it.
    h_ab = xs[b] - xs[a]
    h_bc = xs[c] - xs[b]
    d_ab = (ys[b] - ys[a]) / h_ab
    d_bc = (ys[c] - ys[b]) / h_bc
    return ((2 * h_ab + h_bc) * d_ab - h_ab * d_bc) / (h_ab + h_bc)


def _hermite(x: float, xs: list[float], ys: list[float], i: int) -> float:
    """Cubic Hermite on [xs[i], xs[i+1]] with `_slope_at` end slopes."""
    h = xs[i + 1] - xs[i]
    t = (x - xs[i]) / h
    m0 = _slope_at(xs, ys, i) * h
    m1 = _slope_at(xs, ys, i + 1) * h
    t2 = t * t
    t3 = t2 * t
    return (
        (2 * t3 - 3 * t2 + 1) * ys[i]
        + (t3 - 2 * t2 + t) * m0
        + (-2 * t3 + 3 * t2) * ys[i + 1]
        + (t3 - t2) * m1
    )


def lookup(
    table: RangeTable,
    range_yd: float,
    method: str = "linear",
    extrapolate: bool = False,
) -> BallisticLookup | RangeTableMiss:
    """V_strike and AoF at the given range from a range table.

    Methods:
      - "linear" (default): straight line between the two bracketing rows.
      - "cubic": cubic Hermite through the two bracketing rows with slopes
        taken from the parabola through three neighbouring rows, in every
        interval including the first and last. Passes through every row and
        reproduces a quadratic exactly; it does not guarantee monotonicity
        between rows. A two-row table has no third row to take a slope from
        and is interpolated linearly ("linear (cubic fallback)").
      Any other method name raises ValueError.

    A range that matches a row (within 1e-9 yd) returns that row ("exact").

    Returns RangeTableMiss instead of a value when the table cannot answer:
    the range is outside the table (unless `extrapolate=True`), the range is
    not a finite number, the table is empty, or a cell needed for the answer
    is not a number.

    `extrapolate=True` continues the straight line through the two end rows
    ("extrapolated", with a WARNING in `audit`) whatever the method; a
    single-row table cannot be extrapolated and still returns a miss.
    """
    if method not in _METHODS:
        raise ValueError(f"unknown interpolation method {method!r}; use one of {_METHODS}")

    rows = list(table.rows)
    if not rows:
        return RangeTableMiss(reason="empty table", range_yd=range_yd,
                              table_min=0.0, table_max=0.0)
    rmin = rows[0].range_yd
    rmax = rows[-1].range_yd

    def _miss(reason: str) -> RangeTableMiss:
        return RangeTableMiss(reason=reason, range_yd=range_yd,
                              table_min=rmin, table_max=rmax)

    if not math.isfinite(range_yd):
        return _miss("invalid range")
    if range_yd < rmin and not extrapolate:
        return _miss("below table")
    if range_yd > rmax and not extrapolate:
        return _miss("above max range")

    near_max = range_yd > rmin + 0.9 * (rmax - rmin)
    extrapolating = range_yd < rmin or range_yd > rmax
    audit: list[str] = []

    def _answer(v_strike: float, aof: float, label: str) -> BallisticLookup | RangeTableMiss:
        if not (math.isfinite(v_strike) and math.isfinite(aof)):
            return _miss("table has a non-numeric cell next to this range")
        return BallisticLookup(
            range_yd=range_yd, vstrike_fps=v_strike, aof_deg=aof,
            interpolation=label, near_max_range=near_max, audit=audit,
        )

    # Exact-match fast path
    for row in rows:
        if abs(row.range_yd - range_yd) < 1e-9:
            return _answer(row.vstrike_fps, row.aof_deg, "exact")

    if extrapolating:
        if len(rows) < 2:
            return _miss("single-row table cannot be extrapolated")
        r0, r1 = (rows[0], rows[1]) if range_yd < rmin else (rows[-2], rows[-1])
        audit.append(
            f"WARNING: range {range_yd:.0f} yd is outside the table "
            f"[{rmin:.0f}, {rmax:.0f}]; value linearly extrapolated from the "
            f"two end rows"
        )
        v_strike, aof = _linear(range_yd, r0, r1)
        return _answer(v_strike, aof, "extrapolated")

    # rmin < range_yd < rmax and no row matches: find the bracketing interval.
    i_below = 0
    for i, row in enumerate(rows):
        if row.range_yd <= range_yd:
            i_below = i
        else:
            break

    if method == "cubic" and len(rows) >= 3:
        xs = [r.range_yd for r in rows]
        v_strike = _hermite(range_yd, xs, [r.vstrike_fps for r in rows], i_below)
        aof = _hermite(range_yd, xs, [r.aof_deg for r in rows], i_below)
        return _answer(v_strike, aof, "cubic")

    v_strike, aof = _linear(range_yd, rows[i_below], rows[i_below + 1])
    if near_max:
        audit.append(
            f"NOTE: range {range_yd:.0f} yd is in upper 10% of table "
            f"({rmax:.0f} yd max); AoF curves steeply here, so a straight line "
            f"between rows is at its least accurate (method='cubic' follows the curve)"
        )
    label = "linear" if method == "linear" else "linear (cubic fallback)"
    return _answer(v_strike, aof, label)


# ----- Sweep for pen-vs-range chart -----------------------------------------


@dataclass(frozen=True, slots=True)
class SweepPoint:
    """One (range, V_strike, AoF, NBL, HBL) point for the chart.

    For an armor of undocumented plate quality there is no NBL to plot:
    `nbl_fps` is None, `refused` is True, and `nbl_low_fps` / `nbl_high_fps`
    carry whichever neighbor-derived bounds exist (None on a side with no
    bound) so a chart can draw the band instead of a gap.
    """

    range_yd: float
    vstrike_fps: float
    aof_deg: float
    nbl_fps: float | None
    hbl_fps: float | None
    refused: bool
    refusal_reason: str | None
    nbl_low_fps: float | None = None
    nbl_high_fps: float | None = None


def _finite_or_none(x: float) -> float | None:
    return float(x) if math.isfinite(x) else None


def _kernel_point(
    range_yd: float, vstrike_fps: float, aof_deg: float,
    build_inputs: Callable[..., object],
    compute: Callable[[object], object],
    built_from: object,
) -> SweepPoint:
    """Run the kernel for one sample and classify what came back."""
    nbl: float | None = None
    hbl: float | None = None
    low: float | None = None
    high: float | None = None
    reason: str | None = None
    try:
        kresult = compute(build_inputs(built_from))
        if hasattr(kresult, "naval_limit_fps"):
            # Result. A refusal is a frame of NaN carrying its reason.
            level = getattr(getattr(kresult, "applicability", None), "level", None)
            if math.isnan(kresult.naval_limit_fps) or level is Applicability.REFUSE:
                reason = (
                    getattr(getattr(kresult, "applicability", None), "message", "")
                    or "kernel refused"
                )
            else:
                nbl = float(kresult.naval_limit_fps)
                hbl = _finite_or_none(kresult.holing_limit_fps)
        else:
            # BoundedResult: undocumented plate quality — bounds, no value.
            low = _finite_or_none(kresult.nbl_low_fps)
            high = _finite_or_none(kresult.nbl_high_fps)
            reason = getattr(kresult, "reason", "") or "unsourced PQF (bounded result)"
    except (ValueError, ArithmeticError, NotImplementedError) as e:
        reason = str(e)
    return SweepPoint(
        range_yd=range_yd, vstrike_fps=vstrike_fps, aof_deg=aof_deg,
        nbl_fps=nbl, hbl_fps=hbl,
        refused=nbl is None, refusal_reason=reason,
        nbl_low_fps=low, nbl_high_fps=high,
    )


def sweep_range(
    table: RangeTable,
    ranges_yd: Iterable[float],
    build_inputs: Callable[[BallisticLookup], object],
    compute: Callable[[object], object],
    method: str = "linear",
) -> list[SweepPoint]:
    """Run `compute(build_inputs(lookup))` across each range of a range table.

    `build_inputs` takes a BallisticLookup and returns whatever the kernel
    accepts (typically ShotInputs). `compute` takes that and returns Result
    or BoundedResult (pass `uncertainty.compute_shot` bound to the kernel and
    registry). Out-of-table ranges, kernel refusals and bounded results all
    produce a SweepPoint with refused=True and the reason.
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
        out.append(_kernel_point(
            r, result.vstrike_fps, result.aof_deg, build_inputs, compute, result))
    return out


def sweep_samples(
    samples: Iterable[tuple[float, float, float, str | None]],
    build_inputs: Callable[[float, float], object],
    compute: Callable[[object], object],
) -> list[SweepPoint]:
    """The same sweep for ballistics that do not come from a range table.

    `samples` are (range_yd, vstrike_fps, aof_deg, refusal_reason) tuples —
    the caller builds them, for example from the points that
    `ballistics.kd.estimate_sweep` returns. A sample with a refusal reason
    (the estimator could not reach that range) is passed through as a
    refused point without calling the kernel. `build_inputs(vstrike_fps,
    aof_deg)` returns what the kernel accepts.
    """
    out: list[SweepPoint] = []
    for range_yd, vstrike_fps, aof_deg, refusal in samples:
        if refusal is not None:
            out.append(SweepPoint(
                range_yd=range_yd, vstrike_fps=float("nan"), aof_deg=float("nan"),
                nbl_fps=None, hbl_fps=None, refused=True, refusal_reason=refusal,
            ))
            continue
        out.append(_kernel_point(
            range_yd, vstrike_fps, aof_deg,
            lambda sample: build_inputs(sample[0], sample[1]),
            compute, (vstrike_fps, aof_deg),
        ))
    return out


@dataclass(frozen=True, slots=True)
class LimitCrossing:
    """Where the striking-velocity curve crosses the Navy-limit curve.

    `penetrates_inside` is True when the shell beats the plate on the SHORT-
    range side of the crossing (the usual outer edge of a belt's vulnerable
    zone) and False when it starts to beat it beyond the crossing (plunging
    fire against a deck: the inner edge of the zone).
    """

    range_yd: float
    penetrates_inside: bool


def _penetrates(point: SweepPoint) -> bool | None:
    """The sample's verdict as `Result.penetrates_nbl` gives it — striking
    velocity and limit both taken to the whole foot/second, the way Okun's
    programs compare them — or None where the sample has no limit."""
    if point.nbl_fps is None:
        return None
    if not (math.isfinite(point.vstrike_fps) and math.isfinite(point.nbl_fps)):
        return None
    return round_half_up(point.vstrike_fps) >= round_half_up(point.nbl_fps)


def nbl_crossings(points: Sequence[SweepPoint]) -> list[LimitCrossing]:
    """Every range at which the verdict "V_strike reaches the NBL" changes
    between two ADJACENT sweep samples that both have a limit.

    The range is found by straight-line interpolation of V_strike - NBL, so
    the answer is only as fine as the sweep. A gap (a refused sample) is
    never bridged: a change of verdict across one is reported by
    `nbl_crossing_gaps`, without a range. A sample sitting exactly on the
    limit counts as penetrating (VS >= NBL), as in Okun's programs, and the
    verdict is the one a single calculation at that range would show.
    """
    out: list[LimitCrossing] = []
    for a, b in zip(points, points[1:], strict=False):
        pa, pb = _penetrates(a), _penetrates(b)
        if pa is None or pb is None or pa == pb:
            continue
        da = a.vstrike_fps - a.nbl_fps
        db = b.vstrike_fps - b.nbl_fps
        # Rounding can give opposite verdicts where the raw differences have
        # the same sign (or are equal); keep the estimate inside the interval.
        frac = 0.5 if da == db else min(1.0, max(0.0, da / (da - db)))
        out.append(LimitCrossing(
            range_yd=a.range_yd + frac * (b.range_yd - a.range_yd),
            penetrates_inside=pa,
        ))
    return out


def nbl_crossing_gaps(points: Sequence[SweepPoint]) -> list[tuple[float, float, bool]]:
    """Stretches of a sweep across which the verdict changes but no crossing
    range can be given, because the samples in between have no limit.

    Each entry is (range_before, range_after, penetrates_before): the last
    answered sample before the gap, the first after it, and the verdict on
    the near side. `nbl_crossings` reports nothing for these, so a caller
    that shows "no crossing" should check this list first.
    """
    out: list[tuple[float, float, bool]] = []
    last: SweepPoint | None = None
    last_verdict: bool | None = None
    gap = False
    for point in points:
        verdict = _penetrates(point)
        if verdict is None:
            gap = last is not None
            continue
        if gap and last is not None and verdict != last_verdict:
            out.append((last.range_yd, point.range_yd, bool(last_verdict)))
        last, last_verdict, gap = point, verdict, False
    return out
