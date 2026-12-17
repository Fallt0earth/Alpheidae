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

The formula has no holing limit; `holing_limit_fps` is NaN.
"""

from __future__ import annotations

import math

from alpheidae.calc.kernels import (
    PenetrationKernel,
    ShotInputs,
    is_face_hardened,
    obliquity_bracket,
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

_S_PRIESTLE_DEFAULT = 5.091e-7
_NAN = float("nan")

_CITATION_USN_EMPIRICAL = Citation(
    source="John Priestle's reverse-engineered fit of the Garzke-Dulin "
    "formula (navweaps.com/index_tech/tech-109.php), as given in "
    "Docs/naval_penetration_data.md section 1.3; Garzke & Dulin battleship "
    "volumes (1976/1980/1985)",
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
        problem = shot_number_problem(inputs)
        if problem is not None:
            return ApplicabilityNote(Applicability.REFUSE, "USN Empirical: " + problem)
        if not (math.isfinite(self._s) and self._s > 0):
            return ApplicabilityNote(
                Applicability.REFUSE,
                "USN Empirical: the coefficient s must be a finite number "
                f"greater than zero; got {self._s!r}",
            )
        # A negative angle is the mirror image of the same impact.
        if not abs(inputs.obliquity_deg) < MAX_STRIKABLE_OBLIQUITY_DEG:
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"obliquity {inputs.obliquity_deg:.1f}° — the shell does not "
                "strike this plate face",
            )
        unsourced = unsourced_pqf_reason(inputs.armor)
        if unsourced is not None:
            return ApplicabilityNote(Applicability.REFUSE, unsourced)
        if is_face_hardened(inputs.armor):
            # Reference §1.3, in full: "Validity: APC shells, vertical
            # homogeneous Class B armor, normal/zero range; *not* a
            # face-hardened formula and *not* recommended over
            # FACEHARD/M79APCLC for serious work."
            return ApplicabilityNote(
                Applicability.REFUSE,
                "the USN Empirical formula is a fit to penetration of "
                "homogeneous (Class B) plate and takes no account of armor "
                "type — it is not a face-hardened formula",
            )
        return ApplicabilityNote(
            Applicability.WARN,
            "USN Empirical is a reverse-engineered fit (RMSD 1.38\" T) — "
            "use only for cross-comparison with secondary literature, "
            "not for primary research conclusions. The project's reference "
            "gives its validity as \"APC shells, vertical homogeneous Class B "
            "armor, normal/zero range\"; the formula itself has no limit of "
            "obliquity and none is enforced here",
        )

    def compute(self, inputs: ShotInputs) -> Result:
        applicability = self.applicable(inputs)
        if applicability.level is Applicability.REFUSE:
            return refused_result(
                self.name, inputs.striking_velocity_fps, applicability,
                citations=[_CITATION_USN_EMPIRICAL],
                obliquity_breakdown=inputs.obliquity_breakdown,
            )
        nbl, unusable = unusable_limit_reason("USN Empirical", lambda: usn_empirical_v_nbl(
            plate_thickness_in=inputs.plate_thickness_in,
            diameter_in=inputs.projectile_diameter_in,
            weight_lb=inputs.projectile_weight_lb,
            obliquity_deg=inputs.obliquity_deg,
            s=self._s,
        ))
        if unusable is not None:
            return refused_result(
                self.name, inputs.striking_velocity_fps,
                ApplicabilityNote(Applicability.REFUSE, unusable),
                citations=[_CITATION_USN_EMPIRICAL],
                obliquity_breakdown=inputs.obliquity_breakdown,
            )
        bracket = obliquity_bracket(
            self, inputs,
            lambda ob: usn_empirical_v_nbl(
                plate_thickness_in=inputs.plate_thickness_in,
                diameter_in=inputs.projectile_diameter_in,
                weight_lb=inputs.projectile_weight_lb,
                obliquity_deg=ob, s=self._s,
            ),
        )

        return Result(
            kernel=self.name,
            naval_limit_fps=nbl,
            holing_limit_fps=_NAN,
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_nbl_of_strike=100.0 * inputs.striking_velocity_fps / nbl,
            pct_hbl_of_strike=_NAN,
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
                "USN Empirical gives one penetration limit; it has no holing "
                "limit (HBL not modelled by this formula). The formula takes no "
                "account of armor type or quality.",
                "Priestle's fit RMSD across 14 WWII guns is 1.38\" T — uncertainty large.",
            ],
        )
