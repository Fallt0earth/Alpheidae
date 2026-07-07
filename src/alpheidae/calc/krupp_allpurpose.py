"""Krupp All-Purpose penetration formula (Germany, 1930s; G.Kdos. 100 / 144).

Reference: naval_penetration_data.md §1.3 second sub-section.

    T/D = 0.30386 · D^0.25 · [(W/D³) · (V/C)²]^0.625

Normal obliquity only; obliquity for Krupp formulae was tabulated separately per
projectile (G.Kdos. 100 curves). For v1 we tabulate the C-values from the
reference doc Table for documented shell-armor pairs and apply a simple secant
correction `V = V_normal / cos(Ob)` (see `krupp_v_nbl` docstring) with a
runtime note that the per-projectile G.Kdos. 100 obliquity curves were not
consulted.

Solved for V_NBL at normal obliquity:

    V_NBL = C · sqrt( ((T/D) / (0.30386 · D^0.25))^(1/0.625) / (W/D³) )

Refuses if no documented C-value exists for the (shell, armor) pair.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from alpheidae.calc.kernels import (
    PenetrationKernel,
    ShotInputs,
    shell_caliber_density,
)
from alpheidae.calc.result import (
    Applicability,
    ApplicabilityNote,
    Result,
    ResultBracket,
)
from alpheidae.citations import Citation


_KRUPP_C0 = 0.30386
_KRUPP_D_EXP = 0.25
_KRUPP_OUTER_EXP = 0.625
_HBL_TO_NBL_RATIO = 0.92


class PlateState(str, Enum):
    """G.Kdos. 100 distinguishes plate condition for the C-value lookup."""

    INTACT = "intact"
    BROKEN = "broken"
    HOMOGENEOUS = "homogeneous"  # Wh, Class B, etc.


@dataclass(frozen=True, slots=True)
class KruppCKey:
    """Lookup key for the per-projectile/per-armor Krupp C-table."""

    shell_id: str
    armor_id: str
    plate_state: PlateState


# C-values transcribed from naval_penetration_data.md §1.3 (Okun, Hstfrmla.php
# Table). Keys are (shell_id, armor_id, plate_state). Where the reference
# tabulates only one variant we copy it for both states with a note.
#
# Shell ids match data/guns/*.yaml conventions: nation prefix + caliber + L/r ratio.
KRUPP_C_TABLE: dict[KruppCKey, float] = {
    # 5.91" L/3.7 (German Nürnberg)
    KruppCKey("DE_15cm_skc25_L37_apc", "DE_Wh_homogeneous", PlateState.HOMOGENEOUS): 690.0,
    KruppCKey("DE_15cm_skc25_L37_apc", "DE_KCnA_1934", PlateState.BROKEN): 739.0,
    KruppCKey("DE_15cm_skc25_L37_apc", "DE_KCnA_1934", PlateState.INTACT): 780.0,

    # 8.00" L/4.4 (German Hipper)
    KruppCKey("DE_203mm_skc34_L44_apc", "DE_Wh_homogeneous", PlateState.HOMOGENEOUS): 660.0,
    KruppCKey("DE_203mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.BROKEN): 637.0,
    KruppCKey("DE_203mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.INTACT): 650.0,

    # 11.14" L/4.4 (Scharnhorst)
    KruppCKey("DE_283mm_skc34_L44_apc", "DE_Wh_homogeneous", PlateState.HOMOGENEOUS): 665.0,
    KruppCKey("DE_283mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.BROKEN): 680.0,
    KruppCKey("DE_283mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.INTACT): 704.0,

    # 14.96" L/4.4 (Bismarck)
    KruppCKey("DE_380mm_skc34_L44_apc", "DE_Wh_homogeneous", PlateState.HOMOGENEOUS): 658.0,
    KruppCKey("DE_380mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.BROKEN): 676.0,
    KruppCKey("DE_380mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.INTACT): 685.0,

    # 15.00" (British Hood, German equivalent)
    KruppCKey("DE_380mm_skc34_L44_apc", "BR_VC_pre1925", PlateState.INTACT): 689.0,
    KruppCKey("DE_380mm_skc34_L44_apc", "BR_VC_pre1925", PlateState.BROKEN): 678.0,
    KruppCKey("DE_380mm_skc34_L44_apc", "BR_VC_pre1925", PlateState.HOMOGENEOUS): 663.0,

    # 16.00" (British Nelson)
    KruppCKey("DE_406mm_skc34_L44_apc", "BR_CA_post1930", PlateState.INTACT): 687.0,
    KruppCKey("DE_406mm_skc34_L44_apc", "BR_CA_post1930", PlateState.BROKEN): 674.0,
    KruppCKey("DE_406mm_skc34_L44_apc", "BR_CA_post1930", PlateState.HOMOGENEOUS): 655.0,

    # Mild Ste. 42 shipbuilding steel
    KruppCKey("*_any_apc", "DE_Ste42", PlateState.HOMOGENEOUS): 525.0,
}


_CITATION_KRUPP = Citation(
    source="Okun, 'Major Historical Naval Armor Penetration Formulae' §IV.B "
    "(Krupp All-Purpose); G.Kdos. 100 (1940) C-values transcribed by Okun",
    url="http://navweaps.com/index_nathan/Hstfrmla.php",
)


def lookup_krupp_C(
    shell_id: str,
    armor_id: str,
    plate_state: PlateState,
) -> float | None:
    """Return the documented C-value for a (shell, armor, state) triple, or None.

    Falls back to the `*_any_apc` wildcard row for armors whose documented C
    applies to any APC shell (G.Kdos. 100 gives Ste. 42 a single C ≈ 525).
    """
    exact = KRUPP_C_TABLE.get(KruppCKey(shell_id, armor_id, plate_state))
    if exact is not None:
        return exact
    return KRUPP_C_TABLE.get(KruppCKey("*_any_apc", armor_id, plate_state))


def krupp_v_nbl(
    plate_thickness_in: float,
    diameter_in: float,
    weight_lb: float,
    obliquity_deg: float,
    C: float,
) -> float:
    """Solve the Krupp All-Purpose formula for V_NBL.

    The historical formula is normal-obliquity only; G.Kdos. 100 handled
    obliquity with per-projectile curves that cannot be transcribed to a
    single formula. This kernel applies a simple secant correction
    `V = V_normal / cos(Ob)` as a stated approximation, and the Result
    carries a note that the per-projectile obliquity table was not
    consulted.
    """
    if min(plate_thickness_in, diameter_in, weight_lb, C) <= 0:
        raise ValueError("Krupp inputs must be positive")
    cos_ob = math.cos(math.radians(obliquity_deg))
    # 1e-9 threshold: cos(radians(90)) is ~6e-17, not 0 (fp) — catch grazing.
    if cos_ob <= 1e-9:
        raise ValueError("Krupp: cos(Ob) must be > 0")
    t_over_d = plate_thickness_in / diameter_in
    inner = (t_over_d / (_KRUPP_C0 * diameter_in ** _KRUPP_D_EXP)) ** (
        1.0 / _KRUPP_OUTER_EXP
    )
    w_over_d3 = shell_caliber_density(weight_lb, diameter_in)
    v_normal = C * math.sqrt(inner / w_over_d3)
    return v_normal / cos_ob


class KruppAllPurposeKernel(PenetrationKernel):
    name = "krupp_allpurpose"
    primary_target_class = "either"

    def __init__(self, plate_state: PlateState = PlateState.INTACT):
        self._plate_state = plate_state

    def applicable(self, inputs: ShotInputs) -> ApplicabilityNote:
        C = lookup_krupp_C(inputs.shell.id, inputs.armor.id, self._plate_state)
        if C is None:
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"Krupp All-Purpose has no documented C-value for shell "
                f"{inputs.shell.id!r} vs armor {inputs.armor.id!r} "
                f"(state={self._plate_state.value}); refusing rather than guessing.",
            )
        return ApplicabilityNote(Applicability.OK, "")

    def compute(self, inputs: ShotInputs) -> Result:
        applicability = self.applicable(inputs)
        if applicability.level is Applicability.REFUSE:
            # Still produce a Result frame for UI, but with NaN values and the message.
            return Result(
                kernel=self.name,
                naval_limit_fps=float("nan"),
                holing_limit_fps=float("nan"),
                striking_velocity_fps=inputs.striking_velocity_fps,
                pct_nbl_of_strike=float("nan"),
                pct_hbl_of_strike=float("nan"),
                bracket=ResultBracket(float("nan"), float("nan"), float("nan"), float("nan")),
                formula_used="(refused)",
                citations=[_CITATION_KRUPP],
                applicability=applicability,
                obliquity_breakdown=inputs.obliquity_breakdown,
                notes=[applicability.message],
            )
        C = lookup_krupp_C(inputs.shell.id, inputs.armor.id, self._plate_state)
        assert C is not None  # applicability check above
        nbl = krupp_v_nbl(
            plate_thickness_in=inputs.plate_thickness_in,
            diameter_in=inputs.projectile_diameter_in,
            weight_lb=inputs.projectile_weight_lb,
            obliquity_deg=inputs.obliquity_deg,
            C=C,
        )
        hbl = _HBL_TO_NBL_RATIO * nbl

        bracket = _bracket(inputs, C)

        return Result(
            kernel=self.name,
            naval_limit_fps=nbl,
            holing_limit_fps=hbl,
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_nbl_of_strike=100.0 * inputs.striking_velocity_fps / nbl,
            pct_hbl_of_strike=100.0 * inputs.striking_velocity_fps / hbl,
            bracket=bracket,
            intermediates={
                "C_krupp": C,
                "plate_state": self._plate_state.value,  # type: ignore[dict-item]
                "T_over_D": inputs.plate_thickness_in / inputs.projectile_diameter_in,
                "W_over_D3": shell_caliber_density(
                    inputs.projectile_weight_lb, inputs.projectile_diameter_in
                ),
                "cos_Ob": math.cos(math.radians(inputs.obliquity_deg)),
            },
            formula_used=(
                "Krupp All-Purpose (G.Kdos. 100): "
                "T/D = 0.30386·D^0.25·[(W/D³)·(V/C)²]^0.625, "
                "obliquity via secant correction"
            ),
            citations=[_CITATION_KRUPP],
            applicability=applicability,
            obliquity_breakdown=inputs.obliquity_breakdown,
            notes=[
                "Krupp is normal-obliquity-only; per-projectile G.Kdos. 100 obliquity "
                "tables were NOT consulted. Secant correction V/cos(Ob) used as a "
                "first-order substitute. Treat off-normal results as approximate.",
                "Krupp ignores shatter / plug physics that FACEHARD models; for thick "
                "plates the Krupp NBL tends to be lower (more optimistic for the "
                "projectile) than FACEHARD. Use FACEHARD for primary research.",
                f"HBL approximated as {_HBL_TO_NBL_RATIO}×NBL per Okun convention "
                "(Krupp does not separately model holing limit).",
            ],
        )


def _bracket(inputs: ShotInputs, C: float) -> ResultBracket:
    base = dict(
        plate_thickness_in=inputs.plate_thickness_in,
        diameter_in=inputs.projectile_diameter_in,
        weight_lb=inputs.projectile_weight_lb,
        C=C,
    )
    # Clamp below 90° — cos(Ob) ≤ 0 raises in the solver (deck scenarios).
    nbl_low = krupp_v_nbl(obliquity_deg=min(89.9, inputs.obliquity_deg + 2.5), **base)
    nbl_high = krupp_v_nbl(obliquity_deg=max(0.0, inputs.obliquity_deg - 2.5), **base)
    if nbl_low > nbl_high:
        nbl_low, nbl_high = nbl_high, nbl_low
    return ResultBracket(
        nbl_low_fps=nbl_low,
        nbl_high_fps=nbl_high,
        hbl_low_fps=_HBL_TO_NBL_RATIO * nbl_low,
        hbl_high_fps=_HBL_TO_NBL_RATIO * nbl_high,
    )
