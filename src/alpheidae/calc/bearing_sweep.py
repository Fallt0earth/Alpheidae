"""Bearing sweep — runs a kernel across all relative bearings.

Implements the v1.6 historian-feedback "wind-rose" pen-vs-bearing
visualization: one row per relative bearing of the FIRER from the target's
bow, clockwise, in [0°, 360°).

Pure-Python; no Qt dependency. The GUI bearing-sweep tab consumes the
output via a QAbstractTableModel; the CSV export consumes the same rows.

Bearing → geometry:

    bearing   0°            target bow-on to the firer   target_angle   0°
    bearing  90°            firer on the starboard beam  target_angle  90°
    bearing 180°            target stern-on              target_angle 180°
    bearing 270°            firer on the port beam       target_angle  90°

i.e. target_angle = bearing on the starboard side and 360° − bearing on the
port side. The sweep is ONE physical situation looked at from every bearing.
The ship is taken to be built symmetric port/starboard, so belt and deck
inclination, hull flare (a forward plate faces the bow on both sides) and
target pitch carry over unchanged to the port side. Two inputs do not:

  * HEEL belongs to the ship. The base `target_heel_deg` describes the
    starboard side (+ve = heeled toward a firer to starboard), so for
    port-side bearings its sign is flipped — a ship listing to starboard shows
    its port side high.
  * YAW belongs to the shell. The reducer's `yaw_deg` is +ve toward the
    target's bow; the base value describes a starboard-side hit. A shell with
    that same attitude striking the port side is yawed toward the STERN (the
    bow lies on the firer's other hand), so the sign is flipped there too.

Nothing is mirrored fore-and-aft: with hull flare or pitch the bow and stern
quarters genuinely differ, and the reducer handles target angles past the beam
directly.

Performance: the kernel runs once per unique (target_angle, heel, yaw)
triple — one side of the ship when neither heel nor yaw is set, since the
port side then repeats the starboard — and the bearing axis is expanded by
lookup.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from alpheidae.calc.kernels import PenetrationKernel, ShotInputs
from alpheidae.calc.result import BoundedResult, Result
from alpheidae.calc.uncertainty import _ArmorRegistry, compute_shot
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
    """Map a relative bearing in [0, 360) to the US target angle in [0, 180].

    Starboard-side bearings (0-180°) are the target angle itself; port-side
    bearings mirror onto it. Inputs outside [0, 360) are wrapped via mod 360.
    """
    b = bearing_deg % 360.0
    return b if b <= 180.0 else 360.0 - b


def _is_port_side(bearing_deg: float) -> bool:
    return (bearing_deg % 360.0) > 180.0


def sweep_full_circle(
    kernel: PenetrationKernel,
    base_shot_inputs: ShotInputs,
    base_angle_inputs: DetailedAngleInputs,
    *,
    step_deg: float = 1.0,
    registry: _ArmorRegistry | None = None,
) -> list[BearingSweepRow]:
    """Sweep relative bearing across [0°, 360°) at ``step_deg`` increments.

    For each bearing:
      1. Map bearing → target angle (and flip the heel sign on the port side).
      2. Build a DetailedAngleInputs with that target angle / heel.
      3. Reduce to net obliquity.
      4. Build a ShotInputs replacing obliquity_deg + obliquity_breakdown.
      5. Run the kernel through `uncertainty.compute_shot` (without the
         V-band bracket). A kernel refusal — a NaN Result frame — becomes a
         row whose result is None with the reason in refusal_reason; so does
         a bearing from which the shell cannot reach the plate's outer face
         at all (no kernel call). An armor with undocumented plate quality
         gives BoundedResult rows when `registry` is supplied to resolve its
         neighbor armors, refusal rows otherwise — never a central value.
      6. Record one BearingSweepRow per bearing.

    The base inputs' ``obliquity_deg`` and ``target_angle_deg`` are both
    overwritten per row — callers may pass any sentinel value for them.

    Raises:
        ValueError: if step_deg ∉ (0, 180] or does not divide 360° evenly
            (within 1e-9 fp tolerance).
    """
    if step_deg <= 0.0 or step_deg > 180.0:
        raise ValueError(f"step_deg must be in (0, 180]; got {step_deg}")
    n_bearings_f = 360.0 / step_deg
    if abs(n_bearings_f - round(n_bearings_f)) > 1e-9:
        raise ValueError(
            f"step_deg={step_deg} does not divide 360° evenly; "
            "use 0.5, 1.0, 2.0, 5.0, etc."
        )
    n_bearings = round(n_bearings_f)

    cache: dict[tuple[float, float, float], BearingSweepRow] = {}

    def _row_for(ta: float, heel: float, yaw: float) -> BearingSweepRow:
        key = (ta, heel, yaw)
        cached = cache.get(key)
        if cached is not None:
            return cached
        ang = replace(
            base_angle_inputs, target_angle_deg=ta, target_heel_deg=heel, yaw_deg=yaw)
        breakdown = reduce_to_net_obliquity(ang)
        inputs = replace(
            base_shot_inputs,
            obliquity_deg=breakdown.theta_net_deg,
            obliquity_breakdown=breakdown,
        )
        result: Result | BoundedResult | None
        refusal_reason: str | None
        if not breakdown.can_strike:
            result = None
            refusal_reason = (
                f"net angle {breakdown.theta_net_deg:.1f}° ≥ 90°: the shell "
                "cannot reach this plate's outer face from this bearing"
            )
        else:
            # compute_shot never raises for a refusable shot (it returns a
            # refusal frame), so there is nothing to catch here.
            result = compute_shot(kernel, inputs, registry, full_bracket=False)
            refusal_reason = None
            if isinstance(result, Result) and result.is_refused:
                refusal_reason = result.applicability.message or "kernel refused"
                result = None
            elif isinstance(result, BoundedResult) and not result.has_any_bound:
                refusal_reason = result.reason
                result = None
        # The cache row carries bearing=NaN; bearing is set per expansion.
        row = BearingSweepRow(
            bearing_deg=float("nan"),
            target_angle_deg=ta,
            obliquity_breakdown=breakdown,
            inputs=inputs,
            result=result,
            refusal_reason=refusal_reason,
        )
        cache[key] = row
        return row

    base_heel = base_angle_inputs.target_heel_deg
    base_yaw = base_angle_inputs.yaw_deg
    rows: list[BearingSweepRow] = []
    for j in range(n_bearings):
        bearing = round(j * step_deg, 6)
        ta = round(bearing_to_target_angle(bearing), 6)
        port = _is_port_side(bearing)
        # `x if x == 0 else -x` keeps +0.0 so both sides share a cache row.
        heel = -base_heel if (port and base_heel != 0.0) else base_heel
        yaw = -base_yaw if (port and base_yaw != 0.0) else base_yaw
        rows.append(replace(_row_for(ta, heel, yaw), bearing_deg=bearing))
    return rows
