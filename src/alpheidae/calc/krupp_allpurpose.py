"""Krupp All-Purpose penetration formula (Germany, 1930s; G.Kdos. 100 / 144).

Reference: naval_penetration_data.md §1.3 second sub-section.

    T/D = 0.30386 · D^0.25 · [(W/D³) · (V/C)²]^0.625

Normal obliquity only: the reference says of it "For normal obliquity only;
obliquity handled by separate tables/curves per projectile", and those G.Kdos.
100 curves are not in hand. The kernel therefore answers at normal impact and
REFUSES any other obliquity. (Until the December 2026 audit it applied
`V = V_normal / cos(Ob)` up to 30° with a warning. That law has no source, and
against FACEHARD for the same shell and plate it rose 5 to 9 % too slowly
between 10° and 30°.)

Solved for V_NBL at normal obliquity:

    V_NBL = C · sqrt( ((T/D) / (0.30386 · D^0.25))^(1/0.625) / (W/D³) )

Refuses if no documented C-value exists for the (shell, armor) pair. The
formula has no holing limit; `holing_limit_fps` is NaN.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from alpheidae.calc.kernels import (
    PenetrationKernel,
    ShotInputs,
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
from alpheidae.data.models import ShellType

_KRUPP_C0 = 0.30386
_KRUPP_D_EXP = 0.25
_KRUPP_OUTER_EXP = 0.625
_NAN = float("nan")

# What counts as normal impact: the reducer rounds its angle to nine decimals.
KRUPP_NORMAL_TOLERANCE_DEG = 1e-6

# Shell types the single Ste. 42 coefficient is offered for: the reference
# lists it among the values "for representative APC".
_APC_TYPES = frozenset({ShellType.APC, ShellType.APCBC})


class PlateState(str, Enum):
    """Which G.Kdos. 100 row is wanted.

    The reference lists three C-values per projectile: against Wh
    (homogeneous) with the projectile intact, and against KC n/A (face-
    hardened) for the projectile coming through BROKEN or INTACT. So for a
    face-hardened plate INTACT / BROKEN select the projectile's condition;
    a homogeneous plate has the single HOMOGENEOUS row, used whatever state
    is asked for. (The name is historical — it is the projectile, not the
    plate, that is intact or broken.)
    """

    INTACT = "intact"
    BROKEN = "broken"
    HOMOGENEOUS = "homogeneous"  # Wh; projectile intact


@dataclass(frozen=True, slots=True)
class KruppCKey:
    """Lookup key for the per-projectile/per-armor Krupp C-table."""

    shell_id: str
    armor_id: str
    plate_state: PlateState


# C-values transcribed from naval_penetration_data.md §1.3 (Okun, Hstfrmla.php
# Table), each given there as "Wh, intact / KC n/A, broken / KC n/A, intact".
# Keys are (shell_id, armor_id, row); ids are the registry ids in data/.
KRUPP_C_TABLE: dict[KruppCKey, float] = {
    # 5.91" L/3.7 (German Nürnberg — 15 cm SK C/25)
    KruppCKey("DE_APC_L37_15cm_C25", "DE_Wotan_Hart", PlateState.HOMOGENEOUS): 690.0,
    KruppCKey("DE_APC_L37_15cm_C25", "DE_KCnA_1934", PlateState.BROKEN): 739.0,
    KruppCKey("DE_APC_L37_15cm_C25", "DE_KCnA_1934", PlateState.INTACT): 780.0,

    # 8.00" L/4.4 (German Hipper — 20.3 cm SK C/34)
    KruppCKey("DE_APC_L44_8in", "DE_Wotan_Hart", PlateState.HOMOGENEOUS): 660.0,
    KruppCKey("DE_APC_L44_8in", "DE_KCnA_1934", PlateState.BROKEN): 637.0,
    KruppCKey("DE_APC_L44_8in", "DE_KCnA_1934", PlateState.INTACT): 650.0,

    # 11.14" L/4.4 (Scharnhorst)
    KruppCKey("DE_283mm_skc34_L44_apc", "DE_Wotan_Hart", PlateState.HOMOGENEOUS): 665.0,
    KruppCKey("DE_283mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.BROKEN): 680.0,
    KruppCKey("DE_283mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.INTACT): 704.0,

    # 14.96" L/4.4 (Bismarck)
    KruppCKey("DE_380mm_skc34_L44_apc", "DE_Wotan_Hart", PlateState.HOMOGENEOUS): 658.0,
    KruppCKey("DE_380mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.BROKEN): 676.0,
    KruppCKey("DE_380mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.INTACT): 685.0,

    # Mild Ste. 42 shipbuilding steel: one C for any APC. No such armor ships
    # in data/; a user-defined armor with this id picks the row up.
    KruppCKey("*_any_apc", "DE_Ste42", PlateState.HOMOGENEOUS): 525.0,
}

# Rows the reference also lists but which cannot be tied to a registry shell
# without guessing: G.Kdos. 100's figures for the BRITISH 15-inch ("Hood") and
# 16-inch ("Nelson") guns against German plate, described as the "German-
# projectile equivalent". Which British shell they stand for is not stated, so
# they are recorded here and deliberately left out of the lookup.
# (label, Wh intact, KC n/A broken, KC n/A intact)
KRUPP_C_UNMAPPED_ROWS: tuple[tuple[str, float, float, float], ...] = (
    ('15.00" (British Hood)', 663.0, 678.0, 689.0),
    ('16.00" (British Nelson)', 655.0, 674.0, 687.0),
)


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

    A homogeneous plate has a single row, returned whatever state is asked
    for. Falls back to the `*_any_apc` wildcard row for armors whose
    documented C applies to any APC shell (G.Kdos. 100 gives Ste. 42 a single
    C ≈ 525).
    """
    row = lookup_krupp_row(shell_id, armor_id, plate_state)
    return None if row is None else row[0]


def lookup_krupp_row(
    shell_id: str,
    armor_id: str,
    plate_state: PlateState,
) -> tuple[float, PlateState, bool] | None:
    """The table row for a (shell, armor, state) triple: its C, the state of
    the row actually found (HOMOGENEOUS for a Wh plate, whatever was asked
    for) and whether it is the `*_any_apc` wildcard row. None if no row."""
    for shell_key in (shell_id, "*_any_apc"):
        for state in (plate_state, PlateState.HOMOGENEOUS):
            c = KRUPP_C_TABLE.get(KruppCKey(shell_key, armor_id, state))
            if c is not None:
                return c, state, shell_key != shell_id
    return None


def krupp_v_nbl(
    plate_thickness_in: float,
    diameter_in: float,
    weight_lb: float,
    C: float,
) -> float:
    """Solve the Krupp All-Purpose formula for V_NBL at NORMAL impact.

    The formula has no obliquity term (G.Kdos. 100 handled obliquity with
    per-projectile curves, which are not in hand), so neither has this.
    """
    if not all(math.isfinite(x) and x > 0
               for x in (plate_thickness_in, diameter_in, weight_lb, C)):
        raise ValueError("Krupp inputs must be finite and positive")
    t_over_d = plate_thickness_in / diameter_in
    inner = (t_over_d / (_KRUPP_C0 * diameter_in ** _KRUPP_D_EXP)) ** (
        1.0 / _KRUPP_OUTER_EXP
    )
    w_over_d3 = shell_caliber_density(weight_lb, diameter_in)
    return C * math.sqrt(inner / w_over_d3)


class KruppAllPurposeKernel(PenetrationKernel):
    name = "krupp_allpurpose"
    primary_target_class = "either"

    def __init__(self, plate_state: PlateState = PlateState.INTACT):
        self._plate_state = plate_state

    def applicable(self, inputs: ShotInputs) -> ApplicabilityNote:
        problem = shot_number_problem(inputs)
        if problem is not None:
            return ApplicabilityNote(Applicability.REFUSE, "Krupp All-Purpose: " + problem)
        if not abs(inputs.obliquity_deg) < MAX_STRIKABLE_OBLIQUITY_DEG:
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"obliquity {inputs.obliquity_deg:.1f}° — the shell does not "
                "strike this plate face",
            )
        unsourced = unsourced_pqf_reason(inputs.armor)
        if unsourced is not None:
            return ApplicabilityNote(Applicability.REFUSE, unsourced)
        row = lookup_krupp_row(inputs.shell.id, inputs.armor.id, self._plate_state)
        if row is not None and row[2] and inputs.shell.type not in _APC_TYPES:
            row = None          # the single Ste. 42 coefficient is for APC
        if row is None:
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"Krupp All-Purpose has no documented C-value for shell "
                f"{inputs.shell.id!r} vs armor {inputs.armor.id!r} "
                f"(state={self._plate_state.value}); refusing rather than guessing.",
            )
        if abs(inputs.obliquity_deg) > KRUPP_NORMAL_TOLERANCE_DEG:
            return ApplicabilityNote(
                Applicability.REFUSE,
                "Krupp All-Purpose is a normal-impact formula: the reference "
                "gives it \"for normal obliquity only; obliquity handled by "
                "separate tables/curves per projectile\", and G.Kdos. 100's "
                "oblique curves are not in hand. This shot strikes at "
                f"{inputs.obliquity_deg:.2f}° from the normal; refusing rather "
                "than apply an obliquity law that has no source. (Set the "
                "impact to 0° for the normal-impact limit.)",
            )
        return ApplicabilityNote(Applicability.OK, "")

    def compute(self, inputs: ShotInputs) -> Result:
        applicability = self.applicable(inputs)
        if applicability.level is Applicability.REFUSE:
            return refused_result(
                self.name, inputs.striking_velocity_fps, applicability,
                citations=[_CITATION_KRUPP],
                obliquity_breakdown=inputs.obliquity_breakdown,
            )
        row = lookup_krupp_row(inputs.shell.id, inputs.armor.id, self._plate_state)
        assert row is not None  # applicability check above
        C, row_state, _wildcard = row
        nbl, unusable = unusable_limit_reason("Krupp All-Purpose", lambda: krupp_v_nbl(
            plate_thickness_in=inputs.plate_thickness_in,
            diameter_in=inputs.projectile_diameter_in,
            weight_lb=inputs.projectile_weight_lb,
            C=C,
        ))
        if unusable is not None:
            return refused_result(
                self.name, inputs.striking_velocity_fps,
                ApplicabilityNote(Applicability.REFUSE, unusable),
                citations=[_CITATION_KRUPP],
                obliquity_breakdown=inputs.obliquity_breakdown,
            )

        # The +2.5° side is outside the formula (refused above), so the
        # bracket comes back marked incomplete; the low side is 0° itself.
        bracket = obliquity_bracket(self, inputs, lambda ob: nbl)

        return Result(
            kernel=self.name,
            naval_limit_fps=nbl,
            holing_limit_fps=_NAN,
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_nbl_of_strike=100.0 * inputs.striking_velocity_fps / nbl,
            pct_hbl_of_strike=_NAN,
            bracket=bracket,
            intermediates={
                "C_krupp": C,
                # The row the coefficient came from, and the one asked for
                # (a Wh plate has the single HOMOGENEOUS row).
                "plate_state": row_state.value,  # type: ignore[dict-item]
                "plate_state_asked": self._plate_state.value,  # type: ignore[dict-item]
                "T_over_D": inputs.plate_thickness_in / inputs.projectile_diameter_in,
                "W_over_D3": shell_caliber_density(
                    inputs.projectile_weight_lb, inputs.projectile_diameter_in
                ),
            },
            formula_used=(
                "Krupp All-Purpose (G.Kdos. 100): "
                "T/D = 0.30386·D^0.25·[(W/D³)·(V/C)²]^0.625, normal impact"
            ),
            citations=[_CITATION_KRUPP],
            applicability=applicability,
            obliquity_breakdown=inputs.obliquity_breakdown,
            notes=[
                "Krupp is a normal-impact formula; G.Kdos. 100's per-projectile "
                "obliquity curves are not in hand, so no off-normal value is offered.",
                "Krupp ignores the shatter / plug physics that FACEHARD models. "
                "Use FACEHARD for primary research.",
                "Krupp gives a single limit velocity; it has no holing limit "
                "(HBL not modelled by this formula).",
            ],
        )
