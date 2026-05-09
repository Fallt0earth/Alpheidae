"""Penetration kernel ABC and shared physics helpers.

Every kernel takes a `ShotInputs` and returns a `Result` (or `BoundedResult` if
the armor PQF is unsourced). Common helpers — %El correction, BHN scaling, PQF
interpolation, De Marre C lookup — live here so each kernel composes them into
its formula.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

from facehard2.data.models import Armor, ArmorType, PqfBlock, Shell, ThicknessPqfPoint
from facehard2.geometry.compound_angle import ObliquityBreakdown


# ----- Inputs --------------------------------------------------------------------


VelocitySource = Literal["range_table", "manual", "supercharge", "new_gun", "avg_gun"]


@dataclass(frozen=True, slots=True)
class ShotInputs:
    """All inputs to a penetration calculation. English units throughout."""

    projectile_diameter_in: float  # D
    projectile_weight_lb: float  # W (total)
    projectile_body_weight_lb: float | None  # WB (optional, used by FACEHARD)
    striking_velocity_fps: float  # V_strike
    obliquity_deg: float  # net, from-normal (post-reducer)
    plate_thickness_in: float  # T
    armor: Armor
    shell: Shell
    velocity_source: VelocitySource = "manual"
    obliquity_breakdown: ObliquityBreakdown | None = None
    # FACEHARD-only flag: JAP Type 91 cap-head removed (water-entry diving
    # shells). Other kernels ignore this. Active only when the projectile's
    # FH80 caphd parameter == 2 (Type 91 family).
    caphd_removed: bool = False
    # FACEHARD-only flag: strongly curved plate (turret face, cylinder, dome,
    # ellipse). Activates the curved-plate rule (BAS:226-230, 978-979): at
    # OB > 45° against non-shatter-resistant projectiles, body damage is
    # suppressed (steel projs survive curvature glancing). Other kernels
    # ignore.
    curved_plate: bool = False
    # FACEHARD-only ARMORBACK chain (BAS:241-263). Backing increases plate
    # resistance only; it does not modify projectile damage. Most warship
    # plates have nothing behind them; turret bases / barbettes / mountings
    # commonly have wood deck / cement / mild steel backing.
    backing_wood_in: float = 0.0
    backing_cement_in: float = 0.0
    backing_metal_total_in: float = 0.0
    # Backing metal type (BAS BACKPRINT, FH80SBM2.BAS:43-64). 1=Wrought iron
    # (Q=0.6); 2=Mild/medium steel WWI (Q=0.7); 3=HT WWI / Nickel / Post-WWI
    # Mild (Q=0.8); 4=Post-WWI HT / Ducol (Q=0.9); 5=STS / homogeneous Krupp
    # grade (Q=1.0). Per-formula: QBK = 0.5 + backing_metal_type/10.
    backing_metal_type: int = 5  # default to STS-grade
    # Number of (laminated) backing plates. Default 1 plate when any metal
    # backing is set.
    backing_num_plates: int = 1


# ----- Penetration kernel ABC ----------------------------------------------------


class PenetrationKernel(ABC):
    """Abstract base for all penetration formulas."""

    name: str
    primary_target_class: Literal["homogeneous", "face_hardened", "either"]

    @abstractmethod
    def compute(self, inputs: ShotInputs):  # noqa: ANN201 — Result | BoundedResult
        """Return a Result, or a BoundedResult if the armor PQF is unsourced."""
        ...

    @abstractmethod
    def applicable(self, inputs: ShotInputs):  # noqa: ANN201 — ApplicabilityNote
        """Report whether this kernel is appropriate for the given inputs."""
        ...


# ----- Shared physics helpers ----------------------------------------------------


def pct_elongation_correction(actual_pct_el: float, reference_pct_el: float = 25.0) -> float:
    """Okun's %El scaling for ductile plate quality.

    For STS/Class B reference (25% elongation) the correction is 1.0. Lower
    elongation (more brittle) reduces NBL by sqrt(actual/reference) per
    M79apdoc.php (and visible in M79apclc.bas line 68's `SQR(PE/25)` term).

    The scale-effect penalty (linear in (D - 8) / 8 for D > 8") is applied
    *separately* by each kernel that uses it; this helper handles only the
    %El base correction.
    """
    if actual_pct_el >= reference_pct_el:
        return 1.0
    return math.sqrt(actual_pct_el / reference_pct_el)


def m79_scale_penalty(diameter_in: float, pct_el: float) -> float:
    """Scale-effect penalty for M79APCLC: only fires when PE<25% AND D>8".

    Direct port of M79apclc.bas:68:
        IF (PE < 25) AND (D > 8) THEN
            NAVYBLM79 *= 1 - (1 - SQR(PE/25)) * (D - 8) / 8
    """
    if pct_el >= 25.0 or diameter_in <= 8.0:
        return 1.0
    return 1.0 - (1.0 - math.sqrt(pct_el / 25.0)) * (diameter_in - 8.0) / 8.0


def m79_geometric_scale_factor(diameter_in: float) -> float:
    """M79APCLC's geometric scale factor (M79apclc.bas:30).

        SCALEFACTOR = (1 - 0.04 * LN(D/3)) ** 0.5

    Note this uses natural log of (D/3); base-3" reference. Always positive.
    """
    return math.sqrt(1.0 - 0.04 * math.log(diameter_in / 3.0))


def bhn_scale_factor(bhn_actual: float, bhn_reference: float = 225.0) -> float:
    """Brinell-hardness scaling factor (used by FACEHARD; documented inline)."""
    if bhn_actual <= 0:
        return 1.0
    return bhn_actual / bhn_reference


def pqf_apply(
    plate_thickness_in: float,
    pqf_block: PqfBlock,
) -> float:
    """Resolve a PQF block to a scalar at the given plate thickness.

    Handles three cases:
      1. Scalar PQF: return value directly.
      2. Thickness-curve PQF: linear interpolation between curve points.
      3. Unsourced PQF (is_sourced=False): RAISES ValueError; the caller is
         responsible for switching to the BoundedResult path BEFORE invoking
         pqf_apply (see uncertainty.py).
    """
    if not pqf_block.is_sourced:
        raise ValueError(
            "pqf_apply called on unsourced PQF; caller must use BoundedResult path"
        )
    if pqf_block.thickness_curve:
        return _interp_thickness_curve(plate_thickness_in, pqf_block.thickness_curve)
    if pqf_block.value is None:  # defensive; pydantic should have caught
        raise ValueError("sourced PQF block has no value or thickness_curve")
    return pqf_block.value


def _interp_thickness_curve(t_in: float, curve: list[ThicknessPqfPoint]) -> float:
    """Linear interpolation across an ascending thickness-PQF curve.

    Below the lowest point or above the highest, clamps to the endpoint value.
    Curve is required to be sorted by thickness_in (callers ensure this).
    """
    if not curve:
        raise ValueError("empty thickness_curve")
    sorted_curve = sorted(curve, key=lambda p: p.thickness_in)
    if t_in <= sorted_curve[0].thickness_in:
        return sorted_curve[0].pqf
    if t_in >= sorted_curve[-1].thickness_in:
        return sorted_curve[-1].pqf
    for a, b in zip(sorted_curve, sorted_curve[1:]):
        if a.thickness_in <= t_in <= b.thickness_in:
            span = b.thickness_in - a.thickness_in
            frac = 0.0 if span == 0 else (t_in - a.thickness_in) / span
            return a.pqf + frac * (b.pqf - a.pqf)
    raise AssertionError("unreachable: thickness_curve interpolation")


def is_face_hardened(armor: Armor) -> bool:
    return armor.type is ArmorType.FACE_HARDENED


def is_homogeneous(armor: Armor) -> bool:
    return armor.type is ArmorType.HOMOGENEOUS


def shell_caliber_density(weight_lb: float, diameter_in: float) -> float:
    """W/D³ — projectile density in the historical T/D formulae."""
    return weight_lb / (diameter_in ** 3)
