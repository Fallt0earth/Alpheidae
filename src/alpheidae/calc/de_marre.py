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

De Marre gives one limit velocity; it has no holing limit, so the Result's
`holing_limit_fps` is NaN (an earlier version reported 0.92 × NBL, a ratio
with no source).

The reference gives C only for homogeneous Cr-Ni steels (1.20–1.25). There is
no sourced C for face-hardened plate, so the kernel refuses face-hardened
armor unless the caller supplies a C.
"""

from __future__ import annotations

import math

from alpheidae.calc.kernels import (
    PenetrationKernel,
    ShotInputs,
    is_homogeneous,
    obliquity_bracket,
    shell_caliber_density,
    shot_number_problem,
    unsourced_pqf_reason,
    unusable_limit_reason,
)
from alpheidae.calc.result import (
    MAX_STRIKABLE_OBLIQUITY_DEG,
    Applicability,
    ApplicabilityNote,
    Result,
    refused_result,
)
from alpheidae.citations import Citation

_DE_MARRE_C0 = 0.00005021
_DE_MARRE_D_EXP = 0.07144
_DE_MARRE_OUTER_EXP = 0.71429
_NAN = float("nan")


# De Marre C for homogeneous Cr-Ni-steel armor. Okun (NavWeaps, Hstfrmla.php,
# IV.A): "later Chromium-Nickel-steel armors such as STS had normal-obliquity
# 'C'-values of circa 1.2-1.25"; and (apShellVsArmor.php) C = 1.21 "gives a
# value for the NBL very close to my M79APCLC program" at one caliber and
# normal impact - for the 3-inch M79 on 3-inch plate, 1,570 against 1,583
# ft/s. The user may override per call. No face-hardened default exists
# (none is sourced).
DE_MARRE_C_DEFAULT_HOMOGENEOUS = 1.21


_CITATION_DE_MARRE = Citation(
    source="Okun, 'Major Historical Naval Armor Penetration Formulae' §IV.A "
    "(De Marre Nickel-Steel)",
    url="http://navweaps.com/index_nathan/Hstfrmla.php",
)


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


def _plate_kind(inputs: ShotInputs) -> str:
    """The armor type in words: face-hardened, wrought-iron."""
    return inputs.armor.type.value.replace("_", "-")


class DeMarreKernel(PenetrationKernel):
    name = "de_marre"
    # A homogeneous-plate formula. Any other plate needs a caller-supplied C
    # (there is no sourced De Marre coefficient for it) and then warns.
    primary_target_class = "either"

    def __init__(self, C_override: float | None = None):
        self._C_override = C_override

    def applicable(self, inputs: ShotInputs) -> ApplicabilityNote:
        problem = shot_number_problem(inputs)
        if problem is not None:
            return ApplicabilityNote(Applicability.REFUSE, "De Marre: " + problem)
        if self._C_override is not None and not (
                math.isfinite(self._C_override) and self._C_override > 0):
            return ApplicabilityNote(
                Applicability.REFUSE,
                "De Marre: the coefficient C must be a finite number greater "
                f"than zero; got {self._C_override!r}",
            )
        ob = abs(inputs.obliquity_deg)          # a negative angle is the mirror image
        if not ob < MAX_STRIKABLE_OBLIQUITY_DEG:
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"obliquity {inputs.obliquity_deg:.1f}° — the shell does not "
                "strike this plate face",
            )
        unsourced = unsourced_pqf_reason(inputs.armor)
        if unsourced is not None:
            return ApplicabilityNote(Applicability.REFUSE, unsourced)
        homogeneous = is_homogeneous(inputs.armor)
        if not homogeneous and self._C_override is None:
            return ApplicabilityNote(
                Applicability.REFUSE,
                "De Marre Nickel-Steel is a homogeneous-plate formula and no "
                f"sourced De Marre C exists for {_plate_kind(inputs)} "
                "plate; refusing rather than guessing a coefficient",
            )
        if ob > 30.0:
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
        if not homogeneous:
            return ApplicabilityNote(
                Applicability.WARN,
                "De Marre is calibrated for ductile homogeneous plate; the "
                f"{_plate_kind(inputs)} result uses the caller-supplied C",
            )
        return ApplicabilityNote(Applicability.OK, "")

    def compute(self, inputs: ShotInputs) -> Result:
        applicability = self.applicable(inputs)
        if applicability.level is Applicability.REFUSE:
            return refused_result(
                self.name, inputs.striking_velocity_fps, applicability,
                citations=[_CITATION_DE_MARRE],
                obliquity_breakdown=inputs.obliquity_breakdown,
            )
        C = self._C_override if self._C_override is not None else DE_MARRE_C_DEFAULT_HOMOGENEOUS
        nbl, unusable = unusable_limit_reason("De Marre", lambda: de_marre_v_nbl(
            plate_thickness_in=inputs.plate_thickness_in,
            diameter_in=inputs.projectile_diameter_in,
            weight_lb=inputs.projectile_weight_lb,
            obliquity_deg=inputs.obliquity_deg,
            C=C,
        ))
        if unusable is not None:
            return refused_result(
                self.name, inputs.striking_velocity_fps,
                ApplicabilityNote(Applicability.REFUSE, unusable),
                citations=[_CITATION_DE_MARRE],
                obliquity_breakdown=inputs.obliquity_breakdown,
            )

        bracket = obliquity_bracket(
            self, inputs,
            lambda ob: de_marre_v_nbl(
                plate_thickness_in=inputs.plate_thickness_in,
                diameter_in=inputs.projectile_diameter_in,
                weight_lb=inputs.projectile_weight_lb,
                obliquity_deg=ob, C=C,
            ),
        )

        notes: list[str] = [
            "De Marre gives a single limit velocity; it has no holing limit "
            "(HBL not modelled by this formula).",
        ]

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
            holing_limit_fps=_NAN,
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_nbl_of_strike=100.0 * inputs.striking_velocity_fps / nbl,
            pct_hbl_of_strike=_NAN,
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
