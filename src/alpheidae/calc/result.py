"""Result types returned by penetration kernels.

Distinct types for the documented case (`Result`) and the unsourced-PQF case
(`BoundedResult`, where no central value can be reported per Okun §7.5/§7.6).
The GUI dispatches on isinstance().
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from alpheidae.citations import Citation
from alpheidae.geometry.compound_angle import ObliquityBreakdown


class Applicability(str, Enum):
    """Whether the kernel is appropriate for the input combination."""

    OK = "ok"
    WARN = "warn"
    REFUSE = "refuse"


@dataclass(frozen=True, slots=True)
class ApplicabilityNote:
    level: Applicability
    message: str


@dataclass(frozen=True, slots=True)
class ResultBracket:
    """Epistemic uncertainty bracket on NBL/HBL per Okun M79apdoc.php.

    IMPORTANT: as populated by individual kernels' default `compute()`, the
    bracket reflects ONLY ±2.5° obliquity perturbation — NOT the full ±2.5%V
    envelope. To get the full ±V±Ob envelope (Okun's recommended minimum
    epistemic uncertainty for any historical scenario), call
    `alpheidae.calc.uncertainty.compute_with_full_bracket(kernel, inputs)`
    instead of kernel.compute() directly.

    The `perturbations` tuple is set to the ACTUAL perturbations applied:
    `("Ob±2.5°",)` for kernel-default brackets, and `("V±2.5%", "Ob±2.5°")`
    only after `compute_with_full_bracket()` has widened the envelope.
    """

    nbl_low_fps: float
    nbl_high_fps: float
    hbl_low_fps: float
    hbl_high_fps: float
    perturbations: tuple[str, ...] = ("Ob±2.5°",)


@dataclass(frozen=True, slots=True)
class Result:
    """Canonical penetration calculation output (sourced inputs path)."""

    kernel: str
    naval_limit_fps: float  # NBL: full-body penetration through plate back
    holing_limit_fps: float  # HBL: projectile makes a hole
    striking_velocity_fps: float
    pct_nbl_of_strike: float  # 100 * V_strike / NBL
    pct_hbl_of_strike: float
    bracket: ResultBracket
    intermediates: dict[str, float] = field(default_factory=dict)
    formula_used: str = ""
    citations: list[Citation] = field(default_factory=list)
    applicability: ApplicabilityNote = field(
        default_factory=lambda: ApplicabilityNote(Applicability.OK, "")
    )
    obliquity_strategy: str | None = None
    obliquity_breakdown: ObliquityBreakdown | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def penetrates_nbl(self) -> bool:
        return self.striking_velocity_fps >= self.naval_limit_fps

    @property
    def penetrates_hbl(self) -> bool:
        return self.striking_velocity_fps >= self.holing_limit_fps


@dataclass(frozen=True, slots=True)
class BoundedResult:
    """Returned in place of `Result` when the armor PQF is unsourced (Okun §7.5).

    No single central value is reported. Instead, low/high bounds are produced by
    re-running the calculation with the closest documented neighbor PQFs.
    """

    kernel: str
    nbl_low_fps: float
    nbl_high_fps: float
    hbl_low_fps: float
    hbl_high_fps: float
    striking_velocity_fps: float
    reason: str  # "unsourced PQF" plus armor id and neighbor anchors
    formula_used: str = ""
    citations: list[Citation] = field(default_factory=list)
    applicability: ApplicabilityNote = field(
        default_factory=lambda: ApplicabilityNote(Applicability.WARN, "")
    )
    obliquity_strategy: str | None = None
    obliquity_breakdown: ObliquityBreakdown | None = None
    notes: list[str] = field(default_factory=list)
    intermediates: dict[str, float] = field(default_factory=dict)

    @property
    def central_estimate(self) -> None:
        """Refused by design — caller must consume bounds."""
        return None
