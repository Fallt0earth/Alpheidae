"""Models for the KD-table exterior-ballistics module.

Source of record: Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS
(W. J. Jurens, "Exterior Ballistics with MICROCOMPUTERS", Warship
International No. 1, 1984; listing printed on pp. 69-71). It is Applesoft
BASIC. "BAS:nnn" below is a BASIC line number in that file.

All units are SI internal (m, m/s, kg, deg). TrajectoryResult exposes
English-unit accessors as properties for callers that speak ft/s and yards.

    BAS variable                        model field
    ----------------------------------------------------------------------
    VO   initial velocity (m/s)         FiringConditions.muzzle_velocity_mps
    LD   angle of departure (deg)       FiringConditions.departure_angle_deg
    DS   caliber (mm)                   Projectile.caliber_mm
    M    projectile mass (kg)           Projectile.mass_kg
    FF   form factor                    Projectile.form_factor
    AD   air density factor             FiringConditions.air_density_factor
    AO   altitude (m)                   FiringConditions.altitude_m
    PW   density-function selector      FiringConditions.atmosphere
    M()  Mach array, DIM 50             DragTable.mach
    K()  KD array, DIM 50               DragTable.cd
    RL   range at altitude 0 (m)        TrajectoryResult.range_m
    SL   velocity at altitude 0 (m/s)   TrajectoryResult.impact_velocity_mps
    AL   angle at altitude 0 (rad)      TrajectoryResult.angle_of_fall_deg
    TL   time at altitude 0 (s)         TrajectoryResult.time_of_flight_s

Differences from what the listing prints (BAS:1980-2020), all deliberate:
the listing prints INT(RL), the velocity rounded to 0.1 m/s, AL*RD as a
NEGATIVE angle and the time rounded to 0.01 s; the port returns the
unrounded values and the angle of fall as a positive angle below the
horizontal. The listing prints no maximum ordinate (only the HEIGHT column
of its step table); TrajectoryResult.max_ordinate_m is a port addition.
"""

from __future__ import annotations

import math
from enum import Enum
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

# BAS:130  DIM M(50): DIM K(50)  -> array slots 0..50, every slot 0 until assigned.
BAS_DIM = 50


class KdOutOfRange(ValueError):
    """The KD model cannot answer this request.

    One typed refusal for everything the 1984 program would either stop on
    or cannot represent: a Mach number above the drag table (the listing
    stops with ?BAD SUBSCRIPT ERROR), a non-positive mass / caliber /
    velocity (the listing stops with ?DIVISION BY ZERO ERROR), a shot fired
    from ground level at zero or negative elevation, a target range that no
    elevation in the solver bracket reaches, and so on. The message says
    which. Callers that offer a fallback (the GUI, the chart sweep, the
    fitting tools) catch this one type.

    `alpheidae.ballistics.kd.form_factor.FormFactorOutOfRange` is the same
    class under its original name.
    """


# ----- Atmosphere selector -----------------------------------------------


class AtmosphereModel(str, Enum):
    """Density-function family per BAS:1770 / 1790 / 1810."""

    US_PRE_1945 = "us_pre_1945"  # 10^-(0.000045 * y) -- BAS:1770
    BRITISH = "british"          # 0.1^(0.141 * y/3048) -- BAS:1790
    ICAO = "icao"                # 4th-order polynomial -- BAS:1810


# ----- Drag-function table ----------------------------------------------


class DragTable(BaseModel):
    """A KD drag function held the way the 1984 listing holds it.

    `mach` and `cd` ARE the listing's M() and K() arrays: 51 slots each
    (BAS:130 `DIM M(50): DIM K(50)`), slot n at index n, and 0.0 in every
    slot the listing does not assign - Applesoft zero-initialises arrays.
    Shorter inputs are padded with 0.0 to 51 slots, which is exactly what
    DIM does. (`cd` is the listing's KD, the Ingalls-style coefficient in
    retardation = KD * rho * d^2 * v^2 / m; the field keeps its old name.)

    KD8 (data/drag_tables/kd8.csv) is the listing's own table, BAS:140-200,
    including the four slots the listing leaves unassigned between Mach 2.5
    and 2.75 - see `cd_at`. KD1 and KD7 are article tables (p. 68) that are
    not in the listing; they are held and looked up the same way, as if
    typed into lines 140-200 in place of KD8.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str  # "KD1", "KD7", "KD8"
    mach: tuple[float, ...]  # BAS M(0..50)
    cd: tuple[float, ...]    # BAS K(0..50)
    citation: str

    @model_validator(mode="before")
    @classmethod
    def _dimension_like_the_listing(cls, data: Any) -> Any:
        """Pad M()/K() to DIM 50 (51 slots) with zeros - BAS:130."""
        if not isinstance(data, dict) or "mach" not in data or "cd" not in data:
            return data
        mach = tuple(data["mach"])
        cd = tuple(data["cd"])
        if len(mach) != len(cd):
            raise ValueError(
                f"M() has {len(mach)} slots but K() has {len(cd)}; they are paired"
            )
        if len(mach) > BAS_DIM + 1:
            raise ValueError(
                f"{len(mach)} slots given; the listing DIMs M({BAS_DIM})/K({BAS_DIM}) "
                f"(BAS:130) and its search loop is FOR X = 1 TO {BAS_DIM} (BAS:940), "
                f"so at most {BAS_DIM + 1} slots exist"
            )
        pad = (0.0,) * (BAS_DIM + 1 - len(mach))
        return {**data, "mach": mach + pad, "cd": cd + pad}

    @model_validator(mode="after")
    def _slots_are_consistent(self) -> DragTable:
        """Reject arrays the lookup cannot run on, and accidental holes.

        A slot is ASSIGNED when its KD is non-zero and UNASSIGNED when both
        numbers are 0 (the Applesoft default). Anything else is a typo.
        """
        M, K = self.mach, self.cd
        for n in range(BAS_DIM + 1):
            if not (math.isfinite(M[n]) and math.isfinite(K[n])):
                raise ValueError(f"slot {n}: non-finite value ({M[n]}, {K[n]})")
            if M[n] < 0 or K[n] < 0:
                raise ValueError(f"slot {n}: negative value ({M[n]}, {K[n]})")
            if K[n] == 0 and M[n] != 0:
                raise ValueError(
                    f"slot {n}: Mach {M[n]} with KD 0 - an unassigned slot is 0,0"
                )
        if K[0] == 0 or K[1] == 0:
            raise ValueError("slots 0 and 1 must both be assigned (BAS:970 at X = 1)")
        last = None
        for n in range(BAS_DIM + 1):
            if K[n] == 0:
                continue
            if last is not None and M[n] <= M[last]:
                raise ValueError(
                    f"Mach not increasing: slot {last} = {M[last]}, slot {n} = {M[n]}"
                )
            last = n
        return self

    # -- what the arrays contain ------------------------------------------

    @property
    def assigned_slots(self) -> tuple[int, ...]:
        """Slot numbers the table assigns (non-zero KD)."""
        return tuple(n for n in range(BAS_DIM + 1) if self.cd[n] != 0)

    @property
    def unassigned_gap_slots(self) -> tuple[int, ...]:
        """Unassigned slots that lie BELOW the last assigned one.

        (37, 38, 39, 40) for KD8 - the hole in BAS:190-200. Empty for a table
        with no hole. Trailing unassigned slots are not gaps: they are the
        unused end of the DIM.
        """
        assigned = self.assigned_slots
        return tuple(n for n in range(assigned[-1]) if self.cd[n] == 0)

    @property
    def mach_max(self) -> float:
        """Largest Mach number the BAS:940-960 search loop accepts."""
        return max(self.mach[1:])

    # -- the lookup ---------------------------------------------------------

    def cd_at(self, mach_no: float) -> float:
        """KD at a Mach number. Port of Ballistics_Jurens_1984_Original.BAS:940-970.

            940 FOR X = 1 TO 50
            950 IF KK = < M(X) THEN GOTO 970
            960 NEXT X
            970 KD = (KK - M(X - 1)) / (M(X) - M(X-1)) * (K(X) - K(X-1)) + K(X-1)

        (repeated verbatim at BAS:1200-1230 and BAS:1430-1460). Transcribed
        statement for statement, with the listing's variable names, so the
        consequences below are the listing's and not choices made here:

        * Exactly on an anchor the `=<` picks the segment that ENDS there.
        * At or below M(1) the loop stops at X = 1, so anything below M(0) is
          linearly EXTRAPOLATED along the first segment - there is no clamp.
          KD8 and KD7 start with two equal KDs, so they stay flat; KD1 does
          not (0.0795 at Mach 0.5 falls to 0.0740 at Mach 0.3).
        * KD8, 2.5 < Mach <= 2.75: the listing never assigns slots 37-40
          (BAS:190 ends at M(36) = 2.5, BAS:200 starts at M(41) = 2.75), so
          they hold 0. `KK <= 0` is never true, the loop passes X = 37..40 and
          stops at X = 41, and line 970 interpolates between slot 40 (0, 0)
          and slot 41 (2.75, 0.104): KD = 0.104 * KK / 2.75. That is 0.0946
          just above Mach 2.5 (a step down from 0.111) and 0.104 at Mach 2.75.
          The article's table (p. 67) prints .109/.108/.106/.105 at Mach
          2.55-2.70; the listing does not load them and neither do we.
        * Above the last assigned Mach no slot satisfies line 950; FOR leaves
          X = 51 and line 970 stops with ?BAD SUBSCRIPT ERROR on M(51). The
          port raises KdOutOfRange instead of inventing a value.
        """
        KK = mach_no
        M = self.mach
        K = self.cd
        X = 1
        while X <= BAS_DIM:                 # 940 FOR X = 1 TO 50
            # 950 IF KK = < M(X) THEN GOTO 970   (operand order kept as written)
            if KK <= M[X]:  # noqa: SIM300
                break
            X += 1                          # 960 NEXT X
        else:
            # FOR has run out: X = 51, and BAS:970 would index M(51).
            raise KdOutOfRange(
                f"Mach {KK:.3f} is above the last entry of drag table {self.name} "
                f"(Mach {self.mach_max:g}). The 1984 listing stops here with "
                f"?BAD SUBSCRIPT ERROR (BAS:940-970, DIM M({BAS_DIM}))."
            )
        # 970 KD = (KK - M(X - 1)) / (M(X) - M(X-1)) * (K(X) - K(X-1)) + K(X-1)
        return (KK - M[X - 1]) / (M[X] - M[X - 1]) * (K[X] - K[X - 1]) + K[X - 1]


# ----- User-supplied inputs ----------------------------------------------


def _describe(model_name: str, exc: ValidationError) -> str:
    parts = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err.get("loc", ())) or "(input)"
        parts.append(f"{loc}: {err.get('msg', 'invalid')} (got {err.get('input')!r})")
    return f"{model_name} outside the KD model: " + "; ".join(parts)


class _KdInput(BaseModel):
    """Base for the inputs a caller builds (Projectile, FiringConditions).

    Constructing one with a value the model cannot take raises KdOutOfRange
    rather than pydantic's ValidationError, so a caller needs to catch one
    type for every "the estimator cannot do this" outcome.
    (`Model.model_validate(...)` bypasses __init__ and still raises
    ValidationError; build these with the constructor.)
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    def __init__(self, **data: Any) -> None:
        try:
            super().__init__(**data)
        except ValidationError as exc:
            raise KdOutOfRange(_describe(type(self).__name__, exc)) from exc


class Projectile(_KdInput):
    """Projectile mass, caliber, form factor and drag-table assignment.

    The listing takes any DS and M (BAS:290-320) and stops with ?DIVISION BY
    ZERO ERROR only when C = M / (FF * AD * D^2) (BAS:740) cannot be formed,
    so the only limits here are "positive and finite". There is no upper
    limit on mass or caliber.

    `form_factor` multiplies the drag of the assigned KD table: 1.0 means
    the table as tabulated, below 1 less drag, above 1 more.
    """

    mass_kg: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    caliber_mm: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    form_factor: Annotated[float, Field(gt=0, le=5.0, allow_inf_nan=False)]
    drag_table: str  # a DragTable.name; resolved by the caller


class FiringConditions(_KdInput):
    """Muzzle velocity, departure angle, and atmospheric inputs.

    `altitude_m` is the launch height above the plane of impact (BAS AO);
    the listing ends the trajectory when AO goes negative (BAS:830), so a
    negative launch altitude is not a trajectory.
    """

    muzzle_velocity_mps: Annotated[float, Field(gt=0, lt=3000, allow_inf_nan=False)]
    departure_angle_deg: Annotated[float, Field(ge=-5.0, le=89.0, allow_inf_nan=False)]
    altitude_m: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 0.0
    atmosphere: AtmosphereModel = AtmosphereModel.ICAO
    air_density_factor: Annotated[float, Field(gt=0, le=2.0, allow_inf_nan=False)] = 1.0


# ----- Trajectory output ------------------------------------------------


class TrajectoryResult(BaseModel):
    """Terminal conditions where the trajectory comes down through altitude 0.

    The four BAS outputs (RL, SL, AL, TL - BAS:1870-1960) plus the maximum
    ordinate, which the listing does not print. Stored in SI; English-unit
    conveniences are derived properties.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    range_m: Annotated[float, Field(ge=0)]
    impact_velocity_mps: Annotated[float, Field(gt=0)]
    angle_of_fall_deg: Annotated[float, Field(ge=0, le=90)]
    time_of_flight_s: Annotated[float, Field(gt=0)]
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
