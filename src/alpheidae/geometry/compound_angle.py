"""Compound-angle reducer.

Implements Okun's `cos(θ_net) = cos(θ_v) · cos(θ_h)` formulation
(see naval_penetration_data.md §2). Highest-bug-density artifact in the system.
Sign conventions are frozen here and documented at every term.

Two entry points:
    reduce_to_net_obliquity(DetailedAngleInputs) -> ObliquityBreakdown
    expert_obliquity(theta_v_deg, theta_h_deg)   -> ObliquityBreakdown

Both return the same `ObliquityBreakdown` so downstream kernel code never branches
on which path was used. The breakdown carries an audit trail: every component
contribution and every sign decision is recorded for surfacing in the GUI.

For curved or arbitrarily-oriented plates (turret faces, barbettes, conning towers,
hull-flare regions where the plate normal departs significantly from horizontal-
or-vertical), the reducer can route through an explicit vector path
(`reduce_via_vector`) that builds the plate normal in the world frame and computes
θ_net = arccos(v̂ · n̂) directly — avoiding the cosine-product approximation for
the §2.4 caveat cases.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

# A note on sign conventions used throughout this module.
#
# All component angles are stored *from-normal* (0° = perpendicular impact, 90° =
# grazing). Inputs that arrive in other conventions (US "target angle" of
# 90°-broadside, German "from-face" angles, etc.) are converted at the entry-point
# of `reduce_to_net_obliquity` and the conversion is recorded in `audit_notes`.
#
# Vertical plane (side view, observer to the side of target ship):
#   - Angle of fall (AoF) is measured *from horizontal*, descending. Always ≥ 0.
#   - Belt inclination (belt_inclination_deg): signed; +ve means the plate's TOP
#     edge is tilted *toward the firer* — for a belt, top edge outboard. This is
#     the actual WWII inclined-belt geometry (Iowa = +19°, Yamato = +20°: the
#     belt slopes down-and-inboard, so its top edge leans toward incoming fire
#     and its face looks slightly DOWN toward the sea). A positive value ADDS to
#     the angle-of-fall component (reference doc §2.2: inclination "adds to the
#     angle-of-fall component for descending shells"). Iowa at 30,000 yd:
#     AoF 28.25° + 19° = 47.25° vertical obliquity.
#     For a plate whose top edge tilts AWAY from the firer (e.g. a sloped-back
#     turret face entered through the scalar path), use a NEGATIVE value — the
#     shell's downward path partially aligns with the plate normal and θ_v
#     shrinks toward |AoF − |incl||.
#   - For a DECK plate: θ_v = (90° − AoF) − deck_inclination. Why: a horizontal
#     deck has plate normal +ẑ; a vertical-descending shell hits it normal
#     (θ_v=0); a glancing horizontal shell hits it grazing (θ_v=90°). Deck
#     inclination tilts the normal away from vertical, modifying θ_v additively
#     for a longitudinal slope along the shell's incoming direction.
#   - Target-ship pitch and heel (`target_pitch_deg`, `target_heel_deg`):
#     additional tilts applied to the plate normal *in the vertical plane*
#     relative to the impact location. Conventions:
#       target_pitch_deg > 0 = bow up (subtracted from θ_v per Okun's additive
#         recipe; note the true first-order effect at perfect broadside is zero —
#         the vector path models this exactly);
#       target_heel_deg > 0 = top of struck side leans toward firer. Same
#         geometry as belt inclination: the plate normal rotates DOWN, away
#         from the descending shell's reversed path, so it ADDS to θ_v.
#     These are model approximations valid for small angles (<~15°) and amidships
#     impacts. For bow/stern impacts or large pitch, prefer the vector path.
#   - Firing-ship pitch/heel: at impact the projectile is in ballistic free flight,
#     so firer motion only affects gun pointing, not impact geometry. We *do not*
#     model firer pitch/heel here — they should be reflected in the AoF and target
#     angle inputs (which the gunner derived from a fire-control solution that
#     accounts for own-ship motion).
#
# Horizontal plane (top-down view):
#   - Target angle (`target_angle_deg`): US convention. 90° = perfect broadside
#     (struck side perpendicular to line-of-sight, 0° horizontal obliquity); 0° =
#     bow-on or stern-on (90° horizontal obliquity). Conversion to from-normal:
#         θ_h_target = (90° − target_angle_deg)
#     (Okun is explicit on this conversion: see reference doc §2.1.)
#     Applies to vertical plates (BELT, and BULKHEAD in the longitudinal,
#     belt-parallel sense) only. A horizontal DECK's normal is vertical, so
#     azimuth aspect rotates *about* the normal and contributes zero obliquity —
#     DECK targets take no horizontal component at all.
#   - Yaw (`yaw_deg`): projectile axis ≠ velocity vector. Per Okun's half-magnitude
#     rule (reference §2.1), small yaws (≤10°) are merged into θ_h at *half*
#     magnitude:  θ_h += 0.5 · yaw. (Vertical plates only; for decks the yaw
#     plane is parallel to the plate and the first-order effect is zero.)
#   - Hull flare (`hull_flare_deg`): for impacts forward of the parallel midbody
#     where the hull tapers, the local plate normal in the horizontal plane is
#     rotated outward; this *adds* to θ_h (vertical plates only).

EPS = 1e-9


class TargetClass(str, Enum):
    BELT = "belt"
    DECK = "deck"
    TURRET_FACE = "turret_face"
    BARBETTE = "barbette"
    CONNING_TOWER = "conning_tower"
    BULKHEAD = "bulkhead"


@dataclass(frozen=True)
class DetailedAngleInputs:
    """All inputs to the detailed compound-angle reducer.

    Fields default to zero so the user can build up a scenario incrementally.

    `target_class` is coerced back to the TargetClass enum in __post_init__:
    Qt's QVariant round-trip (combo.currentData()) downgrades a (str, Enum)
    to a plain str, and the reducer branches with `is` comparisons — a plain
    "deck" string would silently fall into the BELT branch otherwise.
    """

    angle_of_fall_deg: float = 0.0  # ≥0, from horizontal, descending
    belt_inclination_deg: float = 0.0  # signed; +ve = top edge toward firer (adds to AoF; Iowa +19, Yamato +20)
    deck_inclination_deg: float = 0.0  # signed; +ve = sloped down toward outboard
    target_pitch_deg: float = 0.0  # +ve = bow up
    target_heel_deg: float = 0.0  # +ve = top of struck side toward firer (adds to θ_v)
    target_angle_deg: float = 90.0  # US convention; 90° = perfect broadside
    yaw_deg: float = 0.0  # signed; merged at half magnitude
    hull_flare_deg: float = 0.0  # +ve adds to θ_h
    target_class: TargetClass = TargetClass.BELT

    def __post_init__(self) -> None:
        if not isinstance(self.target_class, TargetClass):
            object.__setattr__(
                self, "target_class", TargetClass(self.target_class),
            )


@dataclass(frozen=True)
class ObliquityBreakdown:
    """Result of compound-angle reduction. Carries an audit trail."""

    theta_v_components: list[tuple[str, float]]  # (label, contribution_deg)
    theta_h_components: list[tuple[str, float]]
    theta_v_deg: float  # net, from-normal
    theta_h_deg: float  # net, from-normal
    theta_net_deg: float  # arccos(cos θv · cos θh) OR direct vector-path result
    audit_notes: list[str] = field(default_factory=list)
    used_vector_path: bool = False


def _validate_inputs(inp: DetailedAngleInputs) -> list[str]:
    notes: list[str] = []
    if inp.angle_of_fall_deg < 0:
        raise ValueError("angle_of_fall_deg must be ≥ 0 (descending shell)")
    if not (0.0 <= inp.target_angle_deg <= 180.0):
        raise ValueError("target_angle_deg must be in [0, 180]")
    if abs(inp.yaw_deg) > 10.0:
        notes.append(
            f"WARNING: |yaw|={abs(inp.yaw_deg):.1f}° exceeds Okun's "
            "half-magnitude validity bound (10°); treat result with caution"
        )
    return notes


def reduce_to_net_obliquity(inp: DetailedAngleInputs) -> ObliquityBreakdown:
    """Reduce detailed historical inputs to (θ_v, θ_h, θ_net), all from-normal.

    For BELT and BULKHEAD targets, uses the additive scalar approach with
    documented sign conventions. For TURRET_FACE / BARBETTE / CONNING_TOWER,
    routes through the explicit vector path because the plate normal in the
    horizontal plane is non-trivial.
    """
    audit = _validate_inputs(inp)

    if inp.target_class in (
        TargetClass.TURRET_FACE,
        TargetClass.BARBETTE,
        TargetClass.CONNING_TOWER,
    ):
        return reduce_via_vector(inp, audit_prefix=audit)

    # ---- Vertical component -------------------------------------------------
    if inp.target_class is TargetClass.DECK:
        # Horizontal deck: plate normal is +ẑ, so θ_v = 90° − AoF when level.
        v_components: list[tuple[str, float]] = [
            ("90° - angle_of_fall (deck normal vs descending shell)",
             90.0 - inp.angle_of_fall_deg),
            ("- deck_inclination", -inp.deck_inclination_deg),
            ("- target_pitch (deck tilts longitudinally)", -inp.target_pitch_deg),
            # Heel toward the firer tilts the deck normal toward the incoming
            # shell path, reducing θ_v.
            ("- target_heel (deck normal lateral tilt)", -inp.target_heel_deg),
        ]
    else:  # BELT or BULKHEAD (longitudinal, belt-parallel): vertical plate
        v_components = [
            ("angle_of_fall", inp.angle_of_fall_deg),
            # Top edge toward firer (Iowa/Yamato belts) tilts the plate face
            # DOWN, away from the descending shell — adds to θ_v.
            ("+ belt_inclination (top edge toward firer)",
             inp.belt_inclination_deg),
            ("- target_pitch (bow-up, Okun additive recipe)",
             -inp.target_pitch_deg),
            # Same geometry as belt inclination: struck-side top toward firer
            # rotates the normal down — adds to θ_v.
            ("+ target_heel (struck side top toward firer)",
             inp.target_heel_deg),
        ]
    theta_v = sum(c for _, c in v_components)

    # ---- Horizontal component ----------------------------------------------
    if inp.target_class is TargetClass.DECK:
        # A horizontal deck's normal is vertical: azimuth aspect (target
        # angle), hull flare, and yaw all rotate in a plane parallel to the
        # deck and contribute zero first-order obliquity.
        h_components: list[tuple[str, float]] = []
        audit.append(
            "DECK target: horizontal-plane terms (target angle, hull flare, "
            "yaw) do not apply — a flat deck's obliquity is azimuth-independent"
        )
    else:
        h_components = [
            ("(90° - target_angle): US convention, 90°=broadside means 0° h-Ob",
             90.0 - inp.target_angle_deg),
            ("hull_flare", inp.hull_flare_deg),
        ]
        if inp.yaw_deg != 0.0:
            half_yaw = 0.5 * inp.yaw_deg
            h_components.append(
                (f"+ 0.5·yaw (Okun half-magnitude rule: yaw={inp.yaw_deg:+.2f}°)",
                 half_yaw)
            )
            audit.append(
                f"Yaw {inp.yaw_deg:+.2f}° merged into θ_h as {half_yaw:+.2f}° "
                "per Okun half-magnitude rule"
            )
    theta_h = sum(c for _, c in h_components)

    # Both components stored as positive (from-normal magnitude); the cosine
    # product is symmetric so sign doesn't affect θ_net but absolute value gives
    # a cleaner audit display.
    theta_v_abs = abs(theta_v)
    theta_h_abs = abs(theta_h)

    if theta_v_abs >= 90.0 - EPS or theta_h_abs >= 90.0 - EPS:
        audit.append(
            f"WARNING: |θ_v|={theta_v_abs:.2f}° or |θ_h|={theta_h_abs:.2f}° ≥ 90° "
            "— grazing/non-physical regime"
        )

    cos_v = math.cos(math.radians(theta_v_abs))
    cos_h = math.cos(math.radians(theta_h_abs))
    cos_net = cos_v * cos_h
    cos_net = max(-1.0, min(1.0, cos_net))
    theta_net = math.degrees(math.acos(cos_net))

    if 70.0 < theta_net < 80.0:
        audit.append(
            f"NOTE: net obliquity {theta_net:.1f}° is near the ricochet/shatter regime "
            "(>~70°); kernel-specific behavior may dominate"
        )
    elif theta_net >= 80.0:
        audit.append(
            f"NOTE: net obliquity {theta_net:.1f}° is in the ricochet-dominant regime "
            "(≥80°); pointed-projectile penetration is unlikely regardless of plate"
        )

    return ObliquityBreakdown(
        theta_v_components=v_components,
        theta_h_components=h_components,
        theta_v_deg=theta_v_abs,
        theta_h_deg=theta_h_abs,
        theta_net_deg=theta_net,
        audit_notes=audit,
        used_vector_path=False,
    )


def reduce_via_vector(
    inp: DetailedAngleInputs,
    audit_prefix: list[str] | None = None,
) -> ObliquityBreakdown:
    """Vector-path obliquity for arbitrary plate orientation.

    World frame: x = horizontal toward the firer (firer at +∞x), y = lateral
    (90° to firer's line-of-sight, +y to firer's right), z = up.

    The shell flies from the firer toward the target descending at AoF; its unit
    velocity vector is therefore in the (-x, ±y, -z) octant.

    The plate normal in the world frame is built from:
      - target_angle: rotation of the target ship about z (azimuth aspect)
      - belt_inclination: tilt of the plate's vertical edge about the local
        in-plane horizontal axis
      - hull_flare: rotation of the plate normal in the horizontal plane outward
      - target_pitch / target_heel: tilts of the target ship about its body axes
    """
    audit = list(audit_prefix or [])
    audit.append("Used explicit vector path (turret_face / barbette / conning_tower)")

    aof_rad = math.radians(inp.angle_of_fall_deg)
    # Shell heading: assume azimuth offset from -x axis is captured by yaw alone
    # (target's azimuth is folded into the plate normal below). For yaw, apply
    # half-magnitude per Okun.
    half_yaw_rad = math.radians(0.5 * inp.yaw_deg)

    v_hat = (
        -math.cos(aof_rad) * math.cos(half_yaw_rad),
        -math.cos(aof_rad) * math.sin(half_yaw_rad),
        -math.sin(aof_rad),
    )

    # Plate normal: start as +x (broadside vertical belt for target_angle=90°).
    # Apply target azimuth offset = (90° − target_angle) about z-axis.
    az_rad = math.radians(90.0 - inp.target_angle_deg)
    nx = math.cos(az_rad)
    ny = math.sin(az_rad)
    nz = 0.0

    # Add hull flare: rotate the plate normal further outward in the horizontal
    # plane (about z-axis).
    flare_rad = math.radians(inp.hull_flare_deg)
    cf, sf = math.cos(flare_rad), math.sin(flare_rad)
    nx_f = nx * cf - ny * sf
    ny_f = nx * sf + ny * cf
    nx, ny = nx_f, ny_f

    # Belt inclination: +ve = plate top edge toward the firer (Iowa/Yamato
    # belts, module convention) — the plate normal rotates DOWNWARD in the
    # vertical plane containing the projected horizontal normal. The rotation
    # axis is the in-plane horizontal axis perpendicular to the projected
    # normal: tangent = (-ny, nx, 0) (= +z × n), so a positive
    # belt_inclination_deg rotates the normal toward -z. (A sloped-back
    # turret face — top edge away from the firer — is a negative value and
    # rotates the normal up.)
    belt_rad = math.radians(inp.belt_inclination_deg)
    tangent = (-ny, nx, 0.0)
    n_rot = _rodrigues((nx, ny, nz), tangent, belt_rad)
    nx, ny, nz = n_rot

    # Target pitch: rotate plate normal about the target's ATHWARTSHIPS axis
    # (bow up/down). In this frame the athwartships axis is the horizontal
    # projection of the plate normal direction, (cos az, sin az, 0); the bow
    # is assumed at the +y side of the frame at broadside (firer's right), so
    # +pitch = bow up under the right-hand rule.
    if inp.target_pitch_deg != 0.0:
        pitch_axis = (math.cos(az_rad), math.sin(az_rad), 0.0)
        nx, ny, nz = _rodrigues((nx, ny, nz), pitch_axis, math.radians(inp.target_pitch_deg))

    # Target heel: rotate plate normal about the ship CENTERLINE (longitudinal
    # axis), (-sin az, cos az, 0). Positive heel rotates the struck side's top
    # toward the firer (normal tilts down), matching the scalar convention.
    if inp.target_heel_deg != 0.0:
        heel_axis = (-math.sin(az_rad), math.cos(az_rad), 0.0)
        nx, ny, nz = _rodrigues((nx, ny, nz), heel_axis, math.radians(inp.target_heel_deg))

    # Compute net obliquity directly: cos(θ_net) = -v̂ · n̂  (n̂ points outward
    # from the plate, v̂ points along shell velocity into the plate)
    dot = -(v_hat[0] * nx + v_hat[1] * ny + v_hat[2] * nz)
    dot = max(-1.0, min(1.0, dot))
    theta_net = math.degrees(math.acos(dot))

    # We don't decompose θ_v / θ_h in the vector path; report n/a.
    theta_v_components: list[tuple[str, float]] = [("vector path; θ_v not decomposed", math.nan)]
    theta_h_components: list[tuple[str, float]] = [("vector path; θ_h not decomposed", math.nan)]

    if 70.0 < theta_net < 80.0:
        audit.append(
            f"NOTE: net obliquity {theta_net:.1f}° is near the ricochet/shatter regime"
        )
    elif theta_net >= 80.0:
        audit.append(
            f"NOTE: net obliquity {theta_net:.1f}° is in the ricochet-dominant regime "
            "(≥80°); pointed-projectile penetration is unlikely regardless of plate"
        )

    return ObliquityBreakdown(
        theta_v_components=theta_v_components,
        theta_h_components=theta_h_components,
        theta_v_deg=math.nan,
        theta_h_deg=math.nan,
        theta_net_deg=theta_net,
        audit_notes=audit,
        used_vector_path=True,
    )


def expert_obliquity(theta_v_deg: float, theta_h_deg: float) -> ObliquityBreakdown:
    """Direct from-normal entry. Always uses the cosine product."""
    if not (0.0 <= theta_v_deg < 90.0):
        raise ValueError(f"theta_v_deg must be in [0, 90); got {theta_v_deg}")
    if not (0.0 <= theta_h_deg < 90.0):
        raise ValueError(f"theta_h_deg must be in [0, 90); got {theta_h_deg}")

    cos_net = math.cos(math.radians(theta_v_deg)) * math.cos(math.radians(theta_h_deg))
    cos_net = max(-1.0, min(1.0, cos_net))
    theta_net = math.degrees(math.acos(cos_net))

    audit: list[str] = ["Expert mode: direct θ_v/θ_h entry, cosine product applied"]
    if 70.0 < theta_net < 80.0:
        audit.append(
            f"NOTE: net obliquity {theta_net:.1f}° near ricochet/shatter regime"
        )

    return ObliquityBreakdown(
        theta_v_components=[("theta_v_direct", theta_v_deg)],
        theta_h_components=[("theta_h_direct", theta_h_deg)],
        theta_v_deg=theta_v_deg,
        theta_h_deg=theta_h_deg,
        theta_net_deg=theta_net,
        audit_notes=audit,
        used_vector_path=False,
    )


# ----- Internal vector helper --------------------------------------------------------


def _rodrigues(
    v: tuple[float, float, float],
    axis: tuple[float, float, float],
    angle_rad: float,
) -> tuple[float, float, float]:
    """Rotate vector v about a unit axis by angle_rad using Rodrigues' formula."""
    ax, ay, az = axis
    norm = math.sqrt(ax * ax + ay * ay + az * az)
    if norm < EPS:
        return v
    ax /= norm
    ay /= norm
    az /= norm

    c = math.cos(angle_rad)
    s = math.sin(angle_rad)
    one_minus_c = 1.0 - c

    vx, vy, vz = v
    # v_rot = v cos + (k × v) sin + k (k · v)(1 - cos)
    cross_x = ay * vz - az * vy
    cross_y = az * vx - ax * vz
    cross_z = ax * vy - ay * vx
    dot = ax * vx + ay * vy + az * vz

    rx = vx * c + cross_x * s + ax * dot * one_minus_c
    ry = vy * c + cross_y * s + ay * dot * one_minus_c
    rz = vz * c + cross_z * s + az * dot * one_minus_c
    return (rx, ry, rz)
