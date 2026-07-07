"""Bearing sweep — runs a kernel across all relative bearings.

Implements the v1.6 historian-feedback "wind-rose" pen-vs-bearing
visualization. Sweeps target_angle (US convention) from 0° (bow/stern-on)
to 90° (perfect broadside) and mirrors to 4 quadrants, producing one row
per discrete bearing in [0°, 360°).

Pure-Python; no Qt dependency. The GUI bearing-sweep tab consumes the
output via a QAbstractTableModel; the CSV export consumes the same rows.

The bearing → target_angle mapping uses standard 4-fold symmetry,
assuming the ship is symmetric port/starboard and fore/aft (a reasonable
approximation for belt-armor analysis):

    target_angle_deg(bearing_deg) = abs(((bearing + 90) mod 180) - 90)

So:
    bearing   0° (bow-on)         → target_angle 0°
    bearing  45°                   → target_angle 45°
    bearing  90° (broadside SB)   → target_angle 90°
    bearing 135°                   → target_angle 45°
    bearing 180° (stern-on)        → target_angle 0°
    bearing 270° (broadside PT)   → target_angle 90°

The fixed non-azimuthal angle inputs (AoF, belt inclination, deck
inclination, target pitch/heel, yaw, hull flare) are kept constant
across the sweep.

Performance: the kernel runs once per unique target_angle (typically
91 calls for step=1.0°, 181 for step=0.5°), and the bearing axis is
expanded by lookup to 360/step rows.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from alpheidae.calc.kernels import PenetrationKernel, ShotInputs
from alpheidae.calc.result import Applicability, BoundedResult, Result
from alpheidae.geometry.compound_angle import (
    DetailedAngleInputs,
    ObliquityBreakdown,
    reduce_to_net_obliquity,
)


@dataclass(frozen=True, slots=True)
class BearingSweepRow:
    """One (bearing, target_angle, breakdown, inputs, result) record."""

    bearing_deg: float
    target_angle_deg: float
    obliquity_breakdown: ObliquityBreakdown
    inputs: ShotInputs
    result: Result | BoundedResult | None
    refusal_reason: str | None = None


def bearing_to_target_angle(bearing_deg: float) -> float:
    """Map a bearing in [0, 360) to the equivalent target_angle in [0, 90].

    Uses 4-fold symmetry. Inputs outside [0, 360) are wrapped via mod 360.
    """
    b = bearing_deg % 360.0
    return abs(((b + 90.0) % 180.0) - 90.0)


def sweep_full_circle(
    kernel: PenetrationKernel,
    base_shot_inputs: ShotInputs,
    base_angle_inputs: DetailedAngleInputs,
    *,
    step_deg: float = 1.0,
) -> list[BearingSweepRow]:
    """Sweep relative bearing across [0°, 360°) at ``step_deg`` increments.

    For each bearing:
      1. Map bearing → target_angle via 4-fold symmetry.
      2. Build a DetailedAngleInputs replacing target_angle_deg.
      3. Reduce to net obliquity.
      4. Build a ShotInputs replacing obliquity_deg + obliquity_breakdown.
      5. Run the kernel (caught: ValueError / NotImplementedError become
         refusal_reason on a row whose result is None).
      6. Record one BearingSweepRow per bearing.

    Caches per-target-angle kernel results so the kernel runs once per
    unique target_angle value (90/step + 1 calls for the [0, 90] axis).
    The bearing axis is then expanded by lookup to 360/step rows.

    The base inputs' ``obliquity_deg`` and ``target_angle_deg`` are both
    overwritten per row — callers may pass any sentinel value for them.

    Raises:
        ValueError: if step_deg ∉ (0, 90].
        ValueError: if 90 / step_deg is not an integer (within 1e-9 fp
            tolerance) — the quadrant symmetry cache holds target angles at
            multiples of step_deg, so a step that divides 360 but not 90
            (e.g. 8°) would silently snap bearings to wrong cached angles
            (bearing 96° → true target angle 84° → snapped to 80°).
    """
    if step_deg <= 0.0 or step_deg > 90.0:
        raise ValueError(f"step_deg must be in (0, 90]; got {step_deg}")
    n_quadrant_f = 90.0 / step_deg
    if abs(n_quadrant_f - round(n_quadrant_f)) > 1e-9:
        raise ValueError(
            f"step_deg={step_deg} does not divide 90° evenly; "
            "use 0.5, 1.0, 2.0, 5.0, etc."
        )
    n_bearings = int(round(360.0 / step_deg))

    # 1. Unique-target_angle cache, quantized to step_deg precision.
    cache: dict[float, BearingSweepRow] = {}
    n_unique = int(round(90.0 / step_deg)) + 1
    for i in range(n_unique):
        ta = round(min(i * step_deg, 90.0), 6)
        ang = replace(base_angle_inputs, target_angle_deg=ta)
        breakdown = reduce_to_net_obliquity(ang)
        inputs = replace(
            base_shot_inputs,
            obliquity_deg=breakdown.theta_net_deg,
            obliquity_breakdown=breakdown,
        )
        try:
            result = kernel.compute(inputs)
            refusal_reason: str | None = None
            # Kernels also refuse without raising: a NaN Result frame
            # (FACEHARD/Krupp/M79) or a computed-anyway Result carrying
            # Applicability.REFUSE (De Marre outside its envelope). Treat
            # both as refusal rows so the wind rose doesn't render nan/
            # out-of-envelope values as Y/N verdicts.
            if isinstance(result, Result) and (
                math.isnan(result.naval_limit_fps)
                or result.applicability.level is Applicability.REFUSE
            ):
                refusal_reason = (
                    result.applicability.message or "kernel refused"
                )
                result = None
        except (ValueError, NotImplementedError) as e:
            result = None
            refusal_reason = str(e)
        # The cache row carries bearing=NaN; bearing is set per expansion below.
        cache[ta] = BearingSweepRow(
            bearing_deg=float("nan"),
            target_angle_deg=ta,
            obliquity_breakdown=breakdown,
            inputs=inputs,
            result=result,
            refusal_reason=refusal_reason,
        )

    # 2. Expand to bearings via the symmetry mapping.
    rows: list[BearingSweepRow] = []
    for j in range(n_bearings):
        bearing = round(j * step_deg, 6)
        ta = round(bearing_to_target_angle(bearing), 6)
        cached = cache.get(ta)
        if cached is None:
            # Snap to nearest cached key (handles fp rounding at edges).
            ta_nearest = min(cache.keys(), key=lambda k: abs(k - ta))
            cached = cache[ta_nearest]
        rows.append(replace(cached, bearing_deg=bearing))
    return rows
