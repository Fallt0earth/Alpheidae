"""Compound-angle reducer.

Turns the historian's impact description (angle of fall, target angle, plate
inclination, ship attitude ...) into the single net obliquity every kernel
consumes: the angle between the shell's line of flight and the plate's outward
normal, 0° = square-on, 90° = grazing.

Two entry points:
    reduce_to_net_obliquity(DetailedAngleInputs) -> ObliquityBreakdown
    expert_obliquity(theta_v_deg, theta_h_deg)   -> ObliquityBreakdown

How the net angle is computed
-----------------------------
The detailed path builds the plate's outward unit normal in the ship's body
frame, applies the ship's heel and pitch as rigid-body rotations, turns the
ship to the stated target angle, and takes the angle to the reversed shell
velocity directly:  θ_net = arccos(û · n̂).  This is the general method the
reference document attributes to Okun's OBLICALC (naval_penetration_data.md
§2.3, last paragraph).

Okun's posted short form, cos θ_net = cos θ_v · cos θ_h (§2.2), is what the
general method reduces to for a VERTICAL plate. For a plate that is inclined
or heeled it is exact only at perfect broadside: with belt inclination α,
angle of fall A and horizontal obliquity θ_h the exact value is

    cos θ_net = cos A · cos α · cos θ_h − sin A · sin α

while the short form gives cos(A + α) · cos θ_h, which is larger by
sin A · sin α · (1 − cos θ_h) — i.e. it UNDER-states the obliquity of an
outward-leaning belt (Iowa, Yamato) for every hit off the beam, by about 3°
at a 45° target angle and far more toward the bow or stern. The breakdown
therefore reports both: `theta_net_deg` is the exact value (and is what the
kernels receive); `theta_net_cosine_product_deg` is the short-form value built
from the θ_v / θ_h component sums, kept as a cross-check and so that results
can be compared with hand calculations made by Okun's recipe.

`expert_obliquity` takes θ_v and θ_h that the user has already reduced to
from-normal form and applies the cosine product, by definition.

Frames and sign conventions (frozen here; every term is repeated in the audit
trail)
----------------------------------------------------------------------------
Ship body frame: f = toward the bow, s = outboard on the STRUCK side,
k = up.

  * Angle of fall A (`angle_of_fall_deg`): from horizontal, descending,
    0° ≤ A ≤ 90°.
  * Target angle (`target_angle_deg`): US Navy convention — the relative
    bearing of the firer from the target's bow. 0° = target bow-on to the
    firer, 90° = perfect broadside, 180° = stern-on. Range [0°, 180°]; the
    struck side is whichever side faces the firer.
  * Belt inclination (`belt_inclination_deg`): tilt of a side plate from the
    vertical; +ve = top edge OUTBOARD / toward the firer, so the face looks
    slightly down toward the sea. This is the WWII inclined-belt geometry
    (Iowa +19°, Yamato +20°) and it ADDS to the angle of fall at broadside
    (Iowa at 30,000 yd: 28.25° + 19° = 47.25°). A plate whose top leans away
    from the firer (a sloped-back turret face) takes a NEGATIVE value.
  * Hull flare (`hull_flare_deg`): plan-view angle of a side plate's normal
    from the ship's beam; +ve = the plate faces toward the BOW (plating on
    the forward taper), −ve = toward the stern (after taper). At broadside
    either sign adds |flare| of horizontal obliquity; off the beam it adds on
    one side and subtracts on the other, as it physically must:
        θ_h = (90° − target_angle) − hull_flare (+ ½·yaw).
  * Deck inclination (`deck_inclination_deg`): athwartships slope of a deck;
    +ve = sloped down toward outboard on the struck side (camber), which
    turns the deck toward a firer on the beam.
  * Target heel (`target_heel_deg`): +ve = the ship heels TOWARD the firer
    (struck side down, top of the struck side leaning out). For a side plate
    this acts exactly like belt inclination; for a deck it turns the deck
    toward the firer.
  * Target pitch (`target_pitch_deg`): +ve = bow up. The normal of a
    VERTICAL side plate lies along the pitch axis, so pitch has no effect on
    it at any target angle. An INCLINED belt's normal has a vertical part,
    which pitch tips fore and aft: the effect is second-order at broadside
    (5 deg of pitch moves a 30 deg obliquity by 0.03 deg) and first-order off
    the beam (a 19 deg belt at a 60 deg target angle: 45.0 deg becomes 43.8
    bow up, 46.1 bow down). A deck is tilted away from a firer ahead and
    toward a firer astern.
  * Yaw (`yaw_deg`): projectile axis ≠ velocity vector. Per Okun's
    half-magnitude rule (reference §2.1) a small yaw (≤ 10°) shifts the
    effective direction of approach by half its magnitude; +ve = toward the
    target's bow. Horizontal plane only.
  * Firing-ship pitch/heel are not modelled: the shell is in free flight, so
    they are already inside the angle of fall and the target angle.

Target classes: BELT, TURRET_FACE, BARBETTE, CONNING_TOWER and BULKHEAD are
all side plates built the same way (BULKHEAD means a LONGITUDINAL bulkhead,
parallel to the belt). TRANSVERSE_BULKHEAD is a plate across the ship, facing
the bow when the firer is forward of the beam and the stern otherwise. (Which
face is taken from the target angle as entered, not from the yaw-shifted
approach; within half the yaw of the beam the two can differ, and the plate
is then reported as not strikable - the obliquity there is 85° or more in
any case.) DECK is a horizontal plate.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

EPS = 1e-9

# Net obliquity is rounded to this many decimals so that floating-point noise
# (e.g. arccos(cos 30°) = 29.999999999999993°) cannot flip a kernel's
# `OB >= 30` style branch for a nominally exact input.
_ROUND_DECIMALS = 9


class TargetClass(str, Enum):
    BELT = "belt"
    DECK = "deck"
    TURRET_FACE = "turret_face"
    BARBETTE = "barbette"
    CONNING_TOWER = "conning_tower"
    BULKHEAD = "bulkhead"  # longitudinal (belt-parallel)
    TRANSVERSE_BULKHEAD = "transverse_bulkhead"


_SIDE_PLATES = frozenset({
    TargetClass.BELT,
    TargetClass.TURRET_FACE,
    TargetClass.BARBETTE,
    TargetClass.CONNING_TOWER,
    TargetClass.BULKHEAD,
})


@dataclass(frozen=True)
class DetailedAngleInputs:
    """All inputs to the detailed compound-angle reducer.

    Fields default to zero so the user can build up a scenario incrementally.

    `target_class` is coerced back to the TargetClass enum in __post_init__:
    Qt's QVariant round-trip (combo.currentData()) downgrades a (str, Enum)
    to a plain str, and the reducer branches on the enum.
    """

    angle_of_fall_deg: float = 0.0  # from horizontal, descending, 0..90
    belt_inclination_deg: float = 0.0  # +ve = top edge outboard/toward firer (Iowa +19, Yamato +20)
    deck_inclination_deg: float = 0.0  # +ve = sloped down toward outboard (struck side)
    target_pitch_deg: float = 0.0  # +ve = bow up
    target_heel_deg: float = 0.0  # +ve = heeled toward the firer (struck side down)
    target_angle_deg: float = 90.0  # US convention: 0 bow-on, 90 broadside, 180 stern-on
    yaw_deg: float = 0.0  # +ve = toward the target's bow; merged at half magnitude
    hull_flare_deg: float = 0.0  # +ve = plate faces toward the bow
    target_class: TargetClass = TargetClass.BELT

    def __post_init__(self) -> None:
        if not isinstance(self.target_class, TargetClass):
            object.__setattr__(
                self, "target_class", TargetClass(self.target_class),
            )


@dataclass(frozen=True)
class ObliquityBreakdown:
    """Result of compound-angle reduction. Carries an audit trail.

    `theta_net_deg` is what the kernels use. For the detailed path it is the
    exact plate-normal value; `theta_v_deg` / `theta_h_deg` are the component
    sums of Okun's additive recipe (shown for the historian's hand checks) and
    `theta_net_cosine_product_deg` is arccos(cos θ_v · cos θ_h) from them.
    For the expert path the three coincide by definition.

    `can_strike` is False when the shell's line of flight does not meet the
    plate's outer face at all (net angle ≥ 90°).
    """

    theta_v_components: list[tuple[str, float]]  # (label, contribution_deg)
    theta_h_components: list[tuple[str, float]]
    theta_v_deg: float  # recipe sum, from-normal magnitude
    theta_h_deg: float  # recipe sum, from-normal magnitude
    theta_net_deg: float
    audit_notes: list[str] = field(default_factory=list)
    used_vector_path: bool = False  # True = exact plate-normal geometry
    theta_net_cosine_product_deg: float = math.nan
    can_strike: bool = True


def _validate_inputs(inp: DetailedAngleInputs) -> list[str]:
    notes: list[str] = []
    for name in (
        "angle_of_fall_deg", "belt_inclination_deg", "deck_inclination_deg",
        "target_pitch_deg", "target_heel_deg", "target_angle_deg", "yaw_deg",
        "hull_flare_deg",
    ):
        value = getattr(inp, name)
        if not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number; got {value!r}")
    if not (0.0 <= inp.angle_of_fall_deg <= 90.0):
        raise ValueError(
            "angle_of_fall_deg must be in [0, 90] (from horizontal, descending); "
            f"got {inp.angle_of_fall_deg}"
        )
    if not (0.0 <= inp.target_angle_deg <= 180.0):
        raise ValueError("target_angle_deg must be in [0, 180]")
    if abs(inp.yaw_deg) > 10.0:
        notes.append(
            f"WARNING: |yaw|={abs(inp.yaw_deg):.1f}° exceeds Okun's "
            "half-magnitude validity bound (10°); treat result with caution"
        )
    return notes


def _plate_normal_body(inp: DetailedAngleInputs) -> tuple[float, float, float]:
    """Outward unit normal (n_f, n_s, n_k) in the un-heeled, un-pitched ship."""
    cls = inp.target_class
    if cls is TargetClass.DECK:
        d = math.radians(inp.deck_inclination_deg)
        return (0.0, math.sin(d), math.cos(d))
    a = math.radians(inp.belt_inclination_deg)
    if cls is TargetClass.TRANSVERSE_BULKHEAD:
        # Faces the bow for a firer forward of the beam, the stern otherwise.
        facing = 1.0 if inp.target_angle_deg <= 90.0 else -1.0
        return (facing * math.cos(a), 0.0, -math.sin(a))
    p = math.radians(inp.hull_flare_deg)
    return (math.cos(a) * math.sin(p), math.cos(a) * math.cos(p), -math.sin(a))


def _apply_attitude(
    n: tuple[float, float, float], heel_deg: float, pitch_deg: float,
) -> tuple[float, float, float]:
    """Heel about the fore-and-aft axis, then pitch about the athwartships axis
    (the usual heading → pitch → roll sequence, applied to a body vector)."""
    n_f, n_s, n_k = n
    r = math.radians(heel_deg)
    # Heel toward the firer: s → cos r·s − sin r·k,  k → sin r·s + cos r·k
    n_s, n_k = (
        n_s * math.cos(r) + n_k * math.sin(r),
        -n_s * math.sin(r) + n_k * math.cos(r),
    )
    q = math.radians(pitch_deg)
    # Bow up: f → cos q·f + sin q·k,  k → −sin q·f + cos q·k
    n_f, n_k = (
        n_f * math.cos(q) - n_k * math.sin(q),
        n_f * math.sin(q) + n_k * math.cos(q),
    )
    return (n_f, n_s, n_k)


def _regime_notes(theta_net: float, can_strike: bool) -> list[str]:
    if not can_strike:
        return [
            f"NOTE: net angle {theta_net:.1f}° ≥ 90° — the shell's line of "
            "flight does not meet this plate's outer face (it would have to "
            "arrive from behind the plate)"
        ]
    if theta_net >= 80.0:
        return [
            f"NOTE: net obliquity {theta_net:.1f}° is in the ricochet-dominant "
            "regime (≥80°); pointed-projectile penetration is unlikely "
            "regardless of plate"
        ]
    if theta_net > 70.0:
        return [
            f"NOTE: net obliquity {theta_net:.1f}° is near the ricochet/shatter "
            "regime (>~70°); kernel-specific behavior may dominate"
        ]
    return []


def _acos_deg(cos_value: float) -> float:
    return round(
        math.degrees(math.acos(max(-1.0, min(1.0, cos_value)))), _ROUND_DECIMALS,
    )


def reduce_to_net_obliquity(inp: DetailedAngleInputs) -> ObliquityBreakdown:
    """Reduce detailed historical inputs to the net obliquity (from-normal).

    See the module docstring for the geometry and every sign convention.
    """
    audit = _validate_inputs(inp)
    cls = inp.target_class
    aof = math.radians(inp.angle_of_fall_deg)
    ta = inp.target_angle_deg
    half_yaw = 0.5 * inp.yaw_deg

    # ---- Exact net angle from the plate normal ------------------------------
    n_f, n_s, n_k = _apply_attitude(
        _plate_normal_body(inp), inp.target_heel_deg, inp.target_pitch_deg,
    )
    # World frame: x toward the firer, z up; bow f = (cos TA, sin TA, 0),
    # struck-side outboard s = (sin TA, −cos TA, 0). The reversed shell
    # velocity is û = (cos A·cos y, cos A·sin y, sin A) with y = ½·yaw, so
    # û·f = cos A·cos(TA − y) and û·s = cos A·sin(TA − y).
    az = math.radians(ta - half_yaw)
    cos_net = (
        math.cos(aof) * (n_f * math.cos(az) + n_s * math.sin(az))
        + math.sin(aof) * n_k
    )
    theta_net = _acos_deg(cos_net)
    can_strike = theta_net < 90.0 - EPS

    # ---- Okun's additive recipe (display + cross-check) ---------------------
    if cls is TargetClass.DECK:
        sin_ta = math.sin(math.radians(ta))
        cos_ta = math.cos(math.radians(ta))
        v_components: list[tuple[str, float]] = [
            ("90° - angle_of_fall (deck normal vs descending shell)",
             90.0 - inp.angle_of_fall_deg),
            ("- deck_inclination · sin(target_angle)",
             -inp.deck_inclination_deg * sin_ta),
            ("- target_heel · sin(target_angle)",
             -inp.target_heel_deg * sin_ta),
            ("+ target_pitch · cos(target_angle)",
             inp.target_pitch_deg * cos_ta),
        ]
        h_components: list[tuple[str, float]] = []
        if (
            inp.deck_inclination_deg == 0.0 and inp.target_heel_deg == 0.0
            and inp.target_pitch_deg == 0.0
        ):
            audit.append(
                "DECK target, level: obliquity is 90° − angle of fall and does "
                "not depend on target angle, hull flare or yaw"
            )
        else:
            audit.append(
                "DECK target: slope/heel act across the ship and pitch along "
                "it, so their effect depends on target angle (first-order "
                "terms shown; the net angle is exact)"
            )
    elif cls is TargetClass.TRANSVERSE_BULKHEAD:
        v_components = [
            ("angle_of_fall", inp.angle_of_fall_deg),
            ("+ belt_inclination (top edge toward firer)", inp.belt_inclination_deg),
        ]
        aspect = ta if ta <= 90.0 else 180.0 - ta
        h_components = [
            ("target_angle from the ship's end the plate faces", aspect),
        ]
        if inp.yaw_deg != 0.0:
            h_components.append(
                (f"½·yaw (Okun half-magnitude rule: yaw={inp.yaw_deg:+.2f}°)",
                 -half_yaw if ta <= 90.0 else half_yaw)
            )
        audit.append(
            "TRANSVERSE BULKHEAD: plate lies across the ship, facing the "
            + ("bow" if ta <= 90.0 else "stern")
            + "; target heel/pitch are applied exactly in the net angle"
        )
    else:
        v_components = [
            ("angle_of_fall", inp.angle_of_fall_deg),
            # Top edge outboard (Iowa/Yamato belts) turns the plate face DOWN,
            # away from the descending shell — adds.
            ("+ belt_inclination (top edge toward firer)", inp.belt_inclination_deg),
            # Heel toward the firer is the same geometry as belt inclination.
            ("+ target_heel (heeled toward firer)", inp.target_heel_deg),
        ]
        h_components = [
            ("(90° - target_angle): US convention, 90° = broadside",
             90.0 - ta),
            ("- hull_flare (+ve = plate faces toward the bow)", -inp.hull_flare_deg),
        ]
        if inp.yaw_deg != 0.0:
            h_components.append(
                (f"+ ½·yaw (Okun half-magnitude rule: yaw={inp.yaw_deg:+.2f}°)",
                 half_yaw)
            )
            audit.append(
                f"Yaw {inp.yaw_deg:+.2f}° merged into θ_h as {half_yaw:+.2f}° "
                "per Okun half-magnitude rule"
            )
        if inp.target_pitch_deg != 0.0:
            audit.append(
                f"Target pitch {inp.target_pitch_deg:+.2f}°: no effect on a "
                "vertical side plate (its normal lies along the pitch axis); "
                "on an inclined plate the effect - small at broadside, larger "
                "off the beam - is included in the net angle"
            )
        if cls is TargetClass.BULKHEAD:
            audit.append(
                "BULKHEAD is treated as a longitudinal (belt-parallel) plate; "
                "use TRANSVERSE BULKHEAD for a plate across the ship"
            )

    theta_v = abs(sum(c for _, c in v_components))
    theta_h = abs(sum(c for _, c in h_components))
    theta_product = _acos_deg(
        math.cos(math.radians(theta_v)) * math.cos(math.radians(theta_h))
    )
    if abs(theta_product - theta_net) > 0.05:
        audit.append(
            f"Exact plate-normal geometry gives {theta_net:.2f}°; Okun's "
            f"cosine-product short form on the component sums gives "
            f"{theta_product:.2f}° (exact only for a vertical plate or a "
            "broadside hit). The exact value is used."
        )
    audit.extend(_regime_notes(theta_net, can_strike))

    return ObliquityBreakdown(
        theta_v_components=v_components,
        theta_h_components=h_components,
        theta_v_deg=theta_v,
        theta_h_deg=theta_h,
        theta_net_deg=theta_net,
        audit_notes=audit,
        used_vector_path=True,
        theta_net_cosine_product_deg=theta_product,
        can_strike=can_strike,
    )


def reduce_via_vector(
    inp: DetailedAngleInputs,
    audit_prefix: list[str] | None = None,
) -> ObliquityBreakdown:
    """Exact plate-normal reduction. Kept as a named entry point for callers
    written when only some target classes used the vector geometry; every
    detailed reduction now does, so this is `reduce_to_net_obliquity` plus an
    optional leading audit block."""
    breakdown = reduce_to_net_obliquity(inp)
    if not audit_prefix:
        return breakdown
    return ObliquityBreakdown(
        theta_v_components=breakdown.theta_v_components,
        theta_h_components=breakdown.theta_h_components,
        theta_v_deg=breakdown.theta_v_deg,
        theta_h_deg=breakdown.theta_h_deg,
        theta_net_deg=breakdown.theta_net_deg,
        audit_notes=[*audit_prefix, *breakdown.audit_notes],
        used_vector_path=True,
        theta_net_cosine_product_deg=breakdown.theta_net_cosine_product_deg,
        can_strike=breakdown.can_strike,
    )


def expert_obliquity(theta_v_deg: float, theta_h_deg: float) -> ObliquityBreakdown:
    """Direct from-normal entry. Always uses the cosine product."""
    if not (0.0 <= theta_v_deg < 90.0):
        raise ValueError(f"theta_v_deg must be in [0, 90); got {theta_v_deg}")
    if not (0.0 <= theta_h_deg < 90.0):
        raise ValueError(f"theta_h_deg must be in [0, 90); got {theta_h_deg}")

    # With one component zero the product is the other component exactly;
    # skip the arccos(cos x) round trip.
    if theta_h_deg == 0.0:
        theta_net = float(theta_v_deg)
    elif theta_v_deg == 0.0:
        theta_net = float(theta_h_deg)
    else:
        theta_net = _acos_deg(
            math.cos(math.radians(theta_v_deg)) * math.cos(math.radians(theta_h_deg))
        )

    audit: list[str] = ["Expert mode: direct θ_v/θ_h entry, cosine product applied"]
    audit.extend(_regime_notes(theta_net, True))

    return ObliquityBreakdown(
        theta_v_components=[("theta_v_direct", theta_v_deg)],
        theta_h_components=[("theta_h_direct", theta_h_deg)],
        theta_v_deg=theta_v_deg,
        theta_h_deg=theta_h_deg,
        theta_net_deg=theta_net,
        audit_notes=audit,
        used_vector_path=False,
        theta_net_cosine_product_deg=theta_net,
        can_strike=True,
    )
