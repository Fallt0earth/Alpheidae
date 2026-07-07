"""USN Empirical / Garzke-Dulin penetration formula.

Reverse-engineered fit by John Priestle (navweaps.com/index_tech/tech-109.php).
Reference: naval_penetration_data.md §1.3 fourth sub-section.

    T = s · (W/D²) · V² · cos(Ob)

where s ≈ 5.091e-7 is the Priestle average across 14 WWII naval guns
(RMSD 1.38" T). This is *not* a face-hardened formula and not recommended for
serious work; it exists in the toolkit because so many published penetration
tables (most navweaps gun pages) cite "based on the USN Empirical Formula" and
the historian needs cross-comparison ability.

Solved for V_NBL:

    V_NBL = sqrt( T / (s · (W/D²) · cos(Ob)) )

HBL is reported equal to NBL for this formula (no separate holing model).
"""

from __future__ import annotations

import math

from alpheidae.calc.kernels import PenetrationKernel, ShotInputs
from alpheidae.calc.result import (
    Applicability,
    ApplicabilityNote,
    Result,
    ResultBracket,
)
from alpheidae.citations import Citation


_S_PRIESTLE_DEFAULT = 5.091e-7

_CITATION_USN_EMPIRICAL = Citation(
    source="Priestle, 'Reverse Engineering the Garzke-Dulin "
    "Penetration Formula' (navweaps.com/index_tech/tech-109.php); "
    "Garzke & Dulin battleship volumes (1976/1980/1985)",
    url="http://www.navweaps.com/index_tech/tech-109.php",
)


def usn_empirical_v_nbl(
    plate_thickness_in: float,
    diameter_in: float,
    weight_lb: float,
    obliquity_deg: float,
    s: float = _S_PRIESTLE_DEFAULT,
) -> float:
    if min(plate_thickness_in, diameter_in, weight_lb, s) <= 0:
        raise ValueError("USN Empirical inputs must be positive")
    cos_ob = math.cos(math.radians(obliquity_deg))
    # 1e-9 threshold: cos(radians(90)) is ~6e-17, not 0 (fp) — catch grazing.
    if cos_ob <= 1e-9:
        raise ValueError("USN Empirical: cos(Ob) must be > 0")
    w_over_d_sq = weight_lb / (diameter_in ** 2)
    return math.sqrt(plate_thickness_in / (s * w_over_d_sq * cos_ob))


class UsnEmpiricalKernel(PenetrationKernel):
    name = "usn_empirical"
    primary_target_class = "homogeneous"

    def __init__(self, s_override: float | None = None):
        self._s = s_override if s_override is not None else _S_PRIESTLE_DEFAULT

    def applicable(self, inputs: ShotInputs) -> ApplicabilityNote:
        return ApplicabilityNote(
            Applicability.WARN,
            "USN Empirical is a reverse-engineered fit (RMSD 1.38\" T) — "
            "use only for cross-comparison with secondary literature, "
            "not for primary research conclusions",
        )

    def compute(self, inputs: ShotInputs) -> Result:
        applicability = self.applicable(inputs)
        nbl = usn_empirical_v_nbl(
            plate_thickness_in=inputs.plate_thickness_in,
            diameter_in=inputs.projectile_diameter_in,
            weight_lb=inputs.projectile_weight_lb,
            obliquity_deg=inputs.obliquity_deg,
            s=self._s,
        )
        # USN Empirical does not separately model HBL; report NBL=HBL with a note.
        hbl = nbl
        bracket = _bracket(inputs, self._s)

        return Result(
            kernel=self.name,
            naval_limit_fps=nbl,
            holing_limit_fps=hbl,
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_nbl_of_strike=100.0 * inputs.striking_velocity_fps / nbl,
            pct_hbl_of_strike=100.0 * inputs.striking_velocity_fps / hbl,
            bracket=bracket,
            intermediates={
                "s_priestle": self._s,
                "W_over_D_sq": inputs.projectile_weight_lb / (inputs.projectile_diameter_in ** 2),
                "cos_Ob": math.cos(math.radians(inputs.obliquity_deg)),
            },
            formula_used=(
                f"USN Empirical (Garzke-Dulin / Priestle fit): "
                f"T = {self._s:.3e}·(W/D²)·V²·cos(Ob), solved for V"
            ),
            citations=[_CITATION_USN_EMPIRICAL],
            applicability=applicability,
            obliquity_breakdown=inputs.obliquity_breakdown,
            notes=[
                "USN Empirical does not distinguish NBL vs HBL; reporting NBL=HBL.",
                "Priestle's fit RMSD across 14 WWII guns is 1.38\" T — uncertainty large.",
            ],
        )


def _bracket(inputs: ShotInputs, s: float) -> ResultBracket:
    base = dict(
        plate_thickness_in=inputs.plate_thickness_in,
        diameter_in=inputs.projectile_diameter_in,
        weight_lb=inputs.projectile_weight_lb,
        s=s,
    )
    # Clamp below 90° — cos(Ob) ≤ 0 raises in the solver (deck scenarios).
    nbl_low = usn_empirical_v_nbl(
        obliquity_deg=min(89.9, inputs.obliquity_deg + 2.5), **base)
    nbl_high = usn_empirical_v_nbl(obliquity_deg=max(0.0, inputs.obliquity_deg - 2.5), **base)
    if nbl_low > nbl_high:
        nbl_low, nbl_high = nbl_high, nbl_low
    return ResultBracket(
        nbl_low_fps=nbl_low,
        nbl_high_fps=nbl_high,
        hbl_low_fps=nbl_low,
        hbl_high_fps=nbl_high,
    )
