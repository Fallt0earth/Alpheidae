"""Epistemic uncertainty handling.

Three responsibilities:

1. **±2.5% V / ±2.5° Ob bracket**, after Okun's advice for an actual analysis
   (NavWeaps, apShellVsArmor.php): "adjust the striking velocity up and down
   from the actual one by 2.5% and also the impact obliquity up and down by
   2.5% (0 degrees minimum ...)", and take a result as solid only if ALL the
   adjusted combinations give it. He writes per cent for the obliquity too;
   this module varies it by 2.5 DEGREES, the wider reading and the project's
   choice (owner's decision, `Docs/v2.1-CHECKPOINT.md`).
   Each kernel's `compute()` populates `Result.bracket` with its own ±2.5°
   obliquity band. `compute_with_full_bracket()` re-runs the kernel at the
   eight points around the shot - V and Ob each at -, 0 and + - and returns
   the envelope.

2. **Unsourced-PQF refusal**. When an armor's plate quality is undocumented
   (`is_sourced: false`), every kernel refuses a single-value answer.
   `compute_bounded_via_neighbors()` re-runs the kernel with the plate
   quality of the documented neighbor armors the record names and returns a
   `BoundedResult` — an upper and/or lower bound, never a central value.

3. **One entry point.** `compute_shot()` picks between the two, so the
   calculation tab, the range chart and the bearing sweep treat an
   undocumented armor identically.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Protocol

from alpheidae.calc.kernels import PenetrationKernel, ShotInputs, unsourced_pqf_reason
from alpheidae.calc.result import (
    Applicability,
    ApplicabilityNote,
    BoundedResult,
    Result,
    ResultBracket,
    refused_result,
)
from alpheidae.data.models import Armor, ArmorType, PqfBlock, PqfNeighborRelationship


class _ArmorRegistry(Protocol):
    armors: dict[str, Armor]


_NAN = float("nan")

# The band (see the module docstring for Okun's sentence and the project's reading of it).
V_BAND_FRACTION = 0.025
OB_BAND_DEG = 2.5


# ---------------------------------------------------------------------------
# Single entry point
# ---------------------------------------------------------------------------


def compute_shot(
    kernel: PenetrationKernel,
    inputs: ShotInputs,
    registry: _ArmorRegistry | None = None,
    *,
    full_bracket: bool = True,
) -> Result | BoundedResult:
    """Compute one shot the way every view should.

    Documented armor → the kernel's result (with the full V/Ob bracket unless
    `full_bracket` is False, which the sweeps use for speed). Armor with
    undocumented plate quality → neighbor-derived bounds, or a refusal frame
    when no registry is available to resolve the neighbors.
    """
    if unsourced_pqf_reason(inputs.armor) is None:
        if full_bracket:
            return compute_with_full_bracket(kernel, inputs)
        return _compute_or_refuse(kernel, inputs)
    if registry is None:
        return _compute_or_refuse(kernel, inputs)  # the kernel's own refusal frame
    return compute_bounded_via_neighbors(kernel, inputs, registry)


def _compute_or_refuse(kernel: PenetrationKernel, inputs: ShotInputs):
    """kernel.compute, with the views' guarantee that nothing is raised.

    Kernels return refusal frames themselves; this is the backstop for an
    input no kernel anticipated (an infinite diameter, say), so that a chart
    or sweep gets a refused point with the reason instead of an exception.
    """
    try:
        return kernel.compute(inputs)
    except (ValueError, ArithmeticError, LookupError, TypeError, NotImplementedError) as exc:
        return refused_result(
            kernel.name, inputs.striking_velocity_fps,
            ApplicabilityNote(
                Applicability.REFUSE,
                f"{kernel.name} cannot take these inputs "
                f"({type(exc).__name__}: {exc})",
            ),
            obliquity_breakdown=inputs.obliquity_breakdown,
        )


# ---------------------------------------------------------------------------
# Full ±2.5% V / ±2.5° Ob envelope
# ---------------------------------------------------------------------------


def compute_with_full_bracket(
    kernel: PenetrationKernel,
    inputs: ShotInputs,
) -> Result | BoundedResult:
    """Run kernel.compute(inputs) and replace its bracket with the envelope
    over the eight points around the shot: V at -2.5 %, 0 and +2.5 % with Ob
    at -2.5°, 0 and +2.5° (the shot itself is the ninth).

    After Okun (apShellVsArmor.php) this represents the minimum reasonable epistemic
    uncertainty for any historical scenario. All eight are needed: the four
    corners alone leave out the pure velocity band about the central value
    whenever one obliquity side cannot be computed, and FACEHARD's limits
    can depend on the striking velocity itself.

    The V band applies to the STRIKING velocity, which no kernel's limit
    velocity depends on directly (FACEHARD's dispatch lids are the one
    indirect dependency). To surface it in the limit-velocity bracket it is
    converted to limit space: VS·(1+ε) ≥ NBL ⟺ VS ≥ NBL/(1+ε), so each
    perturbed limit is divided by the V multiplier before folding into the
    envelope.

    Obliquity below 0° is the same impact mirrored, so the low corner is
    clamped at 0°. A corner the kernel refuses (for example Ob+2.5° beyond
    the kernel's range) cannot be folded in; the bracket is then marked
    incomplete instead of silently shrinking to the side that did compute.
    """
    central = _compute_or_refuse(kernel, inputs)
    if not isinstance(central, Result) or central.is_refused:
        return central

    nbl = [central.naval_limit_fps]
    hbl = [central.holing_limit_fps]
    missing: list[str] = []
    extra_notes: list[str] = []

    for v_sign in (+1.0, 0.0, -1.0):
        v_mult = 1.0 + v_sign * V_BAND_FRACTION
        for ob_delta in (+OB_BAND_DEG, 0.0, -OB_BAND_DEG):
            if v_sign == 0.0 and ob_delta == 0.0:
                continue                        # the shot itself
            new_ob = max(0.0, inputs.obliquity_deg + ob_delta)
            perturbed = replace(
                inputs,
                striking_velocity_fps=inputs.striking_velocity_fps * v_mult,
                obliquity_deg=new_ob,
            )
            label = (
                f"V{v_sign * V_BAND_FRACTION:+.1%}, "
                f"Ob{ob_delta:+.1f}° (={new_ob:.1f}°)"
            )
            r = _compute_or_refuse(kernel, perturbed)
            if not isinstance(r, Result) or r.is_refused:
                reason = r.applicability.message if isinstance(r, Result) else "bounded"
                entry = f"{label}: {reason}"
                if entry not in missing:
                    missing.append(entry)
                continue
            # Fold V uncertainty into limit space (see docstring): a +2.5% VS
            # point lowers the effective limit, a -2.5% point raises it.
            nbl.append(r.naval_limit_fps / v_mult)
            hbl.append(r.holing_limit_fps / v_mult)
            # A question the kernel did not have to put for the shot as
            # entered (FACEHARD's 15-20° soft-cap answer): span every answer.
            for other, note in kernel.bracket_alternatives(central, perturbed, r):
                alt = _compute_or_refuse(kernel, other)
                if isinstance(alt, Result) and not alt.is_refused:
                    nbl.append(alt.naval_limit_fps / v_mult)
                    hbl.append(alt.holing_limit_fps / v_mult)
                    if note not in extra_notes:
                        extra_notes.append(note)

    bracket = ResultBracket(
        nbl_low_fps=_finite_min(nbl), nbl_high_fps=_finite_max(nbl),
        hbl_low_fps=_finite_min(hbl), hbl_high_fps=_finite_max(hbl),
        perturbations=("V±2.5%", "Ob±2.5°"),
        incomplete_reason="; ".join(missing),
    )
    # The kernel's own bracket notes describe its Ob-only band, which this
    # envelope replaces; the alternatives found here say the same per point.
    notes = [n for n in central.notes if not n.startswith("Uncertainty bracket: ")]
    notes.extend(extra_notes)
    if missing:
        notes.append(
            "Uncertainty bracket is INCOMPLETE — the kernel gave no value at: "
            + "; ".join(missing)
        )
    return replace(central, bracket=bracket, notes=notes)


def _finite_min(values: list[float]) -> float:
    finite = [v for v in values if math.isfinite(v)]
    return min(finite) if finite else _NAN


def _finite_max(values: list[float]) -> float:
    finite = [v for v in values if math.isfinite(v)]
    return max(finite) if finite else _NAN


# ---------------------------------------------------------------------------
# Unsourced-PQF refusal with neighbor-bounded result
# ---------------------------------------------------------------------------


def unsourced_block(armor: Armor) -> PqfBlock | None:
    """The armor's undocumented PQF block (the one listing neighbors), if any.

    Prefers the block that matches the armor's type; an armor may carry the
    other block as well.
    """
    primary, secondary = (
        (armor.pqf_facehard, armor.pqf_m79apclc)
        if armor.type is ArmorType.FACE_HARDENED
        else (armor.pqf_m79apclc, armor.pqf_facehard)
    )
    for block in (primary, secondary):
        if block is not None and not block.is_sourced:
            return block
    return None


def compute_bounded_via_neighbors(
    kernel: PenetrationKernel,
    inputs: ShotInputs,
    registry: _ArmorRegistry,
) -> BoundedResult:
    """Bounds for an armor whose plate quality is undocumented (reference
    document §7.5, on the armors for which Okun gives no quality).

    The armor record names documented neighbors, each marked `upper` (this
    armor is no better than that one) or `lower` (no worse). The kernel is
    re-run once per neighbor through `kernel.with_neighbor_quality`:

    - the HIGH bound is the largest limit velocity among the `upper`
      neighbors, the LOW bound the smallest among the `lower` ones. With
      several anchors of one kind the WIDEST envelope is kept on purpose: an
      anchor is a judgment about where the bound lies, not a proven bound,
      so two of them are two estimates of one bound and the cautious reading
      is the looser. (Reading them as simultaneous bounds would give the
      tighter one.)
    - a side with no usable anchor stays undefined (NaN) — one neighbor gives
      a one-sided bound, never a zero-width "range";
    - neighbors the kernel refuses are left out and named in the notes.

    Never raises for a refusable situation: wrong armor type for the kernel,
    a kernel with no plate-quality input, missing neighbors — each comes back
    as a BoundedResult with NaN bounds and the reason.
    """
    armor = inputs.armor
    block = unsourced_block(armor)
    if block is None:
        raise ValueError(
            f"compute_bounded_via_neighbors called on armor {armor.id!r} "
            "whose PQF is sourced — use kernel.compute() directly"
        )

    upper: list[tuple[str, float, float]] = []
    lower: list[tuple[str, float, float]] = []
    skipped: list[str] = []
    for nb in block.pqf_neighbors or []:
        neighbor = registry.armors.get(nb.id)
        if neighbor is None:
            skipped.append(f"{nb.id}: not in the armor registry")
            continue
        if unsourced_pqf_reason(neighbor) is not None:
            skipped.append(f"{nb.id}: itself undocumented")
            continue
        target = kernel.with_neighbor_quality(inputs, neighbor)
        if isinstance(target, str):
            skipped.append(f"{nb.id}: {target}")
            continue
        sub_kernel, sub_inputs = target
        r = _compute_or_refuse(sub_kernel, sub_inputs)
        if not isinstance(r, Result) or r.is_refused:
            reason = r.applicability.message if isinstance(r, Result) else "bounded"
            skipped.append(f"{nb.id}: {reason}")
            continue
        entry = (nb.id, r.naval_limit_fps, r.holing_limit_fps)
        (upper if nb.relationship is PqfNeighborRelationship.UPPER else lower).append(entry)

    notes: list[str] = []
    if skipped:
        notes.append("Neighbors not used — " + "; ".join(skipped))

    if not upper and not lower:
        return BoundedResult(
            kernel=kernel.name,
            nbl_low_fps=_NAN, nbl_high_fps=_NAN,
            hbl_low_fps=_NAN, hbl_high_fps=_NAN,
            striking_velocity_fps=inputs.striking_velocity_fps,
            reason=(
                f"Armor {armor.id!r}: plate quality is undocumented (reference §7.5) "
                "and no bound could be computed"
                + (" — " + "; ".join(skipped) if skipped else " — no neighbor armors listed")
                + ". No single-value estimate is offered."
            ),
            applicability=ApplicabilityNote(Applicability.REFUSE, "no usable neighbor"),
            obliquity_breakdown=inputs.obliquity_breakdown,
            notes=[*notes, "unsourced-PQF: no usable neighbor armor for bounds"],
            models_holing_limit=kernel.models_holing_limit,
        )

    nbl_high = max((e[1] for e in upper), default=_NAN)
    nbl_low = min((e[1] for e in lower), default=_NAN)
    hbl_high = _finite_max([e[2] for e in upper])
    hbl_low = _finite_min([e[2] for e in lower])
    if math.isfinite(nbl_low) and math.isfinite(nbl_high) and nbl_low > nbl_high:
        notes.append(
            "The neighbor ordering is reversed for this shot (the 'lower' "
            "anchor needs more velocity than the 'upper' one); the span "
            "between them is shown."
        )
        nbl_low, nbl_high = nbl_high, nbl_low
    if math.isfinite(hbl_low) and math.isfinite(hbl_high) and hbl_low > hbl_high:
        notes.append(
            "The neighbor ordering is reversed for the HOLING limit of this "
            "shot (the 'lower' anchor needs more velocity to hole than the "
            "'upper' one); the span between them is shown."
        )
        hbl_low, hbl_high = hbl_high, hbl_low

    upper_ids = [e[0] for e in upper]
    lower_ids = [e[0] for e in lower]
    sides = []
    sides.append(
        f"upper bound from {upper_ids}" if upper_ids
        else "no upper anchor documented (no upper bound)"
    )
    sides.append(
        f"lower bound from {lower_ids}" if lower_ids
        else "no lower anchor documented (no lower bound)"
    )
    notes.append(
        "unsourced-PQF resolution: " + "; ".join(sides)
    )
    notes.append("Reference document §7.5/§7.6 — no central single-value estimate offered.")

    return BoundedResult(
        kernel=kernel.name,
        nbl_low_fps=nbl_low,
        nbl_high_fps=nbl_high,
        hbl_low_fps=hbl_low,
        hbl_high_fps=hbl_high,
        striking_velocity_fps=inputs.striking_velocity_fps,
        reason=(
            f"Armor {armor.id!r}: PQF undocumented in the historical record "
            f"(reference document §7.5). {sides[0][0].upper()}{sides[0][1:]}; {sides[1]}."
        ),
        applicability=ApplicabilityNote(Applicability.WARN, "unsourced PQF — bounded only"),
        obliquity_breakdown=inputs.obliquity_breakdown,
        notes=notes,
        models_holing_limit=kernel.models_holing_limit,
    )
