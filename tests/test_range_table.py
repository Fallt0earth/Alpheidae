"""Tests for range-table interpolation and sweep."""

from __future__ import annotations

import itertools
import math

import pytest

from alpheidae.ballistics.kd import (
    AtmosphereModel,
    FiringConditions,
    Projectile,
    integrate_trajectory,
    load_drag_table,
    solve_qe_for_range,
)
from alpheidae.ballistics.range_table import (
    BallisticLookup,
    RangeTableMiss,
    lookup,
    sweep_range,
)
from alpheidae.data.models import (
    Atmosphere,
    RangeTable,
    RangeTableRow,
)


@pytest.fixture
def iowa_op770_table() -> RangeTable:
    """Nine of the 27 rows of data/range_tables/us_16in_50_mk7__ap_mk8__mv2500.csv
    (BuOrd OP 770), with elevations and most angles of fall to two decimals,
    used here as realistic input for the interpolation arithmetic.

    The tests below assert what `lookup` does with these numbers; that the
    shipped table equals OP 770 is tests/test_range_table_data.py's job.
    """
    rows_data = [
        # (range_yd, elev_deg, aof_deg, t_s, vstrike_fps, max_ord_ft)
        (5000, 2.36, 2.50, 6.29, 2279, 158),
        (10000, 5.05, 5.70, 13.24, 2074, 703),
        (15000, 8.16, 9.78, 20.98, 1892, 1770),
        (20000, 11.77, 14.92, 29.59, 1740, 3530),
        (25000, 16.03, 21.12, 39.30, 1632, 6230),
        (30000, 21.11, 28.25, 50.32, 1567, 10210),
        (35000, 27.37, 36.27, 63.22, 1556, 16120),
        (40000, 36.08, 45.4667, 79.96, 1607, 25770),
        (42345, 45.0, 53.2333, 95.32, 1686, 36610),
    ]
    rows = [
        RangeTableRow(
            range_yd=r, elev_deg=elev, aof_deg=aof, tof_s=tof,
            vstrike_fps=vs, max_ord_ft=mo,
        )
        for (r, elev, aof, tof, vs, mo) in rows_data
    ]
    return RangeTable(
        id="us_16in_50_mk7__ap_mk8__mv2500",
        gun_id="US_16in_50_Mk7",
        shell_id="US_AP_Mk8",
        mv_fps=2500.0,
        drag_curve="Type 8 (KD8)",
        atmosphere=Atmosphere.ICAO_SEA_LEVEL,
        rows=rows,
    )


def _table(rows: list[tuple[float, float, float]]) -> RangeTable:
    """(range_yd, aof_deg, vstrike_fps) rows -> a RangeTable."""
    return RangeTable(
        id="t", gun_id="g", shell_id="s", mv_fps=2500.0,
        rows=[RangeTableRow(range_yd=r, aof_deg=a, vstrike_fps=v) for r, a, v in rows],
    )


# ----- Lookup ---------------------------------------------------------------


def test_lookup_exact_match(iowa_op770_table) -> None:
    out = lookup(iowa_op770_table, 20000.0)
    assert isinstance(out, BallisticLookup)
    assert out.interpolation == "exact"
    assert out.vstrike_fps == 1740
    assert out.aof_deg == 14.92
    # an exact row is an exact row whatever the method
    assert lookup(iowa_op770_table, 20000.0, method="cubic").interpolation == "exact"


def test_lookup_linear_midpoint(iowa_op770_table) -> None:
    """Halfway between 20kyd and 25kyd: V_strike linear interp."""
    out = lookup(iowa_op770_table, 22500.0, method="linear")
    assert isinstance(out, BallisticLookup)
    expected_vstrike = 0.5 * (1740 + 1632)
    expected_aof = 0.5 * (14.92 + 21.12)
    assert math.isclose(out.vstrike_fps, expected_vstrike, abs_tol=1e-6)
    assert math.isclose(out.aof_deg, expected_aof, abs_tol=1e-6)
    assert out.interpolation == "linear"
    assert out.audit == []


def test_lookup_linear_off_centre(iowa_op770_table) -> None:
    """A quarter of the way from 30,000 to 35,000 yd."""
    out = lookup(iowa_op770_table, 31250.0)
    assert out.vstrike_fps == pytest.approx(1567 + 0.25 * (1556 - 1567))
    assert out.aof_deg == pytest.approx(28.25 + 0.25 * (36.27 - 28.25))


def test_lookup_below_table_returns_miss(iowa_op770_table) -> None:
    out = lookup(iowa_op770_table, 1000.0)
    assert isinstance(out, RangeTableMiss)
    assert out.reason == "below table"
    assert (out.table_min, out.table_max) == (5000.0, 42345.0)


def test_lookup_above_max_returns_miss(iowa_op770_table) -> None:
    out = lookup(iowa_op770_table, 50000.0)
    assert isinstance(out, RangeTableMiss)
    assert out.reason == "above max range"
    # just past the last row is already a miss; the last row itself is exact
    assert isinstance(lookup(iowa_op770_table, 42345.001), RangeTableMiss)
    assert lookup(iowa_op770_table, 42345.0).interpolation == "exact"


def test_lookup_extrapolate_flag(iowa_op770_table) -> None:
    """With extrapolate=True, out-of-table queries continue the straight line
    through the two end rows, are labelled, and carry a warning."""
    rows = iowa_op770_table.rows
    out = lookup(iowa_op770_table, 50000.0, extrapolate=True)
    assert isinstance(out, BallisticLookup)
    r0, r1 = rows[-2], rows[-1]                     # 40,000 and 42,345 yd
    frac = (50000 - r0.range_yd) / (r1.range_yd - r0.range_yd)
    assert frac == pytest.approx(4.264, abs=0.001)  # 4.3 row spacings out
    assert out.vstrike_fps == pytest.approx(r0.vstrike_fps + frac * (r1.vstrike_fps - r0.vstrike_fps))
    assert out.aof_deg == pytest.approx(r0.aof_deg + frac * (r1.aof_deg - r0.aof_deg))
    assert out.vstrike_fps == pytest.approx(1943.9, abs=0.1)
    assert out.interpolation == "extrapolated"
    assert any("WARNING" in n and "extrapolated" in n for n in out.audit)

    below = lookup(iowa_op770_table, 1000.0, extrapolate=True)
    r0, r1 = rows[0], rows[1]                       # 5,000 and 10,000 yd
    frac = (1000 - r0.range_yd) / (r1.range_yd - r0.range_yd)
    assert below.vstrike_fps == pytest.approx(r0.vstrike_fps + frac * (r1.vstrike_fps - r0.vstrike_fps))
    assert below.aof_deg == pytest.approx(r0.aof_deg + frac * (r1.aof_deg - r0.aof_deg))
    assert below.vstrike_fps == pytest.approx(2443.0, abs=1e-9)
    assert below.interpolation == "extrapolated"

    # the method does not change an extrapolation
    cubic = lookup(iowa_op770_table, 50000.0, method="cubic", extrapolate=True)
    assert (cubic.vstrike_fps, cubic.aof_deg, cubic.interpolation) == \
        (out.vstrike_fps, out.aof_deg, "extrapolated")


def test_lookup_near_max_warns(iowa_op770_table) -> None:
    """Range in upper 10% of table emits an audit note (linear only)."""
    out = lookup(iowa_op770_table, 41000.0)
    assert isinstance(out, BallisticLookup)
    assert out.near_max_range
    assert any("upper 10%" in n for n in out.audit)
    assert not lookup(iowa_op770_table, 30000.5).near_max_range
    cubic = lookup(iowa_op770_table, 41000.0, method="cubic")
    assert cubic.near_max_range and cubic.audit == []


def test_unknown_method_is_an_error(iowa_op770_table) -> None:
    """It used to be treated as "cubic" without a word."""
    with pytest.raises(ValueError, match="unknown interpolation method"):
        lookup(iowa_op770_table, 22500.0, method="spline")


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
@pytest.mark.parametrize("extrapolate", [False, True])
def test_non_finite_range_is_a_miss(iowa_op770_table, bad, extrapolate) -> None:
    out = lookup(iowa_op770_table, bad, extrapolate=extrapolate)
    assert isinstance(out, RangeTableMiss)
    assert out.reason == "invalid range"


def test_empty_and_single_row_tables() -> None:
    assert lookup(_table([]), 1000.0).reason == "empty table"
    one = _table([(10000, 5.0, 2000)])
    assert lookup(one, 10000.0).interpolation == "exact"
    assert lookup(one, 12000.0).reason == "above max range"
    # one row has no slope: it cannot be extrapolated, whatever the flag says
    for r in (8000.0, 12000.0):
        out = lookup(one, r, extrapolate=True)
        assert isinstance(out, RangeTableMiss)
        assert out.reason == "single-row table cannot be extrapolated"


def test_non_numeric_cell_is_a_miss_not_a_nan() -> None:
    """RangeTableRow accepts a NaN angle of fall (e.g. the text "nan" in a
    user CSV). A lookup that would need it says so instead of returning NaN."""
    t = _table([(5000, float("nan"), 2279), (10000, 5.0, 2074), (15000, 9.8, 1892)])
    for r, method in ((7500.0, "linear"), (5000.0, "linear"), (7500.0, "cubic"), (12500.0, "cubic")):
        out = lookup(t, r, method=method)
        assert isinstance(out, RangeTableMiss), (r, method)
        assert out.reason == "table has a non-numeric cell next to this range"
    # an interval that does not touch the bad cell still answers (linear)
    assert lookup(t, 12500.0).aof_deg == pytest.approx(7.4)


# ----- Cubic ------------------------------------------------------------------


def test_cubic_passes_through_rows_and_is_continuous(iowa_op770_table) -> None:
    for row in iowa_op770_table.rows[1:-1]:
        for eps in (-1e-6, 1e-6):
            out = lookup(iowa_op770_table, row.range_yd + eps, method="cubic")
            assert out.interpolation == "cubic"
            assert out.vstrike_fps == pytest.approx(row.vstrike_fps, abs=1e-6)
            assert out.aof_deg == pytest.approx(row.aof_deg, abs=1e-6)


def test_cubic_reproduces_a_quadratic_on_uneven_rows_in_every_interval() -> None:
    """Slopes come from the parabola through three neighbouring rows, with
    the real row spacing, so a quadratic comes back exactly - in the first
    and last intervals too (which used to fall back to a straight line)."""
    def aof(x):
        return 2.0 + 3e-4 * x + 2e-8 * x * x

    def v(x):
        return 2500.0 - 0.05 * x + 9e-7 * x * x

    xs = [2000.0, 5000.0, 9000.0, 10000.0, 17000.0, 20000.0, 20500.0]
    t = _table([(x, aof(x), v(x)) for x in xs])
    for lo, hi in itertools.pairwise(xs):
        for f in (0.1, 0.5, 0.9):
            x = lo + f * (hi - lo)
            out = lookup(t, x, method="cubic")
            assert out.interpolation == "cubic"
            assert out.aof_deg == pytest.approx(aof(x), rel=1e-12)
            assert out.vstrike_fps == pytest.approx(v(x), rel=1e-12)
            # the straight line does not
            line = lookup(t, x)
            assert line.aof_deg > aof(x) and line.vstrike_fps > v(x)


def test_cubic_needs_three_rows() -> None:
    two = _table([(10000, 5.0, 2000), (20000, 15.0, 1700)])
    out = lookup(two, 15000.0, method="cubic")
    assert out.interpolation == "linear (cubic fallback)"
    assert (out.vstrike_fps, out.aof_deg) == (1850.0, 10.0)
    three = _table([(10000, 5.0, 2000), (20000, 15.0, 1700), (30000, 28.0, 1560)])
    assert lookup(three, 15000.0, method="cubic").interpolation == "cubic"


def test_interpolation_error_on_a_smooth_trajectory_family() -> None:
    """How wrong each method is BETWEEN rows, measured on a curve whose true
    values are known: a 16-inch KD8 trajectory family tabulated like a
    published table (every 5,000 yd, plus a 42,000 yd row near the 42,489 yd
    maximum range).

    Measured at mid-interval when written (bounds below leave a margin):
    Straight line: always high (V_strike and AoF are convex in range), by
    2.2-9.3 ft/s and 0.08-0.35 deg.
    Cubic: within 0.57 ft/s and 0.034 deg up to 35,000 yd; -2.7 ft/s /
    -0.18 deg at 37,500 yd and +3.0 ft/s / +0.23 deg at 41,000 yd, where
    both curves steepen towards maximum range.
    """
    kd8 = load_drag_table("KD8")
    us = AtmosphereModel.US_PRE_1945
    proj = Projectile(mass_kg=1224.7, caliber_mm=406.4, form_factor=1.0, drag_table="KD8")
    template = FiringConditions(muzzle_velocity_mps=762.0, departure_angle_deg=10.0, atmosphere=us)

    def truth(r_yd: float) -> tuple[float, float]:
        qe = solve_qe_for_range(proj, template, kd8, r_yd * 0.9144, xtol=1e-7)
        t = integrate_trajectory(
            proj, FiringConditions(muzzle_velocity_mps=762.0, departure_angle_deg=qe, atmosphere=us), kd8)
        return t.vstrike_fps, t.angle_of_fall_deg

    nodes = [5000.0, 10000.0, 15000.0, 20000.0, 25000.0, 30000.0, 35000.0, 40000.0, 42000.0]
    at_nodes = [truth(r) for r in nodes]
    table = _table([(r, aof, v) for r, (v, aof) in zip(nodes, at_nodes, strict=True)])

    for lo, hi in itertools.pairwise(nodes):
        mid = 0.5 * (lo + hi)
        v_true, aof_true = truth(mid)
        line = lookup(table, mid)
        cubic = lookup(table, mid, method="cubic")
        assert cubic.interpolation == "cubic"

        dv_line, da_line = line.vstrike_fps - v_true, line.aof_deg - aof_true
        assert 2.0 < dv_line < 9.6, f"linear V at {mid}: {dv_line:+.2f} ft/s"
        assert 0.07 < da_line < 0.37, f"linear AoF at {mid}: {da_line:+.3f} deg"

        dv_cubic, da_cubic = cubic.vstrike_fps - v_true, cubic.aof_deg - aof_true
        v_tol, a_tol = (0.7, 0.05) if hi <= 35000.0 else (3.3, 0.26)
        assert abs(dv_cubic) < v_tol, f"cubic V at {mid}: {dv_cubic:+.2f} ft/s"
        assert abs(da_cubic) < a_tol, f"cubic AoF at {mid}: {da_cubic:+.3f} deg"
        assert abs(dv_cubic) < abs(dv_line) and abs(da_cubic) < abs(da_line)


# ----- Sweep ----------------------------------------------------------------


def test_sweep_range_passes_inputs_to_kernel(iowa_op770_table) -> None:
    """sweep_range builds inputs from each range lookup and invokes compute."""
    captured_inputs: list[BallisticLookup] = []

    def build_inputs(lkp):
        captured_inputs.append(lkp)
        return lkp.vstrike_fps  # toy inputs object

    def compute(inp_obj):
        # Toy kernel: NBL = 80% of V_strike, HBL = 70%
        class FakeResult:
            naval_limit_fps = 0.8 * inp_obj
            holing_limit_fps = 0.7 * inp_obj
        return FakeResult()

    points = sweep_range(
        iowa_op770_table,
        ranges_yd=[5000, 15000, 25000, 35000],
        build_inputs=build_inputs,
        compute=compute,
    )
    assert len(points) == 4
    assert all(p.refused is False for p in points)
    # All 4 ranges captured into build_inputs
    assert len(captured_inputs) == 4
    # NBL = 0.8 x V_strike at 5000 yd: V_strike=2279 -> NBL=1823.2
    assert math.isclose(points[0].nbl_fps, 0.8 * 2279, abs_tol=1e-6)
    assert math.isclose(points[0].hbl_fps, 0.7 * 2279, abs_tol=1e-6)
    assert [p.aof_deg for p in points] == [2.50, 9.78, 21.12, 36.27]


def test_sweep_skips_out_of_table_ranges(iowa_op770_table) -> None:
    """Out-of-table ranges produce refused points (no NBL)."""
    points = sweep_range(
        iowa_op770_table,
        ranges_yd=[1000, 20000, 50000],   # 1000 too low, 50000 too high
        build_inputs=lambda lkp: lkp,
        compute=lambda x: type("R", (), {"naval_limit_fps": 1500.0, "holing_limit_fps": 1400.0})(),
    )
    assert points[0].refused
    assert points[0].refusal_reason == "below table"
    assert math.isnan(points[0].vstrike_fps) and points[0].nbl_fps is None
    assert not points[1].refused
    assert (points[1].nbl_fps, points[1].hbl_fps) == (1500.0, 1400.0)
    assert points[2].refused
    assert points[2].refusal_reason == "above max range"


def test_sweep_handles_kernel_exceptions(iowa_op770_table) -> None:
    """If compute raises, the point is marked refused with the error message."""
    def failing_compute(_inp):
        raise NotImplementedError("kernel can't handle this")

    points = sweep_range(
        iowa_op770_table,
        ranges_yd=[20000],
        build_inputs=lambda lkp: lkp,
        compute=failing_compute,
    )
    assert points[0].refused
    assert "can't handle" in points[0].refusal_reason
    # the table values are still reported for the refused point
    assert (points[0].vstrike_fps, points[0].aof_deg) == (1740, 14.92)


def test_sweep_uses_the_requested_method(iowa_op770_table) -> None:
    seen: list[str] = []
    sweep_range(
        iowa_op770_table, ranges_yd=[22500], method="cubic",
        build_inputs=lambda lkp: seen.append(lkp.interpolation) or lkp,
        compute=lambda x: type("R", (), {"naval_limit_fps": 1.0, "holing_limit_fps": 1.0})(),
    )
    assert seen == ["cubic"]
