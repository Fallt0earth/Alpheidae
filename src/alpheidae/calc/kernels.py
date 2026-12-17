"""Penetration kernel ABC and shared helpers.

Every kernel takes a `ShotInputs` and returns a `Result` — a refusal frame
(NaN limits and the reason) for input it cannot answer, never an exception.
Bounds for an armor of undocumented quality are built outside the kernels, in
`uncertainty.compute_bounded_via_neighbors`. The helpers here are the ones
more than one kernel uses: the ±2.5° obliquity band, plate-quality lookup, and
the test for an undocumented armor.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Literal

from alpheidae.calc.result import Applicability, ResultBracket
from alpheidae.data.models import Armor, ArmorType, PqfBlock, Shell, ThicknessPqfPoint
from alpheidae.geometry.compound_angle import ObliquityBreakdown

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
    # FACEHARD-only: the program's nose-covering questions (FH80MAIN.BAS:
    # 286-402). `projectile_weight_lb` is always the weight AS FIRED; what
    # was lost before impact is said here. Other kernels ignore these.
    #   cap_removed — "Has the AP Cap (and all other nose coverings) been
    #     removed?" for a capped shell, "Have both Hood, if any, and
    #     Windscreen been removed?" for a hooded or uncapped one.
    #   caphd_removed — "Have the Windscreen and Cap Head been removed?"
    #     (Japanese Type 88 / 91 / 1 only: FH80 Japan 8-10), with the combined
    #     weight of windscreen and cap head for the capped types (Japan 8-9).
    #   windscreen_removed — "Has only the Windscreen, if any, been removed?"
    #     with its weight.
    cap_removed: bool = False
    caphd_removed: bool = False
    caphd_windscreen_weight_lb: float = 0.0
    windscreen_removed: bool = False
    windscreen_weight_lb: float = 0.0
    # FACEHARD-only: the answer to "Do you wish the projectile's SOFT AP cap
    # or HOOD to work?" asked for 15 < OB <= 20 degrees (FH80MAIN.BAS:536-545,
    # the "zone of mixed results"). True = it works.
    softcap_works_in_zomr: bool = True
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
    # Only FACEHARD computes a holing limit. The single-limit formulas report
    # NaN there (never a made-up fraction of the NBL), and views use this to
    # say "not modelled" rather than "no value".
    models_holing_limit: bool = False

    @abstractmethod
    def compute(self, inputs: ShotInputs):
        """Return a Result; a refusal frame (`result.refused_result`) for
        input the kernel cannot answer."""
        ...

    @abstractmethod
    def applicable(self, inputs: ShotInputs):
        """Report whether this kernel is appropriate for the given inputs."""
        ...

    def with_neighbor_quality(
        self, inputs: ShotInputs, neighbor: Armor,
    ) -> tuple[PenetrationKernel, ShotInputs] | str:
        """Re-target a shot at `neighbor`'s documented plate quality.

        Used only by `uncertainty.compute_bounded_via_neighbors`, for an
        armor whose own plate quality is undocumented. Returns the
        (kernel, inputs) pair to run, or a string saying why this kernel
        cannot use that neighbor.

        The base answer is that the kernel has no plate-quality input at
        all: a formula that ignores quality would return the same number for
        every neighbor, which is a central value in disguise, not a bound.
        """
        return (
            f"{self.name} has no plate-quality input, so it cannot bound an "
            "armor of undocumented quality"
        )

    def bracket_alternatives(
        self, central, perturbed: ShotInputs, result,
    ) -> list[tuple[ShotInputs, str]]:
        """Other inputs the uncertainty bracket must also cover at one of its
        perturbed points, each with the note that explains it.

        `central` is the Result of the shot as entered, `perturbed` the
        inputs of one bracket point and `result` the kernel's Result there.
        A kernel overrides this when a perturbed point brings up a question
        that the central shot did not: the answer was never asked for, so the
        bracket has to span every answer. The base kernel has none.
        """
        return []


# ----- Shared physics helpers ----------------------------------------------------


OB_BAND_DEG = 2.5


def obliquity_bracket(
    kernel: PenetrationKernel,
    inputs: ShotInputs,
    limit_at: Callable[[float], float],
) -> ResultBracket:
    """±2.5° obliquity band on a single-limit kernel's NBL (no holing limit).

    `limit_at(ob)` evaluates the kernel's formula at an obliquity. Each side
    is evaluated only where the kernel itself would answer: below 0° the
    impact is the mirror image, so the low side is clamped at 0°; a side the
    kernel refuses (outside its envelope, or no longer striking the plate)
    is left out and named in `incomplete_reason` — never computed at a
    clamped angle under the ±2.5° label.
    """
    central_ob = abs(inputs.obliquity_deg)      # a negative angle is the mirror image
    values = [limit_at(central_ob)]
    missing = ""
    for delta in (-OB_BAND_DEG, +OB_BAND_DEG):
        ob = max(0.0, central_ob + delta)
        note = kernel.applicable(replace(inputs, obliquity_deg=ob))
        if note.level is Applicability.REFUSE:
            missing = (
                f"no {kernel.name} value at Ob{delta:+.1f}° (={ob:.1f}°): "
                f"{note.message}"
            )
            continue
        values.append(limit_at(ob))
    nan = float("nan")
    return ResultBracket(
        nbl_low_fps=min(values), nbl_high_fps=max(values),
        hbl_low_fps=nan, hbl_high_fps=nan,
        incomplete_reason=missing,
    )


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


def shot_number_problem(inputs: ShotInputs) -> str | None:
    """What is wrong with the shot's plain numbers, as a sentence, or None.

    Plate thickness, projectile diameter and weight must be finite and
    greater than zero; the striking velocity finite and not negative; the
    obliquity finite. Written with `not (x > 0)` so that a not-a-number
    fails every test instead of passing them all.
    """
    for label, value in (
        ("plate thickness", inputs.plate_thickness_in),
        ("projectile diameter", inputs.projectile_diameter_in),
        ("projectile weight", inputs.projectile_weight_lb),
    ):
        if not (math.isfinite(value) and value > 0):
            return f"{label} must be a finite number greater than zero; got {value!r}"
    vs = inputs.striking_velocity_fps
    if not (math.isfinite(vs) and vs >= 0):
        return f"striking velocity must be a finite number, not negative; got {vs!r}"
    if not math.isfinite(inputs.obliquity_deg):
        return f"obliquity must be a finite number; got {inputs.obliquity_deg!r}"
    return None


def unusable_limit_reason(kernel_name: str, compute_limit) -> tuple[float, str | None]:
    """Run a single-limit formula; return (limit, None), or (NaN, reason)
    when it cannot give a finite limit greater than zero (magnitudes that
    overflow, or a plate so thin that the limit underflows to nothing)."""
    try:
        limit = compute_limit()
    except (ArithmeticError, ValueError) as exc:
        return float("nan"), (
            f"{kernel_name}: the formula cannot be evaluated for these inputs "
            f"({type(exc).__name__}: {exc})")
    if not (math.isfinite(limit) and limit > 0):
        return float("nan"), (
            f"{kernel_name}: the formula gives no usable limit velocity for "
            f"these inputs (it evaluates to {limit!r})")
    return limit, None


def is_face_hardened(armor: Armor) -> bool:
    return armor.type is ArmorType.FACE_HARDENED


def unsourced_pqf_reason(armor: Armor) -> str | None:
    """Why a single-value answer must be refused for this armor, or None.

    Okun (reference doc §7.5) gives no plate quality for some armors
    (Russian/Soviet, Austro-Hungarian, French WWI). Their YAML carries
    `is_sourced: false`; every kernel refuses a central value for them so that
    charts and sweeps cannot show one either. Bounds come from
    `uncertainty.compute_bounded_via_neighbors`.
    """
    blocks = [b for b in (armor.pqf_m79apclc, armor.pqf_facehard) if b is not None]
    if any(not b.is_sourced for b in blocks):
        return (
            f"armor {armor.id!r} has no documented plate quality (unsourced "
            "PQF) — no single-value answer; see the neighbor-bounded range"
        )
    return None


def is_homogeneous(armor: Armor) -> bool:
    return armor.type is ArmorType.HOMOGENEOUS


def shell_caliber_density(weight_lb: float, diameter_in: float) -> float:
    """W/D³ — projectile density in the historical T/D formulae."""
    return weight_lb / (diameter_in ** 3)
