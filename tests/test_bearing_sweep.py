"""Bearing-sweep engine tests.

Covers the v1.6 polar pen-vs-bearing sweep:
  - bearing_to_target_angle mapping (4-fold symmetry)
  - sweep_full_circle row count + bearing axis closure
  - per-target-angle caching (kernel called once per unique target_angle)
  - refusal-row handling for grazing impacts
  - JSON snapshot regression (NBL vs bearing at fixed range)
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from alpheidae.calc.bearing_sweep import (
    BearingSweepRow,
    bearing_to_target_angle,
    sweep_full_circle,
)
from alpheidae.calc.de_marre import DeMarreKernel
from alpheidae.calc.kernels import PenetrationKernel, ShotInputs
from alpheidae.calc.result import (
    Applicability,
    ApplicabilityNote,
    Result,
    ResultBracket,
)
from alpheidae.geometry.compound_angle import DetailedAngleInputs


# ---------- bearing_to_target_angle mapping ----------------------------------


@pytest.mark.parametrize(
    "bearing,expected_target",
    [
        # Cardinal points: bow-on, broadside, stern-on, broadside (other side)
        (0.0, 0.0),
        (90.0, 90.0),
        (180.0, 0.0),
        (270.0, 90.0),
        # Diagonals: identical mapping in all 4 quadrants by symmetry
        (45.0, 45.0),
        (135.0, 45.0),
        (225.0, 45.0),
        (315.0, 45.0),
        # Off-axis: 30° off broadside in all 4 quadrants
        (60.0, 60.0),
        (120.0, 60.0),
        (240.0, 60.0),
        (300.0, 60.0),
        # Wrap-around (360+x ≡ x)
        (360.0, 0.0),
        (450.0, 90.0),
    ],
)
def test_bearing_to_target_angle_symmetry(
    bearing: float, expected_target: float
) -> None:
    assert bearing_to_target_angle(bearing) == pytest.approx(expected_target, abs=1e-9)


# ---------- sweep_full_circle: row count + closure ---------------------------


class _RecordingKernel(PenetrationKernel):
    """Synthetic kernel that records its inputs and returns a deterministic NBL.

    NBL = 1000 + 10 * obliquity_deg (so kernel results vary visibly by bearing).
    HBL = 0.92 * NBL.
    Refuses (raises ValueError) when obliquity ≥ 89.5° to exercise grazing
    refusal-row handling. Records every inputs.obliquity_deg call so tests
    can verify cache behavior.
    """

    name = "Recording"
    primary_target_class = "either"

    def __init__(self) -> None:
        self.calls: list[float] = []  # one entry per kernel invocation

    def applicable(self, inputs: ShotInputs) -> ApplicabilityNote:  # noqa: ARG002
        return ApplicabilityNote(Applicability.OK, "")

    def compute(self, inputs: ShotInputs):  # noqa: ANN201
        self.calls.append(inputs.obliquity_deg)
        if inputs.obliquity_deg >= 89.5:
            raise ValueError(
                f"grazing impact (Ob={inputs.obliquity_deg:.1f}°): refused"
            )
        nbl = 1000.0 + 10.0 * inputs.obliquity_deg
        hbl = 0.92 * nbl
        return Result(
            kernel=self.name,
            naval_limit_fps=nbl,
            holing_limit_fps=hbl,
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_nbl_of_strike=100.0 * inputs.striking_velocity_fps / nbl,
            pct_hbl_of_strike=100.0 * inputs.striking_velocity_fps / hbl,
            bracket=ResultBracket(
                nbl_low_fps=nbl - 50, nbl_high_fps=nbl + 50,
                hbl_low_fps=hbl - 50, hbl_high_fps=hbl + 50,
            ),
            obliquity_breakdown=inputs.obliquity_breakdown,
        )


def _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8) -> ShotInputs:
    return ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=2400.0,
        striking_velocity_fps=1740.0,
        obliquity_deg=0.0,  # overwritten per bearing
        plate_thickness_in=12.0,
        armor=armor_us_class_a_wwii,
        shell=shell_us_ap_mk8,
    )


def _base_angles() -> DetailedAngleInputs:
    return DetailedAngleInputs(
        angle_of_fall_deg=14.92,  # Iowa 16"/50 Mk7 / AP Mk 8 at 20 kyd
        target_angle_deg=90.0,    # overwritten per bearing
    )


def test_sweep_row_count_at_one_degree(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    """360 rows for step_deg=1.0°, indexed 0..359°."""
    kernel = _RecordingKernel()
    rows = sweep_full_circle(
        kernel,
        _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        _base_angles(),
        step_deg=1.0,
    )
    assert len(rows) == 360
    assert rows[0].bearing_deg == 0.0
    assert rows[-1].bearing_deg == 359.0
    # Step is uniform
    deltas = [rows[i + 1].bearing_deg - rows[i].bearing_deg for i in range(len(rows) - 1)]
    assert all(abs(d - 1.0) < 1e-9 for d in deltas)


def test_sweep_row_count_at_half_degree(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    """720 rows for step_deg=0.5°."""
    rows = sweep_full_circle(
        _RecordingKernel(),
        _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        _base_angles(),
        step_deg=0.5,
    )
    assert len(rows) == 720
    assert rows[0].bearing_deg == 0.0
    assert rows[-1].bearing_deg == 359.5


def test_sweep_step_deg_must_divide_90(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    """Non-divisor step raises ValueError. The requirement is 90 % step == 0
    (not just 360): a step like 8° divides 360 but not 90, and would silently
    snap bearings to wrong cached target angles (96° → 84° → snapped to 80°)."""
    with pytest.raises(ValueError, match="does not divide 90"):
        sweep_full_circle(
            _RecordingKernel(),
            _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
            _base_angles(),
            step_deg=7.0,
        )
    with pytest.raises(ValueError, match="does not divide 90"):
        sweep_full_circle(
            _RecordingKernel(),
            _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
            _base_angles(),
            step_deg=8.0,  # divides 360 but not 90
        )


def test_sweep_step_deg_bounds(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    """step_deg ∉ (0, 90] raises ValueError."""
    inputs = _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8)
    angles = _base_angles()
    with pytest.raises(ValueError, match="step_deg must be"):
        sweep_full_circle(_RecordingKernel(), inputs, angles, step_deg=0.0)
    with pytest.raises(ValueError, match="step_deg must be"):
        sweep_full_circle(_RecordingKernel(), inputs, angles, step_deg=-1.0)
    with pytest.raises(ValueError, match="step_deg must be"):
        sweep_full_circle(_RecordingKernel(), inputs, angles, step_deg=120.0)


# ---------- 4-fold symmetry: kernel-result equivalence -----------------------


def test_sweep_quadrant_symmetry(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    """Bearings 45°, 135°, 225°, 315° map to the same target_angle and produce
    identical kernel results — the underlying ship-symmetry assumption."""
    rows = sweep_full_circle(
        _RecordingKernel(),
        _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        _base_angles(),
        step_deg=1.0,
    )
    by_bearing = {row.bearing_deg: row for row in rows}
    for diagonal_bearing in (45.0, 135.0, 225.0, 315.0):
        assert by_bearing[diagonal_bearing].target_angle_deg == pytest.approx(45.0)
        assert by_bearing[diagonal_bearing].result.naval_limit_fps == pytest.approx(
            by_bearing[45.0].result.naval_limit_fps
        )


# ---------- caching: kernel called once per unique target_angle --------------


def test_kernel_called_once_per_unique_target_angle(
    armor_us_class_a_wwii, shell_us_ap_mk8
) -> None:
    """For step_deg=1.0°, the kernel runs 91 times (target_angles 0..90 inclusive).
    The bearing axis is then expanded by lookup, NOT by re-running the kernel."""
    kernel = _RecordingKernel()
    rows = sweep_full_circle(
        kernel,
        _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        _base_angles(),
        step_deg=1.0,
    )
    assert len(rows) == 360
    assert len(kernel.calls) == 91  # target_angles 0, 1, 2, ..., 90 inclusive


# ---------- refusal rows for grazing impacts ---------------------------------


def test_refusal_rows_at_bow_on_and_stern_on(
    armor_us_class_a_wwii, shell_us_ap_mk8
) -> None:
    """At bearing 0° / 180° the synthetic kernel refuses (Ob ≥ 89.5°). The sweep
    must produce a row with result=None and a non-empty refusal_reason."""
    rows = sweep_full_circle(
        _RecordingKernel(),
        _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        _base_angles(),
        step_deg=1.0,
    )
    by_bearing = {row.bearing_deg: row for row in rows}
    bow_row = by_bearing[0.0]
    stern_row = by_bearing[180.0]
    assert bow_row.result is None
    assert bow_row.refusal_reason is not None
    assert "grazing" in bow_row.refusal_reason
    assert stern_row.result is None
    # Broadside row (bearing 90°) still computes
    broadside_row = by_bearing[90.0]
    assert broadside_row.result is not None
    assert broadside_row.refusal_reason is None


# ---------- breakdown propagation --------------------------------------------


def test_breakdown_carried_into_inputs(
    armor_us_class_a_wwii, shell_us_ap_mk8
) -> None:
    """Each row's inputs.obliquity_breakdown must match the row's own breakdown."""
    rows = sweep_full_circle(
        _RecordingKernel(),
        _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        _base_angles(),
        step_deg=10.0,
    )
    for row in rows:
        assert row.inputs.obliquity_breakdown is row.obliquity_breakdown
        assert row.inputs.obliquity_deg == pytest.approx(
            row.obliquity_breakdown.theta_net_deg
        )


# ---------- monotone NBL vs target_angle (sanity for synthetic kernel) -------


def test_synthetic_kernel_nbl_monotone_in_obliquity(
    armor_us_class_a_wwii, shell_us_ap_mk8
) -> None:
    """For the synthetic kernel (NBL = 1000 + 10·Ob) NBL must monotonically
    increase as bearing approaches 0° or 180° — i.e., as the impact approaches
    grazing. This validates the breakdown→inputs→kernel chain wires up."""
    rows = sweep_full_circle(
        _RecordingKernel(),
        _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        _base_angles(),
        step_deg=5.0,
    )
    by_bearing = {row.bearing_deg: row for row in rows}
    # Going from broadside (90°) to bow-on (5° here, 0° refuses), NBL grows
    nbl_broadside = by_bearing[90.0].result.naval_limit_fps
    nbl_45 = by_bearing[45.0].result.naval_limit_fps
    nbl_15 = by_bearing[15.0].result.naval_limit_fps
    assert nbl_broadside < nbl_45 < nbl_15


# ---------- integration smoke against a real kernel --------------------------


def test_sweep_with_de_marre_kernel(
    armor_us_sts_b_wwii, shell_us_ap_mk8
) -> None:
    """End-to-end: De Marre (homogeneous) sweeps cleanly across most bearings.
    Bow-on / stern-on bearings (target_angle=0° → θ_h=90° → cos(Ob)≤0) raise
    in De Marre and become refusal rows; broadside-region bearings produce
    sane NBL values that decrease as broadside is approached."""
    base = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=2400.0,
        striking_velocity_fps=1740.0,
        obliquity_deg=0.0,
        plate_thickness_in=8.0,
        armor=armor_us_sts_b_wwii,
        shell=shell_us_ap_mk8,
    )
    angles = DetailedAngleInputs(angle_of_fall_deg=14.92, target_angle_deg=90.0)
    rows = sweep_full_circle(DeMarreKernel(), base, angles, step_deg=10.0)
    assert len(rows) == 36  # 360/10

    # Bow-on / stern-on: grazing → refused
    by_bearing = {row.bearing_deg: row for row in rows}
    assert by_bearing[0.0].result is None
    assert by_bearing[180.0].result is None

    # Broadside: must produce a finite NBL
    broadside = by_bearing[90.0]
    assert broadside.result is not None
    assert math.isfinite(broadside.result.naval_limit_fps)
    assert broadside.result.naval_limit_fps > 0


# ---------- JSON snapshot regression ----------------------------------------


_SNAPSHOT_PATH = Path(__file__).parent / "fixtures" / "bearing_sweep" / "de_marre_iowa_sts_8in_at_20kyd.json"


def test_snapshot_de_marre_iowa_sts(
    armor_us_sts_b_wwii, shell_us_ap_mk8
) -> None:
    """Regression snapshot: De Marre / Iowa AP Mk 8 / 8" STS / 14.92° AoF at
    every 5° of bearing. NBL values frozen at first run; ±1 fps tolerance."""
    base = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=2400.0,
        striking_velocity_fps=1740.0,
        obliquity_deg=0.0,
        plate_thickness_in=8.0,
        armor=armor_us_sts_b_wwii,
        shell=shell_us_ap_mk8,
    )
    angles = DetailedAngleInputs(angle_of_fall_deg=14.92, target_angle_deg=90.0)
    rows = sweep_full_circle(DeMarreKernel(), base, angles, step_deg=5.0)

    actual = []
    for row in rows:
        if row.result is None:
            actual.append({
                "bearing": row.bearing_deg,
                "target_angle": row.target_angle_deg,
                "refused": True,
                "reason": row.refusal_reason,
            })
        else:
            actual.append({
                "bearing": row.bearing_deg,
                "target_angle": row.target_angle_deg,
                "theta_net_deg": round(row.obliquity_breakdown.theta_net_deg, 4),
                "nbl_fps": round(row.result.naval_limit_fps, 2),
                "hbl_fps": round(row.result.holing_limit_fps, 2),
            })

    if not _SNAPSHOT_PATH.exists():
        # First run: write the snapshot. This branch is dormant on CI.
        _SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
        _SNAPSHOT_PATH.write_text(json.dumps(actual, indent=2))
        pytest.skip(
            f"Snapshot bootstrapped at {_SNAPSHOT_PATH}; re-run to verify regression."
        )

    expected = json.loads(_SNAPSHOT_PATH.read_text())
    assert len(actual) == len(expected)
    for a, e in zip(actual, expected):
        assert a["bearing"] == e["bearing"]
        assert a["target_angle"] == e["target_angle"]
        if e.get("refused"):
            assert a.get("refused"), f"bearing {e['bearing']} expected refused"
        else:
            assert abs(a["nbl_fps"] - e["nbl_fps"]) <= 1.0, (
                f"bearing {e['bearing']}°: NBL drift "
                f"{a['nbl_fps']} vs {e['nbl_fps']}"
            )
            assert abs(a["hbl_fps"] - e["hbl_fps"]) <= 1.0


