"""FacehardKernel — adapter exposing the FACEHARD pipeline as a PenetrationKernel.

Wraps `nbl_pipeline.compute_facehard_nbl_hbl` (and, for the Damage tab,
`damage.compute_facehard_damage`) with the alpheidae ShotInputs/Result
contract so it sits alongside the classical kernels and M79APCLC in the
GUI's kernel selector.

With gratitude to Nathan Okun for sharing his work.

PORT STATUS: every number FACEHD80.EXE prints on its results and ballistic-
limits pages that this port computes is reproduced exactly across the bulk
corpus of real EXE runs in tests/fixtures/facehard/bulk/ (see
tests/dosbox/fh_differential.py), together with the cases where the program
itself refuses an input or stops with a run-time error.

What this adapter adds to the port, and only this:
- Striking velocity is rounded to the whole foot/second FACEHD80 requires
  (INT(VS + .5)); the rounding is reported in the notes.
- Inputs FACEHD80 would refuse come back as a refusal frame with the
  program's own rule quoted, never as an exception.

Armor quality note: FH80 carries its own per-armor Q/QDAM values inside
SUB ARMORINFO — the YAML `pqf_facehard` block is used only for
applicability gating (present? sourced?) and FH80 armor-index mapping,
never multiplied onto the FACEHARD output (that would double-count).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from alpheidae.calc.facehard.armor_info import FH80ArmorIndex
from alpheidae.calc.facehard.damage import (
    DamageInputs,
    DamageOutputs,
    compute_facehard_damage,
)
from alpheidae.calc.facehard.nbl_pipeline import (
    FacehardInputs,
    FacehardOutputs,
    compute_facehard_nbl_hbl,
)
from alpheidae.calc.facehard.qb import BasicRuntimeError
from alpheidae.calc.kernels import PenetrationKernel, ShotInputs, unsourced_pqf_reason
from alpheidae.calc.result import (
    Applicability,
    ApplicabilityNote,
    Result,
    ResultBracket,
    refused_result,
)
from alpheidae.citations import Citation
from alpheidae.data.models import Armor

_CITATION_FACEHARD = Citation(
    source=(
        "Okun, FACEHARD 8.0 (faithful Python port of FH80MAIN/SBM1/SBM2.BAS, "
        "August 2018). With gratitude to Nathan Okun for sharing his work."
    ),
    url="http://www.combinedfleet.com/gunarmor.htm",
)

_NAN = float("nan")
OB_BAND_DEG = 2.5


@dataclass(frozen=True, slots=True)
class FacehardShot:
    """One FACEHARD run in full: the kernel Result plus the port's own
    outputs, for the Damage tab and the limits table.

    `damage` is None when the post-impact chain could not be run;
    `damage_unavailable` then says why (no body weight, or FACEHD80 itself
    stops on this shot).
    """

    result: Result
    limits: FacehardOutputs | None = None
    damage: DamageOutputs | None = None
    damage_unavailable: str | None = None


def _zomr_bracket_note(where: str) -> str:
    return (
        f"Uncertainty bracket: {where} falls in FACEHARD's 15-20° zone of "
        "mixed results, where the program asks whether the soft AP cap or "
        "hood works (FH80MAIN.BAS:536-545). That question does not arise at "
        "the obliquity entered, so the bracket covers both answers there."
    )


def round_striking_velocity(vs_fps: float) -> int:
    """INT(VS + .5): the whole number FACEHD80 would be given."""
    return math.floor(vs_fps + 0.5)


class FacehardKernel(PenetrationKernel):
    """Faithful Python port of Okun's FACEHARD 8.0 NBL/HBL solver."""

    name = "facehard"
    primary_target_class = "face_hardened"
    models_holing_limit = True

    def __init__(
        self,
        nation_index: int | None = None,
        projectile_index: int | None = None,
        armor_index: int | None = None,
    ):
        # Explicit FH80 indices override the ones carried by the armor and
        # shell records (`fh80_armor_index`, `fh80_nation_index`,
        # `fh80_projectile_index`); None means "use the record".
        self._nation_index = nation_index
        self._projectile_index = projectile_index
        self._armor_index = armor_index

    # ---------------------------------------------------------------- indices

    def _indices(self, inputs: ShotInputs) -> tuple[int | None, int | None, int | None]:
        nation = (self._nation_index if self._nation_index is not None
                  else inputs.shell.fh80_nation_index)
        proj = (self._projectile_index if self._projectile_index is not None
                else inputs.shell.fh80_projectile_index)
        armor = (self._armor_index if self._armor_index is not None
                 else inputs.armor.fh80_armor_index)
        return nation, proj, armor

    def with_neighbor_quality(
        self, inputs: ShotInputs, neighbor: Armor,
    ) -> tuple[PenetrationKernel, ShotInputs] | str:
        """FACEHARD's plate quality is the whole ARMORINFO parameter set of an
        armor index, so the neighbor armor replaces the plate outright."""
        if neighbor.type.value != "face_hardened":
            return f"neighbor {neighbor.id!r} is not face-hardened"
        if neighbor.fh80_armor_index is None:
            return f"neighbor {neighbor.id!r} has no FACEHARD armor index"
        nation, proj, _ = self._indices(inputs)
        kernel = FacehardKernel(
            nation_index=nation, projectile_index=proj,
            armor_index=neighbor.fh80_armor_index,
        )
        return kernel, replace(inputs, armor=neighbor)

    # ------------------------------------------------------------ applicable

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
        # Reference document §7.5: no central single-value estimate for an
        # armor of undocumented quality; bounds come from
        # uncertainty.compute_bounded_via_neighbors. Judged on the armor as a
        # whole (either PQF block), the way `uncertainty.compute_shot` does.
        unsourced = unsourced_pqf_reason(inputs.armor)
        if unsourced is not None:
            return ApplicabilityNote(Applicability.REFUSE, unsourced)
        nation, proj, armor = self._indices(inputs)
        missing = [name for name, v in (
            ("armor", armor), ("nation", nation), ("projectile", proj)) if v is None]
        if missing:
            return ApplicabilityNote(
                Applicability.REFUSE,
                "FACEHARD needs Okun's own armor and projectile classes; no "
                f"FH80 {' / '.join(missing)} index is set for this "
                + ("shell" if "armor" not in missing else "armor/shell")
                + " — choose the FACEHARD class by hand (refusing rather "
                "than guessing one)",
            )
        vs = inputs.striking_velocity_fps
        if not math.isfinite(vs) or not (1 <= round_striking_velocity(vs) <= 4000):
            return ApplicabilityNote(
                Applicability.REFUSE,
                "FACEHARD takes a striking velocity of 1 to 4000 ft/sec "
                f"(FH80MAIN.BAS:421-427); got {vs:.1f}",
            )
        return ApplicabilityNote(Applicability.OK, "")

    # --------------------------------------------------------------- compute

    def _pipeline_inputs(self, inputs: ShotInputs, obliquity_deg: float) -> FacehardInputs:
        nation, proj, armor = self._indices(inputs)
        return FacehardInputs(
            armor=armor,
            nation=nation,
            projectile_index=proj,
            plate_thickness_in=inputs.plate_thickness_in,
            diameter_in=inputs.projectile_diameter_in,
            weight_lb=inputs.projectile_weight_lb,
            obliquity_deg=obliquity_deg,
            body_weight_lb=inputs.projectile_body_weight_lb,
            striking_velocity_fps=float(
                round_striking_velocity(inputs.striking_velocity_fps)),
            cap_removed=inputs.cap_removed,
            caphd_removed=inputs.caphd_removed,
            caphd_windscreen_weight_lb=inputs.caphd_windscreen_weight_lb,
            windscreen_removed=inputs.windscreen_removed,
            windscreen_weight_lb=inputs.windscreen_weight_lb,
            curved_plate=inputs.curved_plate,
            backing_wood_in=inputs.backing_wood_in,
            backing_cement_in=inputs.backing_cement_in,
            backing_metal_total_in=inputs.backing_metal_total_in,
            backing_metal_type=inputs.backing_metal_type,
            backing_num_plates=inputs.backing_num_plates,
            softcap_works_in_zomr=inputs.softcap_works_in_zomr,
        )

    def _run(self, inputs: ShotInputs, obliquity_deg: float) -> FacehardOutputs:
        """Run the limits pipeline; ValueError carries FACEHD80's refusal."""
        try:
            return compute_facehard_nbl_hbl(
                self._pipeline_inputs(inputs, obliquity_deg))
        except (ArithmeticError, LookupError) as exc:
            # OverflowError from absurd magnitudes, KeyError from an index
            # outside Okun's tables.
            raise ValueError(f"{type(exc).__name__}: {exc}") from exc

    def compute(self, inputs: ShotInputs) -> Result:
        return self._compute(inputs)[0]

    def compute_shot(self, inputs: ShotInputs) -> FacehardShot:
        """The Result plus FACEHD80's results page: limits, markers, damage."""
        result, limits = self._compute(inputs)
        if limits is None:
            return FacehardShot(result=result)
        if inputs.projectile_body_weight_lb is None:
            return FacehardShot(
                result=result, limits=limits,
                damage_unavailable=(
                    "FACEHARD's post-impact results (plug and remaining "
                    "velocities) are computed from the projectile's BODY "
                    "weight WB (FH80MAIN.BAS:1471-1543), which was not "
                    "given for this shot. The ballistic limits above do not "
                    "depend on it."
                ),
            )
        _, _, armor_idx = self._indices(inputs)
        try:
            damage = compute_facehard_damage(
                limits.intermediates,
                DamageInputs(
                    vs_fps=float(round_striking_velocity(inputs.striking_velocity_fps)),
                    ob_deg=inputs.obliquity_deg,
                    plate_thickness_in=inputs.plate_thickness_in,
                    diameter_in=inputs.projectile_diameter_in,
                    body_weight_lb=inputs.projectile_body_weight_lb,
                    armor=limits.armor_params,
                    armor_idx=int(FH80ArmorIndex(armor_idx)),
                    proj=limits.projectile,
                ),
                markers=limits.markers,
            )
        except BasicRuntimeError as exc:
            return FacehardShot(
                result=result, limits=limits, damage_unavailable=str(exc))
        return FacehardShot(result=result, limits=limits, damage=damage)

    def _compute(self, inputs: ShotInputs) -> tuple[Result, FacehardOutputs | None]:
        applicability = self.applicable(inputs)
        if applicability.level is Applicability.REFUSE:
            return self._refused(inputs, applicability), None
        try:
            out = self._run(inputs, inputs.obliquity_deg)
        except ValueError as exc:
            return self._refused(inputs, ApplicabilityNote(
                Applicability.REFUSE, f"FACEHARD refuses this input: {exc}",
            )), None

        if out.vlmt_nbl_fps <= 0 or out.vhol_hbl_fps <= 0:
            # A plate of a few thousandths of an inch. FACEHD80's own output
            # is unreliable here: depending on the case it prints a page of
            # zeros, "-1.#IND", or stops with "Overflow" (qb.py).
            return self._refused(inputs, ApplicabilityNote(
                Applicability.REFUSE,
                "FACEHARD's ballistic limit truncates to 0 ft/sec for this "
                "plate; the original program's output is not usable there "
                "(it prints zeros or '-1.#IND', or stops with 'Overflow')",
            )), None

        bracket, bracket_notes = self._bracket(inputs, out)
        notes = list(out.audit)
        notes.extend(bracket_notes)
        vs_whole = round_striking_velocity(inputs.striking_velocity_fps)
        if vs_whole != inputs.striking_velocity_fps:
            notes.insert(0, (
                f"Striking velocity {inputs.striking_velocity_fps:.2f} ft/sec "
                f"entered as {vs_whole} — FACEHARD takes whole numbers only "
                "(FH80MAIN.BAS:421-427)"
            ))
        if bracket.incomplete_reason:
            notes.append(
                "Obliquity bracket is INCOMPLETE — " + bracket.incomplete_reason)

        result = Result(
            kernel=self.name,
            naval_limit_fps=out.vlmt_nbl_fps,
            holing_limit_fps=out.vhol_hbl_fps,
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_nbl_of_strike=100.0 * inputs.striking_velocity_fps / out.vlmt_nbl_fps,
            pct_hbl_of_strike=100.0 * inputs.striking_velocity_fps / out.vhol_hbl_fps,
            bracket=bracket,
            intermediates=dict(out.intermediates),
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
        return result, out

    def _refused(self, inputs: ShotInputs, applicability: ApplicabilityNote) -> Result:
        return refused_result(
            self.name, inputs.striking_velocity_fps, applicability,
            citations=[_CITATION_FACEHARD],
            obliquity_breakdown=inputs.obliquity_breakdown,
        )

    def _bracket(
        self, inputs: ShotInputs, central: FacehardOutputs,
    ) -> tuple[ResultBracket, list[str]]:
        """±2.5° obliquity bracket on the dispatched NBL/HBL, and its notes.

        Every other input is the central shot's (VS drives the dispatch lids;
        backing, curvature and nose state change TEFF and the damage state).
        Obliquity below 0° is the same impact mirrored, so the low side is
        clamped at 0. Above FACEHD80's maximum obliquity for this plate the
        program gives no answer; that side is then left out and the bracket
        marked incomplete rather than evaluated at a clamped angle.

        One input is NOT simply carried over: the answer to "Do you wish the
        projectile's SOFT AP cap or HOOD to work?" (FH80MAIN.BAS:536-545),
        which FACEHD80 asks only at 15 < OB <= 20. When a bracket side falls
        in that zone and the shot as entered does not, nobody was asked, so
        that side covers both answers.
        """
        nbl = [central.vlmt_nbl_fps]
        hbl = [central.vhol_hbl_fps]
        missing = ""
        notes: list[str] = []
        asked_centrally = bool(central.intermediates.get("ZOMR_ASKED"))
        for delta in (-OB_BAND_DEG, +OB_BAND_DEG):
            ob = max(0.0, inputs.obliquity_deg + delta)
            try:
                out = self._run(inputs, ob)
            except ValueError as exc:
                missing = f"no FACEHARD value at Ob{delta:+.1f}° (={ob:.1f}°): {exc}"
                continue
            nbl.append(out.vlmt_nbl_fps)
            hbl.append(out.vhol_hbl_fps)
            if out.intermediates.get("ZOMR_ASKED") and not asked_centrally:
                other = replace(
                    inputs, softcap_works_in_zomr=not inputs.softcap_works_in_zomr)
                try:
                    alt = self._run(other, ob)
                except ValueError:
                    continue
                nbl.append(alt.vlmt_nbl_fps)
                hbl.append(alt.vhol_hbl_fps)
                notes.append(_zomr_bracket_note(f"Ob{delta:+.1f}° (={ob:.1f}°)"))
        return ResultBracket(
            nbl_low_fps=min(nbl), nbl_high_fps=max(nbl),
            hbl_low_fps=min(hbl), hbl_high_fps=max(hbl),
            incomplete_reason=missing,
        ), notes

    def bracket_alternatives(
        self, central: Result, perturbed: ShotInputs, result: Result,
    ) -> list[tuple[ShotInputs, str]]:
        """The other answer to the 15-20° soft-cap question, when a bracket
        point brings the question up and the shot as entered did not."""
        if (result.intermediates.get("ZOMR_ASKED")
                and not central.intermediates.get("ZOMR_ASKED")):
            other = replace(
                perturbed, softcap_works_in_zomr=not perturbed.softcap_works_in_zomr)
            return [(other, _zomr_bracket_note(
                f"Ob={perturbed.obliquity_deg:.1f}°"))]
        return []
