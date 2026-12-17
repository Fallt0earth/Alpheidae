"""Result types returned by penetration kernels.

Distinct types for the documented case (`Result`) and the unsourced-PQF case
(`BoundedResult`, where no central value can be reported: reference document §7.5/§7.6).
The GUI dispatches on isinstance().
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

from alpheidae.citations import Citation
from alpheidae.geometry.compound_angle import ObliquityBreakdown


class Applicability(str, Enum):
    """Whether the kernel is appropriate for the input combination."""

    OK = "ok"
    WARN = "warn"
    REFUSE = "refuse"


def _round_half_up(x: float) -> int:
    """BASIC's INT(X + .5)."""
    return math.floor(x + 0.5)


def round_half_up(x: float) -> int:
    """A velocity as Okun's programs print it: INT(X + .5), an exact half
    going UP (Python's own rounding sends it to the even neighbour). Views
    use this for every whole-ft/sec figure they show."""
    return _round_half_up(x)


def _reaches(striking_velocity_fps: float, limit_fps: float) -> bool:
    """VS >= limit, both taken to the whole foot/second. False when either
    is not a finite number (a refusal, or a limit the kernel does not model)."""
    if not (math.isfinite(striking_velocity_fps) and math.isfinite(limit_fps)):
        return False
    return _round_half_up(striking_velocity_fps) >= _round_half_up(limit_fps)


@dataclass(frozen=True, slots=True)
class ApplicabilityNote:
    level: Applicability
    message: str


@dataclass(frozen=True, slots=True)
class ResultBracket:
    """Epistemic uncertainty bracket on NBL/HBL, after Okun (NavWeaps,
    apShellVsArmor.php; see `calc/uncertainty.py`).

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
    # Non-empty when a perturbed run was refused by the kernel (for example
    # Ob+2.5° beyond its range): the bracket then covers only the corners
    # that did compute and must be shown as incomplete.
    incomplete_reason: str = ""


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
        """Striking velocity reaches the limit, both taken to the whole
        foot/second the way Okun's programs compare them (M79apclc.bas:69-71,
        134: `IF (VSRNDED < NAVYBLM79RNDED)`; FACEHARD rounds every limit it
        prints and takes VS as a whole number). False for a refusal."""
        return _reaches(self.striking_velocity_fps, self.naval_limit_fps)

    @property
    def penetrates_hbl(self) -> bool:
        """False when the kernel does not model a holing limit (NaN)."""
        return _reaches(self.striking_velocity_fps, self.holing_limit_fps)

    @property
    def models_holing_limit(self) -> bool:
        """Only FACEHARD computes a holing limit; the other formulas return
        NaN rather than a made-up fraction of the NBL."""
        return not math.isnan(self.holing_limit_fps)

    @property
    def is_refused(self) -> bool:
        return (
            self.applicability.level is Applicability.REFUSE
            or math.isnan(self.naval_limit_fps)
        )


@dataclass(frozen=True, slots=True)
class BoundedResult:
    """Returned in place of `Result` when the armor PQF is unsourced (reference document §7.5).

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
    # Whether the kernel that produced these bounds has a holing limit at all
    # (only FACEHARD): distinguishes "no bound on this side" from "this
    # formula has no holing limit".
    models_holing_limit: bool = False

    @property
    def central_estimate(self) -> None:
        """Refused by design — caller must consume bounds."""
        return None

    @property
    def has_any_bound(self) -> bool:
        return math.isfinite(self.nbl_low_fps) or math.isfinite(self.nbl_high_fps)


_NAN = float("nan")


def refused_result(
    kernel: str,
    striking_velocity_fps: float,
    applicability: ApplicabilityNote,
    *,
    citations: list[Citation] | None = None,
    obliquity_breakdown: ObliquityBreakdown | None = None,
) -> Result:
    """A Result frame carrying no numbers — every limit is NaN — plus the
    reason. Kernels return this instead of raising so the GUI, the sweeps and
    the uncertainty builders all see one refusal shape."""
    return Result(
        kernel=kernel,
        naval_limit_fps=_NAN,
        holing_limit_fps=_NAN,
        striking_velocity_fps=striking_velocity_fps,
        pct_nbl_of_strike=_NAN,
        pct_hbl_of_strike=_NAN,
        bracket=ResultBracket(_NAN, _NAN, _NAN, _NAN),
        formula_used="(refused)",
        citations=list(citations or []),
        applicability=applicability,
        obliquity_breakdown=obliquity_breakdown,
        notes=[applicability.message],
    )


# Obliquity at/above which no pointed projectile strikes the plate face at all
# as far as the single-formula kernels are concerned (cos Ob → 0).
MAX_STRIKABLE_OBLIQUITY_DEG = 90.0 - 1e-6
