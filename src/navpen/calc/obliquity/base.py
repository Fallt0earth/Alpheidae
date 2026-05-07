"""ObliquityModel ABC: pluggable obliquity strategy for FACEHARD.

Per the plan, FACEHARD's obliquity multiplier is the single most impactful
piece of pluggable physics — we keep an ABC so we can swap between the
faithful FH80 table model (default) and an analytical cos^n approximation
(sanity-check) without touching the kernel.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ObliquityMultiplier:
    """Output of ObliquityModel.multiplier — both unshattered and shattered."""

    mo: float           # Unshattered projectile obliquity multiplier (FH80 'MO')
    mshat: float        # Shattered projectile multiplier (FH80 'MSHAT')
    audit: list[str] = field(default_factory=list)


class ObliquityModel(ABC):
    """Strategy interface."""

    name: str

    @abstractmethod
    def multiplier(
        self,
        ob_deg: float,
        plate_thickness_caliber: float,
        thin_threshold_caliber: float,
        truthin_caliber: float,
    ) -> ObliquityMultiplier:
        """Compute obliquity multipliers MO and MSHAT for the given inputs."""
        ...
