"""De Marre Nickel-Steel penetration formula (France, ca. 1890).

Reference: naval_penetration_data.md §1.3 (Hstfrmla.php §IV.A by Okun).

    T/D = 0.00005021 · D^0.07144 · [(W/D³)·(V/C)²·cos³(Ob)]^0.71429

Solved for V_NBL given T, D, W, C, Ob:

    V_NBL = C · sqrt( ((T/D) / (0.00005021 · D^0.07144))^(1/0.71429) / ((W/D³)·cos³(Ob)) )

Validity envelope (per reference doc):
  - pointed projectiles
  - low obliquity (≤ 30°)
  - homogeneous ductile plate
  - T/D in [0.1, 0.75]

Holing limit not modeled separately by De Marre; HBL ≈ 0.92 × NBL is a
common Okun-era convention, applied here with a flag in `notes`.
"""

from __future__ import annotations

import math

from alpheidae.calc.kernels import (
    PenetrationKernel,
    ShotInputs,
    is_face_hardened,
    shell_caliber_density,
)
from alpheidae.calc.result import (
    Applicability,
    ApplicabilityNote,
    Result,
    ResultBracket,
)
from alpheidae.citations import Citation


_DE_MARRE_C0 = 0.00005021
_DE_MARRE_D_EXP = 0.07144
_DE_MARRE_OUTER_EXP = 0.71429
_HBL_TO_NBL_RATIO = 0.92  # Okun's customary HBL approximation when not native


# Default per-armor De Marre C coefficients. The user may override per-call.
# C ≈ 1.20–1.25 for Cr-Ni-steel armors such as STS at normal obliquity
# (reference §1.3); C=1.21 reproduces M79APCLC for STS at 1-cal thickness.
DE_MARRE_C_DEFAULT_HOMOGENEOUS = 1.21
DE_MARRE_C_DEFAULT_FACE_HARDENED = 1.50  # rough; face-hardened plates vary widely


_CITATION_DE_MARRE = Citation(
    source="Okun, 'Major Historical Naval Armor Penetration Formulae' §IV.A "
    "(De Marre Nickel-Steel)",
    url="http://navweaps.com/index_nathan/Hstfrmla.php",
)


def _de_marre_C_for(armor) -> float:  # noqa: ANN001 — armor pydantic model
    if is_face_hardened(armor):
        return DE_MARRE_C_DEFAULT_FACE_HARDENED
    return DE_MARRE_C_DEFAULT_HOMOGENEOUS


def de_marre_v_nbl(
    plate_thickness_in: float,
    diameter_in: float,
    weight_lb: float,
    obliquity_deg: float,
    C: float,
) -> float:
    """Solve the De Marre formula for V_NBL given T, D, W, Ob, C."""
    if diameter_in <= 0 or weight_lb <= 0 or C <= 0 or plate_thickness_in <= 0:
        raise ValueError("De Marre inputs must all be positive")
    cos_ob = math.cos(math.radians(obliquity_deg))
    # 1e-9 threshold: math.cos(radians(90)) is ~6e-17, not 0 — a bare <= 0
    # test admits exactly-90° grazing and returns absurd ~1e27 fps limits.
    if cos_ob <= 1e-9:
        raise ValueError("De Marre: obliquity must yield cos(Ob) > 0 (Ob < 90°)")
    t_over_d = plate_thickness_in / diameter_in
    inner = (t_over_d / (_DE_MARRE_C0 * diameter_in ** _DE_MARRE_D_EXP)) ** (
        1.0 / _DE_MARRE_OUTER_EXP
    )
    w_over_d3 = shell_caliber_density(weight_lb, diameter_in)
    v_squared = inner / (w_over_d3 * cos_ob ** 3)
    return C * math.sqrt(v_squared)


class DeMarreKernel(PenetrationKernel):
    name = "de_marre"
    primary_target_class = "either"  # ductile primarily; FH usable but warns

    def __init__(self, C_override: float | None = None):
        self._C_override = C_override

    def applicable(self, inputs: ShotInputs) -> ApplicabilityNote:
        if abs(inputs.obliquity_deg) > 30.0:
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"De Marre validity envelope is Ob ≤ 30°; got {inputs.obliquity_deg:.1f}°",
            )
        t_over_d = inputs.plate_thickness_in / inputs.projectile_diameter_in
        if not (0.1 <= t_over_d <= 0.75):
            return ApplicabilityNote(
                Applicability.WARN,
                f"De Marre validity envelope is T/D in [0.1, 0.75]; got {t_over_d:.3f}",
            )
        if is_face_hardened(inputs.armor):
            return ApplicabilityNote(
                Applicability.WARN,
                "De Marre is calibrated for ductile homogeneous plate; "
                "face-hardened result is approximate",
            )
        return ApplicabilityNote(Applicability.OK, "")

    def compute(self, inputs: ShotInputs) -> Result:
        applicability = self.applicable(inputs)
        # Even in REFUSE state we compute (the GUI shows applicability separately)
        C = self._C_override if self._C_override is not None else _de_marre_C_for(inputs.armor)
        nbl = de_marre_v_nbl(
            plate_thickness_in=inputs.plate_thickness_in,
            diameter_in=inputs.projectile_diameter_in,
            weight_lb=inputs.projectile_weight_lb,
            obliquity_deg=inputs.obliquity_deg,
            C=C,
        )
        hbl = _HBL_TO_NBL_RATIO * nbl

        bracket = _bracket(inputs, C)

        notes: list[str] = [
            "De Marre does not separately model holing limit; "
            f"HBL approximated as {_HBL_TO_NBL_RATIO}×NBL per Okun convention.",
        ]
        if applicability.level is Applicability.REFUSE:
            notes.append(f"WARNING: {applicability.message}")

        intermediates = {
            "C_de_marre": C,
            "T_over_D": inputs.plate_thickness_in / inputs.projectile_diameter_in,
            "W_over_D3": shell_caliber_density(
                inputs.projectile_weight_lb, inputs.projectile_diameter_in
            ),
            "cos_Ob": math.cos(math.radians(inputs.obliquity_deg)),
        }
        return Result(
            kernel=self.name,
            naval_limit_fps=nbl,
            holing_limit_fps=hbl,
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_nbl_of_strike=100.0 * inputs.striking_velocity_fps / nbl,
            pct_hbl_of_strike=100.0 * inputs.striking_velocity_fps / hbl,
            bracket=bracket,
            intermediates=intermediates,
            formula_used=(
                "De Marre Ni-Steel: T/D = 0.00005021·D^0.07144·"
                "[(W/D³)·(V/C)²·cos³(Ob)]^0.71429, solved for V"
            ),
            citations=[_CITATION_DE_MARRE],
            applicability=applicability,
            obliquity_breakdown=inputs.obliquity_breakdown,
            notes=notes,
        )


def _bracket(inputs: ShotInputs, C: float) -> ResultBracket:
    """±2.5° Ob bracket on NBL/HBL (V perturbation only affects %strike, not NBL)."""
    base_args = dict(
        plate_thickness_in=inputs.plate_thickness_in,
        diameter_in=inputs.projectile_diameter_in,
        weight_lb=inputs.projectile_weight_lb,
        C=C,
    )
    # Clamp the +2.5° perturbation below 90° — cos(Ob) ≤ 0 raises in the solver
    # (reachable via deck scenarios where Ob ≥ 87.5°).
    nbl_low = de_marre_v_nbl(
        obliquity_deg=min(89.9, inputs.obliquity_deg + 2.5), **base_args)
    nbl_high = de_marre_v_nbl(obliquity_deg=max(0.0, inputs.obliquity_deg - 2.5), **base_args)
    if nbl_low > nbl_high:
        nbl_low, nbl_high = nbl_high, nbl_low
    return ResultBracket(
        nbl_low_fps=nbl_low,
        nbl_high_fps=nbl_high,
        hbl_low_fps=_HBL_TO_NBL_RATIO * nbl_low,
        hbl_high_fps=_HBL_TO_NBL_RATIO * nbl_high,
    )
