"""Epistemic uncertainty handling.

Two responsibilities:

1. **±2.5% V / ±2.5° Ob bracket** (Okun's recommendation, M79apdoc.php).
   Each kernel's `compute()` already populates `Result.bracket`. This module
   adds a higher-level `compute_with_full_bracket()` that re-runs the kernel
   with both V and Ob perturbations and returns the worst-case envelope.

2. **Unsourced-PQF refusal** (per locked-in requirement). When an armor's
   `pqf_facehard` or `pqf_m79apclc` block has `is_sourced=False`, kernels
   refuse to return a single-value Result. This module's `compute_bounded()`
   resolves the bounded answer by re-running the kernel against the named
   neighbor armors and returning a BoundedResult.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Iterable, Protocol

from alpheidae.calc.kernels import PenetrationKernel, ShotInputs, pqf_apply
from alpheidae.calc.result import (
    Applicability,
    ApplicabilityNote,
    BoundedResult,
    Result,
    ResultBracket,
)
from alpheidae.data.models import Armor, ArmorType, PqfBlock


class _ArmorRegistry(Protocol):
    armors: dict[str, Armor]


# ---------------------------------------------------------------------------
# Full ±2.5% V / ±2.5° Ob envelope
# ---------------------------------------------------------------------------


def compute_with_full_bracket(
    kernel: PenetrationKernel,
    inputs: ShotInputs,
) -> Result | BoundedResult:
    """Run kernel.compute(inputs) and replace its bracket with the worst-case
    envelope across (V±2.5%, Ob±2.5°) perturbations.

    Per Okun M79apdoc.php this represents the minimum reasonable epistemic
    uncertainty for any historical scenario.

    The V band applies to the STRIKING velocity, which no kernel's limit
    velocity depends on directly (FACEHARD's dispatch lids are the one
    indirect dependency). To surface it in the limit-velocity bracket we
    convert it to limit space: VS·(1+ε) ≥ NBL ⟺ VS ≥ NBL/(1+ε), so each
    perturbed limit is divided by the V multiplier before folding into the
    envelope. Without this, the V±2.5% half of the label would be a no-op
    for every kernel.
    """
    central = kernel.compute(inputs)
    if isinstance(central, BoundedResult):
        # Already bounded (unsourced PQF) — leave as-is
        return central

    nbl_lo, nbl_hi = central.naval_limit_fps, central.naval_limit_fps
    hbl_lo, hbl_hi = central.holing_limit_fps, central.holing_limit_fps

    # 4 corners of the (V±2.5%, Ob±2.5°) rectangle
    perturbations = [
        (1.025, +2.5),
        (1.025, -2.5),
        (0.975, +2.5),
        (0.975, -2.5),
    ]
    for v_mult, ob_delta in perturbations:
        new_v = inputs.striking_velocity_fps * v_mult
        new_ob = max(0.0, min(89.9, inputs.obliquity_deg + ob_delta))
        perturbed = replace(inputs,
                             striking_velocity_fps=new_v,
                             obliquity_deg=new_ob)
        try:
            r = kernel.compute(perturbed)
        except (ValueError, NotImplementedError):
            continue
        if not isinstance(r, Result):
            continue
        # Fold V uncertainty into limit space (see docstring): a +2.5% VS
        # corner lowers the effective limit, a -2.5% corner raises it.
        nbl_lo = min(nbl_lo, r.naval_limit_fps / v_mult)
        nbl_hi = max(nbl_hi, r.naval_limit_fps / v_mult)
        hbl_lo = min(hbl_lo, r.holing_limit_fps / v_mult)
        hbl_hi = max(hbl_hi, r.holing_limit_fps / v_mult)

    bracket = ResultBracket(
        nbl_low_fps=nbl_lo, nbl_high_fps=nbl_hi,
        hbl_low_fps=hbl_lo, hbl_high_fps=hbl_hi,
        perturbations=("V±2.5%", "Ob±2.5°"),
    )
    return replace(central, bracket=bracket)


# ---------------------------------------------------------------------------
# Unsourced-PQF refusal with neighbor-bounded result
# ---------------------------------------------------------------------------


def compute_bounded_via_neighbors(
    kernel: PenetrationKernel,
    inputs: ShotInputs,
    registry: _ArmorRegistry,
) -> BoundedResult:
    """For an armor whose PQF is not sourced, return a BoundedResult derived
    from re-running the kernel against the closest-documented neighbor armors.

    The armor record's `pqf_facehard.pqf_neighbors` (or `pqf_m79apclc.pqf_neighbors`)
    must list one or more anchor armors with `relationship: upper|lower`.
    The kernel is run once per neighbor with the neighbor armor substituted in,
    producing the bracket bounds.
    """
    armor = inputs.armor
    pqf_block = _select_pqf_block_for_kernel(armor, kernel)
    if pqf_block is None or pqf_block.is_sourced:
        raise ValueError(
            f"compute_bounded_via_neighbors called on armor {armor.id!r} "
            "whose PQF is sourced — use kernel.compute() directly"
        )
    if not pqf_block.pqf_neighbors:
        return BoundedResult(
            kernel=kernel.name,
            nbl_low_fps=float("nan"),
            nbl_high_fps=float("nan"),
            hbl_low_fps=float("nan"),
            hbl_high_fps=float("nan"),
            striking_velocity_fps=inputs.striking_velocity_fps,
            reason=(
                f"Armor {armor.id!r} has unsourced PQF and no neighbor anchors. "
                "Cannot compute bounds. Refusing single-value estimate per Okun §7.5."
            ),
            applicability=ApplicabilityNote(Applicability.WARN, "no neighbor anchors"),
            obliquity_breakdown=inputs.obliquity_breakdown,
            notes=["unsourced-PQF: no neighbor armors available for bounds resolution"],
        )

    nbl_values: list[float] = []
    hbl_values: list[float] = []
    neighbors_used: list[str] = []
    for nb in pqf_block.pqf_neighbors:
        if nb.id not in registry.armors:
            continue
        neighbor = registry.armors[nb.id]
        sub_inputs = replace(inputs, armor=neighbor)
        try:
            r = kernel.compute(sub_inputs)
        except (ValueError, NotImplementedError):
            continue
        if isinstance(r, BoundedResult):
            # Neighbor itself is bounded — skip rather than chain
            continue
        nbl_values.append(r.naval_limit_fps)
        hbl_values.append(r.holing_limit_fps)
        neighbors_used.append(nb.id)

    if not nbl_values:
        return BoundedResult(
            kernel=kernel.name,
            nbl_low_fps=float("nan"),
            nbl_high_fps=float("nan"),
            hbl_low_fps=float("nan"),
            hbl_high_fps=float("nan"),
            striking_velocity_fps=inputs.striking_velocity_fps,
            reason=(
                f"Armor {armor.id!r}: kernel failed on all neighbor armors "
                f"({[nb.id for nb in pqf_block.pqf_neighbors]}). No bounds computable."
            ),
            applicability=ApplicabilityNote(Applicability.WARN, "neighbors all refused"),
            obliquity_breakdown=inputs.obliquity_breakdown,
            notes=["unsourced-PQF: neighbor calculations all refused"],
        )

    return BoundedResult(
        kernel=kernel.name,
        nbl_low_fps=min(nbl_values),
        nbl_high_fps=max(nbl_values),
        hbl_low_fps=min(hbl_values),
        hbl_high_fps=max(hbl_values),
        striking_velocity_fps=inputs.striking_velocity_fps,
        reason=(
            f"Armor {armor.id!r}: PQF undocumented in the historical record "
            f"(per Okun §7.5). Bounds derived from kernel runs against "
            f"documented neighbors: {neighbors_used}."
        ),
        applicability=ApplicabilityNote(Applicability.WARN, "unsourced PQF — bounded only"),
        obliquity_breakdown=inputs.obliquity_breakdown,
        notes=[
            f"unsourced-PQF resolution via {len(neighbors_used)} neighbor(s): "
            + ", ".join(neighbors_used),
            "Per Okun §7.5/§7.6 — no central single-value estimate offered.",
        ],
    )


def _select_pqf_block_for_kernel(armor: Armor, kernel: PenetrationKernel) -> PqfBlock | None:
    """Pick the right PQF block (face-hard vs M79APCLC) based on kernel name and armor type."""
    if kernel.name == "facehard" or armor.type is ArmorType.FACE_HARDENED:
        return armor.pqf_facehard
    return armor.pqf_m79apclc
