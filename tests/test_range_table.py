"""Tests for range-table interpolation and sweep."""

from __future__ import annotations

import math

import pytest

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
    """Iowa 16\"/50 Mk 7 / AP Mk 8 / MV 2,500 ft/s — abbreviated from BuOrd OP 770.

    Reference doc §5.1 gives the full table; we use a subset for testing.
    """
    rows_data = [
        # (range_yd, elev_deg, aof_deg, t_s, vstrike_fps, max_ord_ft)
        (5000, 2.36, 2.50, 6.29, 2279, 158),
        (10000, 5.05, 5.01, 13.24, 2074, 703),
        (15000, 8.16, 9.78, 20.98, 1892, 1770),
        (20000, 11.77, 14.92, 29.59, 1740, 3530),
        (25000, 16.03, 21.12, 39.30, 1632, 6230),
        (30000, 21.11, 28.25, 50.32, 1567, 10210),
        (35000, 27.37, 36.27, 63.22, 1556, 16120),
        (40000, 36.08, 47.73, 79.96, 1607, 25770),
        (42345, 45.0, 51.23, 95.32, 1686, 36610),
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


# ----- Lookup ---------------------------------------------------------------


def test_lookup_exact_match(iowa_op770_table) -> None:
    out = lookup(iowa_op770_table, 20000.0)
    assert isinstance(out, BallisticLookup)
    assert out.interpolation == "exact"
    assert out.vstrike_fps == 1740
    assert out.aof_deg == 14.92


def test_lookup_linear_midpoint(iowa_op770_table) -> None:
    """Halfway between 20kyd and 25kyd: V_strike linear interp."""
    out = lookup(iowa_op770_table, 22500.0, method="linear")
    assert isinstance(out, BallisticLookup)
    expected_vstrike = 0.5 * (1740 + 1632)
    expected_aof = 0.5 * (14.92 + 21.12)
    assert math.isclose(out.vstrike_fps, expected_vstrike, abs_tol=1e-6)
    assert math.isclose(out.aof_deg, expected_aof, abs_tol=1e-6)


def test_lookup_below_table_returns_miss(iowa_op770_table) -> None:
    out = lookup(iowa_op770_table, 1000.0)
    assert isinstance(out, RangeTableMiss)
    assert out.reason == "below table"


def test_lookup_above_max_returns_miss(iowa_op770_table) -> None:
    out = lookup(iowa_op770_table, 50000.0)
    assert isinstance(out, RangeTableMiss)
    assert out.reason == "above max range"


def test_lookup_extrapolate_flag(iowa_op770_table) -> None:
    """With extrapolate=True, out-of-bounds queries linear-extrapolate via end rows."""
    out = lookup(iowa_op770_table, 50000.0, extrapolate=True)
    assert isinstance(out, BallisticLookup)


def test_lookup_near_max_warns(iowa_op770_table) -> None:
    """Range in upper 10% of table emits an audit warning."""
    out = lookup(iowa_op770_table, 41000.0)
    assert isinstance(out, BallisticLookup)
    assert out.near_max_range
    assert any("upper 10%" in n for n in out.audit)


def test_lookup_cubic_smoother_than_linear(iowa_op770_table) -> None:
    """Cubic interp yields different (and generally smoother) values than linear."""
    out_linear = lookup(iowa_op770_table, 22500.0, method="linear")
    out_cubic = lookup(iowa_op770_table, 22500.0, method="cubic")
    assert isinstance(out_linear, BallisticLookup)
    assert isinstance(out_cubic, BallisticLookup)
    # At a midpoint between two rows where the curve is monotone, cubic and
    # linear should be CLOSE but not identical.
    assert abs(out_cubic.vstrike_fps - out_linear.vstrike_fps) < 50
    assert out_cubic.interpolation == "cubic"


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
    # NBL = 0.8 × V_strike at 5000 yd: V_strike=2279 → NBL=1823.2
    assert math.isclose(points[0].nbl_fps, 0.8 * 2279, abs_tol=1e-6)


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
    assert not points[1].refused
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
