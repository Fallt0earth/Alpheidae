"""FacehardKernel — adapter exposing the FACEHARD pipeline as a PenetrationKernel.

Wraps `nbl_pipeline.compute_facehard_nbl_hbl` with the alpheidae
ShotInputs/Result contract so it sits alongside the classical kernels and
M79APCLC in the GUI's kernel selector.

With gratitude to Nathan Okun for sharing his work.

PORT STATUS: all captured FACEHD80.EXE fixtures pass ±1 ft/s numeric parity,
dispatch parity, damage parity, and verbatim Effective-BL text parity
(`tests/test_facehard_parity.py`; `_KNOWN_PORT_GAPS` is empty). Documented
limitation: OB > 70° shatter regime not ported (kernel refuses).

Armor quality note: FH80 carries its own per-armor Q/QDAM values inside
SUB ARMORINFO — the YAML `pqf_facehard` block is used only for
applicability gating (present? sourced?) and FH80 armor-index mapping,
never multiplied onto the FACEHARD output (that would double-count).
"""

from __future__ import annotations

from alpheidae.calc.facehard.nbl_pipeline import (
    FacehardInputs,
    compute_facehard_nbl_hbl,
)
from alpheidae.calc.kernels import PenetrationKernel, ShotInputs
from alpheidae.calc.result import (
    Applicability,
    ApplicabilityNote,
    BoundedResult,
    Result,
    ResultBracket,
)
from alpheidae.citations import Citation


_CITATION_FACEHARD = Citation(
    source=(
        "Okun, FACEHARD 8.0 (faithful Python port of FH80MAIN/SBM1/SBM2.BAS, "
        "August 2018). With gratitude to Nathan Okun for sharing his work."
    ),
    url="http://www.combinedfleet.com/gunarmor.htm",
)


class FacehardKernel(PenetrationKernel):
    """Faithful Python port of Okun's FACEHARD 8.0 NBL/HBL solver."""

    name = "facehard"
    primary_target_class = "face_hardened"

    def __init__(
        self,
        nation_index: int | None = None,
        projectile_index: int | None = None,
        armor_index: int | None = None,
    ):
        # Optional explicit FH80 indices. If not supplied, the kernel attempts
        # to derive them from the ShotInputs.armor / .shell records (which
        # carry FH80 mapping fields).
        self._nation_index = nation_index
        self._projectile_index = projectile_index
        self._armor_index = armor_index

    def applicable(self, inputs: ShotInputs) -> ApplicabilityNote:
        if inputs.armor.type.value != "face_hardened":
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"FACEHARD is for face-hardened plate only; "
                f"armor {inputs.armor.id!r} is type {inputs.armor.type.value}",
            )
        if inputs.armor.pqf_facehard is None:
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"armor {inputs.armor.id!r} has no pqf_facehard block",
            )
        if not inputs.armor.pqf_facehard.is_sourced:
            # Per Okun §7.5: no central single-value estimate for unsourced
            # PQFs. The GUI routes these through
            # uncertainty.compute_bounded_via_neighbors (which substitutes
            # sourced neighbor armors before calling compute); direct
            # compute() consumers (range chart, bearing sweep) must not
            # receive a central value.
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"armor {inputs.armor.id!r} has unsourced PQF — central value "
                "refused; use compute_bounded_via_neighbors for bounds",
            )
        if inputs.obliquity_deg < 0 or inputs.obliquity_deg > 70.0:
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"FACEHARD happy-path port supports OB in [0°, 70°]; got "
                f"{inputs.obliquity_deg:.2f}° (shatter regime not yet ported)",
            )
        return ApplicabilityNote(Applicability.OK, "")

    def compute(self, inputs: ShotInputs) -> Result | BoundedResult:
        applicability = self.applicable(inputs)
        if applicability.level is Applicability.REFUSE:
            return _refused_result(inputs, applicability)

        # Derive FH80 indices from armor/shell metadata (caller may also supply).
        nation_idx = self._nation_index
        proj_idx = self._projectile_index
        armor_idx = self._armor_index

        if any(v is None for v in (nation_idx, proj_idx, armor_idx)):
            return _refused_result(inputs, ApplicabilityNote(
                Applicability.REFUSE,
                "FacehardKernel requires explicit FH80 nation/projectile/armor "
                "indices (passed via constructor). Auto-derivation from "
                "ShotInputs.armor/shell records is not yet wired.",
            ))

        try:
            out = compute_facehard_nbl_hbl(FacehardInputs(
                armor=armor_idx,
                nation=nation_idx,
                projectile_index=proj_idx,
                plate_thickness_in=inputs.plate_thickness_in,
                diameter_in=inputs.projectile_diameter_in,
                weight_lb=inputs.projectile_weight_lb,
                obliquity_deg=inputs.obliquity_deg,
                body_weight_lb=inputs.projectile_body_weight_lb,
                striking_velocity_fps=inputs.striking_velocity_fps,
                caphd_removed=inputs.caphd_removed,
                curved_plate=inputs.curved_plate,
                backing_wood_in=inputs.backing_wood_in,
                backing_cement_in=inputs.backing_cement_in,
                backing_metal_total_in=inputs.backing_metal_total_in,
                backing_metal_type=inputs.backing_metal_type,
                backing_num_plates=inputs.backing_num_plates,
            ))
        except (ValueError, NotImplementedError) as e:
            return _refused_result(inputs, ApplicabilityNote(
                Applicability.REFUSE, f"FACEHARD pipeline error: {e}",
            ))

        # Bracket: ±2.5° Ob (V perturbation affects %strike, not the NBL itself)
        bracket = _bracket(inputs, nation_idx, proj_idx, armor_idx)

        intermediates: dict[str, float] = dict(out.intermediates)
        notes = list(out.audit)

        return Result(
            kernel=self.name,
            naval_limit_fps=out.vlmt_nbl_fps,
            holing_limit_fps=out.vhol_hbl_fps,
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_nbl_of_strike=100.0 * inputs.striking_velocity_fps / out.vlmt_nbl_fps,
            pct_hbl_of_strike=100.0 * inputs.striking_velocity_fps / out.vhol_hbl_fps,
            bracket=bracket,
            intermediates=intermediates,
            formula_used=(
                "FACEHARD (Okun): VLTRU = (TEFF·MO / (PENCONST·PNL·POLMOD))^VXP, "
                "VXP=1/1.21; faithful Python port of FH80MAIN/SBM1/SBM2.BAS"
            ),
            citations=[_CITATION_FACEHARD],
            applicability=applicability,
            obliquity_strategy="fh80_table",
            obliquity_breakdown=inputs.obliquity_breakdown,
            notes=notes,
        )


def _refused_result(inputs: ShotInputs, applicability: ApplicabilityNote) -> Result:
    return Result(
        kernel="facehard",
        naval_limit_fps=float("nan"),
        holing_limit_fps=float("nan"),
        striking_velocity_fps=inputs.striking_velocity_fps,
        pct_nbl_of_strike=float("nan"),
        pct_hbl_of_strike=float("nan"),
        bracket=ResultBracket(float("nan"), float("nan"), float("nan"), float("nan")),
        formula_used="(refused)",
        citations=[_CITATION_FACEHARD],
        applicability=applicability,
        obliquity_breakdown=inputs.obliquity_breakdown,
        notes=[applicability.message],
    )


def _bracket(inputs: ShotInputs, nation_idx, proj_idx, armor_idx) -> ResultBracket:
    """±2.5° Ob bracket on NBL/HBL by perturbing obliquity.

    All non-obliquity inputs must match the central run exactly — VS drives
    the dispatch's VSCHKFLG lid selection and backing/curved-plate/cap
    fields change TEFF and the damage chain, so dropping any of them would
    bracket a different shot than the central value.
    """
    base = dict(
        armor=armor_idx, nation=nation_idx, projectile_index=proj_idx,
        plate_thickness_in=inputs.plate_thickness_in,
        diameter_in=inputs.projectile_diameter_in,
        weight_lb=inputs.projectile_weight_lb,
        body_weight_lb=inputs.projectile_body_weight_lb,
        striking_velocity_fps=inputs.striking_velocity_fps,
        caphd_removed=inputs.caphd_removed,
        curved_plate=inputs.curved_plate,
        backing_wood_in=inputs.backing_wood_in,
        backing_cement_in=inputs.backing_cement_in,
        backing_metal_total_in=inputs.backing_metal_total_in,
        backing_metal_type=inputs.backing_metal_type,
        backing_num_plates=inputs.backing_num_plates,
    )
    try:
        ob_low = max(0.0, inputs.obliquity_deg - 2.5)
        ob_high = min(70.0, inputs.obliquity_deg + 2.5)
        out_low_ob = compute_facehard_nbl_hbl(FacehardInputs(obliquity_deg=ob_low, **base))
        out_high_ob = compute_facehard_nbl_hbl(FacehardInputs(obliquity_deg=ob_high, **base))
        nbl_low = min(out_low_ob.vlmt_nbl_fps, out_high_ob.vlmt_nbl_fps)
        nbl_high = max(out_low_ob.vlmt_nbl_fps, out_high_ob.vlmt_nbl_fps)
        hbl_low = min(out_low_ob.vhol_hbl_fps, out_high_ob.vhol_hbl_fps)
        hbl_high = max(out_low_ob.vhol_hbl_fps, out_high_ob.vhol_hbl_fps)
        return ResultBracket(
            nbl_low_fps=nbl_low, nbl_high_fps=nbl_high,
            hbl_low_fps=hbl_low, hbl_high_fps=hbl_high,
        )
    except Exception:
        return ResultBracket(
            nbl_low_fps=float("nan"), nbl_high_fps=float("nan"),
            hbl_low_fps=float("nan"), hbl_high_fps=float("nan"),
        )
