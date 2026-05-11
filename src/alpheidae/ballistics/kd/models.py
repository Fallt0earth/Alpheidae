"""Pydantic models for the KD-table exterior-ballistics module.

All units are SI internal (metric: m, m/s, kg, deg). The TrajectoryResult
exposes English-unit accessors as properties for callers that expect them
(the rest of the codebase deals in ft/s and yards).

References:
    Jurens 1984 BAS variable name → model field
    --------------------------------------------
    VO  initial velocity (m/s)        → FiringConditions.muzzle_velocity_mps
    LD  angle of departure (deg)      → FiringConditions.departure_angle_deg
    DS  caliber (mm)                  → Projectile.caliber_mm
    M   projectile mass (kg)          → Projectile.mass_kg
    FF  form factor (dimensionless)   → Projectile.form_factor
    AD  air density factor            → FiringConditions.air_density_factor
    AO  altitude (m)                  → FiringConditions.altitude_m
    PW  density-function selector     → FiringConditions.atmosphere
    RG  range (m)                     → TrajectoryResult.range_m
    SL  impact velocity (m/s)         → TrajectoryResult.impact_velocity_mps
    AL  angle of fall (rad → deg)     → TrajectoryResult.angle_of_fall_deg
    TL  time of flight (s)            → TrajectoryResult.time_of_flight_s
"""

from __future__ import annotations

from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

# ----- Atmosphere selector -----------------------------------------------


class AtmosphereModel(str, Enum):
    """Density-function family per BAS lines 1770 / 1790 / 1810."""

    US_PRE_1945 = "us_pre_1945"  # 10^-(0.000045 * y) — BAS:1770
    BRITISH = "british"          # 0.1^(0.141 * y/3048) — BAS:1790
    ICAO = "icao"                # 4th-order polynomial — BAS:1810


# ----- Drag-function table ----------------------------------------------


class DragTable(BaseModel):
    """A KD drag function — Mach number vs zero-yaw drag coefficient.

    Loaded from `data/drag_tables/<name>.csv` by drag_tables.load_drag_table.
    Linear interpolation between rows (BAS lines 940-970, replicated faithfully).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str  # "KD1", "KD7", "KD8"
    mach: tuple[float, ...]
    cd: tuple[float, ...]
    citation: str

    def cd_at(self, mach_no: float) -> float:
        """Linear interpolation; clamps to endpoints outside table range."""
        m = self.mach
        k = self.cd
        if mach_no <= m[0]:
            return k[0]
        if mach_no >= m[-1]:
            return k[-1]
        # Bracket scan — short tables (~50 rows), so linear scan is fine
        for i in range(1, len(m)):
            if mach_no <= m[i]:
                # BAS:970 — KD = (KK - M[i-1])/(M[i]-M[i-1]) * (K[i]-K[i-1]) + K[i-1]
                frac = (mach_no - m[i - 1]) / (m[i] - m[i - 1])
                return k[i - 1] + frac * (k[i] - k[i - 1])
        return k[-1]


# ----- Projectile geometry / mass / drag identity -----------------------


class Projectile(BaseModel):
    """Projectile shape, mass, and drag-table assignment.

    `form_factor` is dimensionless: 1.0 means drag matches the assigned KD
    table at sea level; FF<1 means streamlined (less drag); FF>1 means
    blunter (more drag). Realistic naval-AP envelope: 0.7-1.3.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    mass_kg: Annotated[float, Field(gt=0, lt=2500)]
    caliber_mm: Annotated[float, Field(gt=0, lt=600)]
    form_factor: Annotated[float, Field(gt=0, le=5.0)]
    drag_table: str  # Reference to a DragTable.name; resolved by caller


# ----- Initial conditions -----------------------------------------------


class FiringConditions(BaseModel):
    """Muzzle velocity, departure angle, and atmospheric inputs."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    muzzle_velocity_mps: Annotated[float, Field(gt=0, lt=3000)]
    departure_angle_deg: Annotated[float, Field(ge=-5.0, le=89.0)]
    altitude_m: float = 0.0
    atmosphere: AtmosphereModel = AtmosphereModel.ICAO
    air_density_factor: Annotated[float, Field(gt=0, le=2.0)] = 1.0


# ----- Trajectory output ------------------------------------------------


class TrajectoryResult(BaseModel):
    """Terminal conditions at impact (y crossing 0).

    All fields stored in SI; English-unit conveniences exposed as
    derived properties so the rest of the codebase (which speaks ft/s
    and yards) doesn't need to convert manually.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # ToF is `ge=0` (not `gt=0`) so the brentq form-factor solver can sample
    # degenerate FF=2.0 evaluations where drag is so severe the projectile
    # impacts at t≈0 — those reports flow back as range≈0, ToF≈0 and the
    # solver treats the error term (range - target_range) as strongly
    # negative, yielding a clean bracket. Same rationale for AoF == 0.
    range_m: Annotated[float, Field(ge=0)]
    impact_velocity_mps: Annotated[float, Field(gt=0)]
    angle_of_fall_deg: Annotated[float, Field(ge=0, le=90)]
    time_of_flight_s: Annotated[float, Field(ge=0)]
    max_ordinate_m: Annotated[float, Field(ge=0)]

    # ---- English-unit conveniences (for the rest of the codebase) ----

    @property
    def range_yd(self) -> float:
        return self.range_m * 1.0936132983377078

    @property
    def vstrike_fps(self) -> float:
        return self.impact_velocity_mps * 3.280839895013123

    @property
    def max_ord_ft(self) -> float:
        return self.max_ordinate_m * 3.280839895013123
