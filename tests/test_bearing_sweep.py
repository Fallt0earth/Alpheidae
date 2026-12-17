"""Bearing-sweep engine tests.

Covers the polar pen-vs-bearing sweep:
  - bearing → target angle mapping (port/starboard mirror only; the bow and
    stern quarters are distinct target angles)
  - port-side heel flip, fore/aft asymmetry with hull flare
  - sweep_full_circle row count + bearing axis closure
  - one kernel call per unique (target angle, heel, yaw)
  - the whole sweep against an independent one-ship model
  - refusal rows where the shell cannot reach the plate face
  - undocumented armor never gets a central value
  - JSON snapshot regression (net obliquity and NBL vs bearing)
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

import numpy as np
import pytest

from alpheidae.calc.bearing_sweep import (
    bearing_to_target_angle,
    sweep_full_circle,
)
from alpheidae.calc.de_marre import DeMarreKernel
from alpheidae.calc.kernels import PenetrationKernel, ShotInputs
from alpheidae.calc.m79apclc import M79APCLCKernel
from alpheidae.calc.result import (
    Applicability,
    ApplicabilityNote,
    BoundedResult,
    Result,
    ResultBracket,
    refused_result,
)
from alpheidae.data.models import (
    Armor,
    ArmorType,
    PqfBlock,
    PqfNeighbor,
    PqfNeighborRelationship,
)
from alpheidae.data.registry import RegistryBundle
from alpheidae.geometry.compound_angle import (
    DetailedAngleInputs,
    TargetClass,
    reduce_to_net_obliquity,
)

# ---------- bearing_to_target_angle mapping ----------------------------------


@pytest.mark.parametrize(
    "bearing,expected_target",
    [
        # Cardinal points: bow-on, starboard beam, stern-on, port beam
        (0.0, 0.0),
        (90.0, 90.0),
        (180.0, 180.0),
        (270.0, 90.0),
        # Starboard side: the bearing IS the target angle
        (45.0, 45.0),
        (60.0, 60.0),
        (120.0, 120.0),
        (135.0, 135.0),
        # Port side mirrors onto it: 360 - bearing
        (225.0, 135.0),
        (240.0, 120.0),
        (300.0, 60.0),
        (315.0, 45.0),
        # Wrap-around (360+x ≡ x)
        (360.0, 0.0),
        (450.0, 90.0),
    ],
)
def test_bearing_to_target_angle(bearing: float, expected_target: float) -> None:
    """Only port/starboard is mirrored. Bow and stern quarters are different
    target angles (45° and 135°): an earlier version folded all four quadrants
    onto 0-90°, which is wrong as soon as the plate has flare or the ship
    pitch — and silently so."""
    assert bearing_to_target_angle(bearing) == pytest.approx(expected_target, abs=1e-9)


# ---------- sweep_full_circle: row count + closure ---------------------------


class _RecordingKernel(PenetrationKernel):
    """Synthetic kernel that records its inputs and returns a deterministic NBL.

    NBL = 1000 + 10 * obliquity_deg (so kernel results vary visibly by bearing).
    Refuses (a NaN frame, as real kernels do) when obliquity ≥ 89.5°. Records
    every inputs.obliquity_deg call so tests can verify cache behavior.
    """

    name = "Recording"
    primary_target_class = "either"

    def __init__(self) -> None:
        self.calls: list[float] = []  # one entry per kernel invocation

    def applicable(self, inputs: ShotInputs) -> ApplicabilityNote:
        return ApplicabilityNote(Applicability.OK, "")

    def compute(self, inputs: ShotInputs):
        self.calls.append(inputs.obliquity_deg)
        if inputs.obliquity_deg >= 89.5:
            return refused_result(
                self.name, inputs.striking_velocity_fps,
                ApplicabilityNote(
                    Applicability.REFUSE,
                    f"grazing impact (Ob={inputs.obliquity_deg:.1f}°): refused"),
            )
        nbl = 1000.0 + 10.0 * inputs.obliquity_deg
        return Result(
            kernel=self.name,
            naval_limit_fps=nbl,
            holing_limit_fps=float("nan"),
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_nbl_of_strike=100.0 * inputs.striking_velocity_fps / nbl,
            pct_hbl_of_strike=float("nan"),
            bracket=ResultBracket(
                nbl_low_fps=nbl - 50, nbl_high_fps=nbl + 50,
                hbl_low_fps=float("nan"), hbl_high_fps=float("nan"),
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


def test_sweep_step_deg_must_divide_360(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    """The bearing axis must close on itself: step has to divide 360°."""
    inputs = _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8)
    with pytest.raises(ValueError, match="does not divide 360"):
        sweep_full_circle(_RecordingKernel(), inputs, _base_angles(), step_deg=7.0)
    # 8° divides 360 (45 bearings). Every bearing is reduced at its own
    # target angle, so nothing needs the step to divide 90 any more.
    rows = sweep_full_circle(_RecordingKernel(), inputs, _base_angles(), step_deg=8.0)
    assert len(rows) == 45
    assert [r.bearing_deg for r in rows[:3]] == [0.0, 8.0, 16.0]
    assert rows[12].bearing_deg == 96.0 and rows[12].target_angle_deg == 96.0


def test_sweep_step_deg_bounds(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    """step_deg ∉ (0, 180] raises ValueError."""
    inputs = _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8)
    angles = _base_angles()
    with pytest.raises(ValueError, match="step_deg must be"):
        sweep_full_circle(_RecordingKernel(), inputs, angles, step_deg=0.0)
    with pytest.raises(ValueError, match="step_deg must be"):
        sweep_full_circle(_RecordingKernel(), inputs, angles, step_deg=-1.0)
    with pytest.raises(ValueError, match="step_deg must be"):
        sweep_full_circle(_RecordingKernel(), inputs, angles, step_deg=200.0)
    assert len(sweep_full_circle(_RecordingKernel(), inputs, angles, step_deg=120.0)) == 3


# ---------- symmetry: what is mirrored and what is not ------------------------


def test_vertical_belt_is_symmetric_fore_aft_and_port_starboard(
    armor_us_class_a_wwii, shell_us_ap_mk8,
) -> None:
    """A vertical belt with no flare, heel, pitch or yaw presents the same
    obliquity on all four quarters — as a RESULT of the geometry, with each
    quarter reduced at its own target angle."""
    rows = sweep_full_circle(
        _RecordingKernel(),
        _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        _base_angles(),
        step_deg=1.0,
    )
    by_bearing = {row.bearing_deg: row for row in rows}
    assert [by_bearing[b].target_angle_deg for b in (45.0, 135.0, 225.0, 315.0)] == [
        45.0, 135.0, 135.0, 45.0]
    ref = by_bearing[45.0].result.naval_limit_fps
    for b in (135.0, 225.0, 315.0):
        assert by_bearing[b].result.naval_limit_fps == pytest.approx(ref, abs=1e-6)


def test_hull_flare_breaks_fore_aft_symmetry_but_not_port_starboard(
    armor_us_class_a_wwii, shell_us_ap_mk8,
) -> None:
    """A plate on the forward flare faces partly toward the bow: it is struck
    more squarely from ahead of the beam than from abaft it. Port and
    starboard still match (the ship is symmetric)."""
    angles = DetailedAngleInputs(
        angle_of_fall_deg=14.92, target_angle_deg=90.0, hull_flare_deg=10.0)
    rows = sweep_full_circle(
        _RecordingKernel(), _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        angles, step_deg=5.0)
    by_bearing = {row.bearing_deg: row for row in rows}
    ahead, abaft = by_bearing[60.0], by_bearing[120.0]
    assert ahead.obliquity_breakdown.theta_net_deg < abaft.obliquity_breakdown.theta_net_deg - 15.0
    for b, mirror in ((60.0, 300.0), (120.0, 240.0)):
        assert by_bearing[mirror].obliquity_breakdown.theta_net_deg == pytest.approx(
            by_bearing[b].obliquity_breakdown.theta_net_deg, abs=1e-9)
    # Each row is exactly the reducer's answer at that row's own target angle.
    for b in (60.0, 120.0):
        direct = reduce_to_net_obliquity(DetailedAngleInputs(
            angle_of_fall_deg=14.92, target_angle_deg=b, hull_flare_deg=10.0))
        assert by_bearing[b].obliquity_breakdown.theta_net_deg == direct.theta_net_deg


def test_heel_is_flipped_on_the_port_side(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    """`target_heel_deg` describes the starboard side (+ = heeled toward a
    firer to starboard). A ship listing toward the starboard firer shows her
    PORT side high to a firer on the port beam, so the sign flips there."""
    angles = DetailedAngleInputs(
        angle_of_fall_deg=14.92, target_angle_deg=90.0, target_heel_deg=5.0)
    kernel = _RecordingKernel()
    rows = sweep_full_circle(
        kernel, _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8), angles, step_deg=90.0)
    by_bearing = {row.bearing_deg: row for row in rows}
    stbd = reduce_to_net_obliquity(DetailedAngleInputs(
        angle_of_fall_deg=14.92, target_angle_deg=90.0, target_heel_deg=5.0))
    port = reduce_to_net_obliquity(DetailedAngleInputs(
        angle_of_fall_deg=14.92, target_angle_deg=90.0, target_heel_deg=-5.0))
    assert by_bearing[90.0].obliquity_breakdown.theta_net_deg == stbd.theta_net_deg
    assert by_bearing[270.0].obliquity_breakdown.theta_net_deg == port.theta_net_deg
    assert abs(stbd.theta_net_deg - port.theta_net_deg) == pytest.approx(10.0, abs=1e-6)


def test_yaw_is_the_shells_and_flips_on_the_port_side(
    armor_us_class_a_wwii, shell_us_ap_mk8,
) -> None:
    """`yaw_deg` is +ve toward the target's bow and describes a starboard
    hit. The same shell, with the same attitude, striking the port side is
    yawed toward the STERN - the bow lies on the firer's other hand."""
    angles = DetailedAngleInputs(angle_of_fall_deg=20.0, target_angle_deg=90.0, yaw_deg=8.0)
    rows = sweep_full_circle(
        _RecordingKernel(), _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        angles, step_deg=30.0)
    by_bearing = {row.bearing_deg: row for row in rows}

    def direct(target_angle: float, yaw: float) -> float:
        return reduce_to_net_obliquity(DetailedAngleInputs(
            angle_of_fall_deg=20.0, target_angle_deg=target_angle, yaw_deg=yaw)).theta_net_deg

    assert by_bearing[60.0].obliquity_breakdown.theta_net_deg == direct(60.0, +8.0)
    assert by_bearing[300.0].obliquity_breakdown.theta_net_deg == direct(60.0, -8.0)
    assert by_bearing[300.0].obliquity_breakdown.theta_net_deg != pytest.approx(
        by_bearing[60.0].obliquity_breakdown.theta_net_deg, abs=1.0)


# ---------- the whole sweep against an independent model -----------------------


def _rotation(axis, deg: float) -> np.ndarray:
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    t = math.radians(deg)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * k + (1 - math.cos(t)) * (k @ k)


def _one_ship_obliquity(bearing: float, *, aof: float, incl: float, deck: float,
                        flare: float, heel_stbd: float, pitch: float,
                        yaw_right: float, target_class: TargetClass) -> float:
    """ONE ship in a fixed attitude (listing `heel_stbd` to starboard, bow up
    by `pitch`) and ONE shell attitude (its approach shifted by half of
    `yaw_right` to the firer's right), with the firer walked clockwise round
    the ship. Written from the conventions alone - world axes, rigid-body
    rotations, a dot product - with nothing taken from the module under test.
    """
    up = np.array([0.0, 0.0, 1.0])
    fwd = np.array([0.0, 1.0, 0.0])
    stbd = np.array([1.0, 0.0, 0.0])
    starboard_struck = (bearing % 360.0) <= 180.0
    outboard = stbd if starboard_struck else -stbd
    # Target angle on the struck side, and the half-yaw shift. To a firer
    # looking at the starboard side the bow is on the right; at the port side
    # it is on the left - so the same yaw is toward the bow on one side only.
    target_angle = bearing if starboard_struck else 360.0 - bearing
    toward_bow = yaw_right if starboard_struck else -yaw_right
    approach = math.radians(target_angle - 0.5 * toward_bow)
    a = math.radians(aof)
    to_firer = (math.cos(a) * (math.cos(approach) * fwd + math.sin(approach) * outboard)
                + math.sin(a) * up)
    attitude = _rotation(-stbd, -pitch) @ _rotation(fwd, heel_stbd)
    if target_class is TargetClass.DECK:
        normal = math.cos(math.radians(deck)) * up + math.sin(math.radians(deck)) * outboard
    elif target_class is TargetClass.TRANSVERSE_BULKHEAD:
        facing = fwd if target_angle <= 90 else -fwd
        normal = math.cos(math.radians(incl)) * facing - math.sin(math.radians(incl)) * up
    else:
        side = math.cos(math.radians(flare)) * outboard + math.sin(math.radians(flare)) * fwd
        normal = math.cos(math.radians(incl)) * side - math.sin(math.radians(incl)) * up
    cos_angle = float(to_firer @ (attitude @ normal))
    return math.degrees(math.acos(max(-1.0, min(1.0, cos_angle))))


def test_sweep_matches_an_independent_one_ship_model(
    armor_us_class_a_wwii, shell_us_ap_mk8,
) -> None:
    """Every row of 30 random ships x 72 bearings, all seven plate classes,
    with inclination, camber, flare, list, pitch and yaw: the sweep's net
    obliquity is the angle the independent model gives. This is what checks
    the port side (heel and yaw flipped, everything else mirrored) - a
    port/starboard comparison inside the sweep would compare a cached row
    with itself."""
    rng = random.Random(3)
    kernel = _RecordingKernel()
    shot = _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8)
    worst = 0.0
    seen: set[TargetClass] = set()
    for _ in range(30):
        cls = rng.choice(list(TargetClass))
        seen.add(cls)
        kw = dict(
            angle_of_fall_deg=rng.uniform(5, 50), belt_inclination_deg=rng.uniform(-10, 20),
            deck_inclination_deg=rng.uniform(0, 4), hull_flare_deg=rng.uniform(-15, 15),
            target_heel_deg=rng.uniform(-12, 12), target_pitch_deg=rng.uniform(-5, 5),
            yaw_deg=rng.uniform(-8, 8), target_class=cls,
        )
        rows = sweep_full_circle(kernel, shot, DetailedAngleInputs(**kw), step_deg=5.0)
        assert len(rows) == 72
        for row in rows:
            expected = _one_ship_obliquity(
                row.bearing_deg, aof=kw["angle_of_fall_deg"], incl=kw["belt_inclination_deg"],
                deck=kw["deck_inclination_deg"], flare=kw["hull_flare_deg"],
                heel_stbd=kw["target_heel_deg"], pitch=kw["target_pitch_deg"],
                yaw_right=kw["yaw_deg"], target_class=cls)
            if cls is TargetClass.TRANSVERSE_BULKHEAD and abs(row.target_angle_deg - 90.0) <= 4.0:
                # The module picks the bulkhead's facing from the target angle,
                # the model from the same rule; within half the yaw of the
                # beam the module reports "cannot strike" (obliquity >= 85°).
                continue
            worst = max(worst, abs(expected - row.obliquity_breakdown.theta_net_deg))
    assert len(seen) >= 5
    assert worst < 1e-6


# ---------- caching: kernel called once per unique target_angle --------------


def test_kernel_called_once_per_unique_target_angle(
    armor_us_class_a_wwii, shell_us_ap_mk8
) -> None:
    """For step_deg=1.0° there are 181 target angles (0..180). The two end-on
    ones cannot strike a vertical side plate at all and never reach the
    kernel, so it runs 179 times; the port side is expanded by lookup."""
    kernel = _RecordingKernel()
    rows = sweep_full_circle(
        kernel,
        _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        _base_angles(),
        step_deg=1.0,
    )
    assert len(rows) == 360
    assert len(kernel.calls) == 179


def test_heel_or_yaw_doubles_the_work_only_where_it_must(
    armor_us_class_a_wwii, shell_us_ap_mk8,
) -> None:
    """With heel, or yaw, the port side differs from starboard, so it is
    computed."""
    # 360 bearings less the ones from which the shell cannot reach a side
    # plate at all: bow-on and stern-on with heel (2); with 4° of yaw the
    # approach is shifted 2°, which takes out target angles 0-2 on the
    # starboard side and 178-179 on the port side (5).
    for extra, calls in ((dict(target_heel_deg=3.0), 358), (dict(yaw_deg=4.0), 355)):
        kernel = _RecordingKernel()
        angles = DetailedAngleInputs(
            angle_of_fall_deg=14.92, target_angle_deg=90.0, **extra)
        rows = sweep_full_circle(
            kernel, _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8), angles, step_deg=1.0)
        assert len(kernel.calls) == calls, extra
        assert sum(not row.obliquity_breakdown.can_strike for row in rows) == 360 - calls


# ---------- refusal rows ------------------------------------------------------


def test_refusal_rows_at_bow_on_and_stern_on(
    armor_us_class_a_wwii, shell_us_ap_mk8
) -> None:
    """End-on, a shell cannot reach the outer face of a vertical side plate.
    The row is a refusal with that reason and the kernel is not asked."""
    kernel = _RecordingKernel()
    rows = sweep_full_circle(
        kernel,
        _base_inputs(armor_us_class_a_wwii, shell_us_ap_mk8),
        _base_angles(),
        step_deg=0.5,
    )
    by_bearing = {row.bearing_deg: row for row in rows}
    for end_on in (0.0, 180.0):
        row = by_bearing[end_on]
        assert row.result is None
        assert "cannot reach" in row.refusal_reason
        assert not row.obliquity_breakdown.can_strike
    assert max(kernel.calls) < 90.0
    # A kernel refusal (obliquity ≥ 89.5° here; half a degree off the bow the
    # net angle is 89.52°) is a refusal row too, carrying the kernel's reason.
    near = by_bearing[0.5]
    assert near.result is None and "grazing" in near.refusal_reason
    # Broadside row (bearing 90°) still computes
    broadside_row = by_bearing[90.0]
    assert broadside_row.result is not None
    assert broadside_row.refusal_reason is None


def test_undocumented_armor_never_gets_a_central_value(shell_us_ap_mk8) -> None:
    """The wind rose calls the kernel for every bearing; an armor of
    undocumented quality must come out as bounds (with a registry to resolve
    its neighbors) or refusals (without) — never as plain numbers."""
    good = Armor(
        id="XX_good", nation="XX", name="good", type=ArmorType.HOMOGENEOUS,
        years=(1900, 1945), bhn=220.0, pct_elongation=0.25,
        pqf_m79apclc=PqfBlock(is_sourced=True, value=1.0))
    unsourced = Armor(
        id="XX_unsourced", nation="XX", name="unsourced", type=ArmorType.HOMOGENEOUS,
        years=(1900, 1945), bhn=220.0, pct_elongation=0.25,
        pqf_m79apclc=PqfBlock(is_sourced=False, pqf_neighbors=[
            PqfNeighbor(id="XX_good", relationship=PqfNeighborRelationship.UPPER)]))
    base = ShotInputs(
        projectile_diameter_in=16.0, projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None, striking_velocity_fps=1740.0,
        obliquity_deg=0.0, plate_thickness_in=8.0, armor=unsourced, shell=shell_us_ap_mk8)

    rows = sweep_full_circle(M79APCLCKernel(), base, _base_angles(), step_deg=30.0)
    assert all(r.result is None for r in rows)
    assert "unsourced" in rows[3].refusal_reason

    registry = RegistryBundle(armors={good.id: good, unsourced.id: unsourced})
    rows = sweep_full_circle(
        M79APCLCKernel(), base, _base_angles(), step_deg=30.0, registry=registry)
    beam = rows[3]
    assert beam.bearing_deg == 90.0
    assert isinstance(beam.result, BoundedResult)
    assert math.isnan(beam.result.nbl_low_fps) and math.isfinite(beam.result.nbl_high_fps)
    assert not any(isinstance(r.result, Result) for r in rows)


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


# ---------- integration against real kernels ----------------------------------


def _iowa_vs_8in_sts(armor, shell) -> ShotInputs:
    return ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=2000.0,
        striking_velocity_fps=1740.0,
        obliquity_deg=0.0,
        plate_thickness_in=8.0,
        armor=armor,
        shell=shell,
    )


def test_sweep_with_de_marre_kernel_respects_its_envelope(
    armor_us_sts_b_wwii, shell_us_ap_mk8
) -> None:
    """De Marre is valid to 30° obliquity. Around the beam it answers; further
    round it REFUSES (the wind rose must show a gap there, not an
    out-of-envelope number)."""
    angles = DetailedAngleInputs(angle_of_fall_deg=14.92, target_angle_deg=90.0)
    rows = sweep_full_circle(
        DeMarreKernel(), _iowa_vs_8in_sts(armor_us_sts_b_wwii, shell_us_ap_mk8),
        angles, step_deg=10.0)
    assert len(rows) == 36
    by_bearing = {row.bearing_deg: row for row in rows}
    for row in rows:
        ob = row.obliquity_breakdown.theta_net_deg
        if ob <= 30.0:
            assert row.result is not None and math.isfinite(row.result.naval_limit_fps)
        else:
            assert row.result is None and row.refusal_reason
    assert by_bearing[90.0].result is not None and by_bearing[270.0].result is not None
    assert "30" in by_bearing[40.0].refusal_reason
    assert "cannot reach" in by_bearing[0.0].refusal_reason


# ---------- JSON snapshot regression ----------------------------------------


_SNAPSHOT_PATH = (
    Path(__file__).parent / "fixtures" / "bearing_sweep"
    / "m79apclc_iowa_sts_8in_at_20kyd.json"
)


def test_snapshot_m79apclc_iowa_sts(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """Regression snapshot: M79APCLC / 16-in 2,700-lb AP / 8 in STS / angle of
    fall 14.92° / belt inclined 19° (top outboard), every 5° of bearing.

    The inclined belt is deliberate: off the beam its obliquity is NOT the
    cosine product of the two angles, so the snapshot pins the plate-normal
    geometry as well as the kernel. Net obliquity is pinned to 1e-4°, NBL to
    0.01 ft/s. The snapshot is never written by this test.
    """
    angles = DetailedAngleInputs(
        angle_of_fall_deg=14.92, target_angle_deg=90.0, belt_inclination_deg=19.0)
    rows = sweep_full_circle(
        M79APCLCKernel(), _iowa_vs_8in_sts(armor_us_sts_b_wwii, shell_us_ap_mk8),
        angles, step_deg=5.0)

    actual = []
    for row in rows:
        entry = {
            "bearing": row.bearing_deg,
            "target_angle": row.target_angle_deg,
            "theta_net_deg": round(row.obliquity_breakdown.theta_net_deg, 4),
        }
        if row.result is None:
            entry["refused"] = True
        else:
            entry["nbl_fps"] = round(row.result.naval_limit_fps, 2)
        actual.append(entry)

    expected = json.loads(_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    assert len(actual) == len(expected) == 72
    for a, e in zip(actual, expected):
        assert a["bearing"] == e["bearing"]
        assert a["target_angle"] == e["target_angle"]
        assert a["theta_net_deg"] == pytest.approx(e["theta_net_deg"], abs=1e-4)
        assert a.get("refused", False) == e.get("refused", False), e
        if not e.get("refused"):
            assert a["nbl_fps"] == pytest.approx(e["nbl_fps"], abs=0.01), e
    # At the beam the inclination simply adds to the angle of fall.
    beam = next(e for e in expected if e["bearing"] == 90.0)
    assert beam["theta_net_deg"] == pytest.approx(14.92 + 19.0, abs=1e-4)
