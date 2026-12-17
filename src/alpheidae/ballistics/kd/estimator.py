"""Striking velocity and angle of fall at a given range, when no range table gives them.

NOT part of Jurens's listing. The listing flies one shot for the velocity,
elevation, caliber, mass, form factor and density law typed into it. This
module adds the two things a caller who only knows "this gun, this shell,
this range" still has to decide, and keeps them in one place so that every
caller decides them the same way:

1. What to type in. The estimator's defaults are the KD8 drag table at a
   form factor of 1.0 - i.e. no per-shell calibration at all - and the
   density law by the gun's nation (`atmosphere_for_nation`). These are
   this project's modelling choices, not Jurens's and not a primary source's.
   Against the published range tables the project holds, an unfitted form
   factor leaves errors of several percent in striking velocity (see
   Docs/v1.7-kd-validation-report.txt); `tools/fit_form_factor.py` fits one
   where a table exists.

2. The elevation. `solve_qe_for_range` searches 0.05-45 deg for the shot
   that lands at the range asked for (the low-angle solution).

The trajectory itself is `integrate_trajectory` (see `kd_solver` for what
that is and is not relative to the listing).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from alpheidae.ballistics.kd.drag_tables import load_drag_table
from alpheidae.ballistics.kd.form_factor import solve_qe_for_range
from alpheidae.ballistics.kd.kd_solver import KdSweepPoint, integrate_trajectory
from alpheidae.ballistics.kd.models import (
    AtmosphereModel,
    FiringConditions,
    KdOutOfRange,
    Projectile,
    TrajectoryResult,
)

# The estimator's uncalibrated defaults (see module docstring, point 1).
DEFAULT_DRAG_TABLE = "KD8"
DEFAULT_FORM_FACTOR = 1.0

_M_PER_YD = 0.9144
_MPS_PER_FPS = 0.3048


def atmosphere_for_nation(nation: str | None) -> AtmosphereModel:
    """Density law used for a gun of the given nation code.

    "US" -> the listing's US pre-1945 law (BAS:1770); "UK" / "BR" -> its
    British law (BAS:1790); anything else -> its ICAO law (BAS:1810).
    Pairing the US law with a US Navy range table is the article's own
    practice (p. 61: "because the range table is American, we shall use the
    U.S. standard altitude/density function"); pairing the British law with
    Royal Navy tables applies the same reasoning; ICAO for every other
    nation is this project's default, not a statement about how those
    navies computed their tables.
    """
    n = (nation or "").upper()
    if n == "US":
        return AtmosphereModel.US_PRE_1945
    if n in ("UK", "BR"):
        return AtmosphereModel.BRITISH
    return AtmosphereModel.ICAO


@dataclass(frozen=True, slots=True)
class KdEstimate:
    """One estimate, with everything that was assumed to make it."""

    range_yd: float                 # the range asked for
    mv_fps: float
    drag_table: str
    form_factor: float
    atmosphere: AtmosphereModel
    elevation_deg: float            # solved departure angle
    trajectory: TrajectoryResult    # the shot flown at that elevation

    @property
    def vstrike_fps(self) -> float:
        return self.trajectory.vstrike_fps

    @property
    def aof_deg(self) -> float:
        """Angle of fall, degrees below the horizontal (range-table convention)."""
        return self.trajectory.angle_of_fall_deg

    @property
    def time_of_flight_s(self) -> float:
        return self.trajectory.time_of_flight_s

    @property
    def max_ord_ft(self) -> float:
        return self.trajectory.max_ord_ft


def estimate_at_range(
    *,
    caliber_mm: float,
    mass_kg: float,
    mv_fps: float | None,
    range_yd: float,
    nation: str | None = None,
    atmosphere: AtmosphereModel | None = None,
    drag_table: str = DEFAULT_DRAG_TABLE,
    form_factor: float = DEFAULT_FORM_FACTOR,
) -> KdEstimate:
    """Estimate V_strike and angle of fall for a gun / shell at a range.

    `atmosphere`, if given, overrides the choice by `nation`. Typical call:

        est = estimate_at_range(caliber_mm=gun.caliber_mm, mass_kg=shell.weight_kg,
                                mv_fps=selected_mv, range_yd=r, nation=gun.nation)

    Raises KdOutOfRange - the only exception a caller needs to handle to
    offer a fallback - when there is no estimate to give: no muzzle velocity,
    a non-positive mass / caliber / velocity / range, a range shorter than
    the 0.05-deg shot or longer than the 45-deg shot, a muzzle velocity above
    the drag table (the 1984 listing stops there), an unknown drag-table
    name. The message says which.
    """
    if mv_fps is None:
        raise KdOutOfRange("no muzzle velocity given for this shell")
    atmos = atmosphere if atmosphere is not None else atmosphere_for_nation(nation)
    try:
        table = load_drag_table(drag_table)
    except FileNotFoundError as exc:
        raise KdOutOfRange(str(exc)) from exc

    proj = Projectile(
        mass_kg=mass_kg,
        caliber_mm=caliber_mm,
        form_factor=form_factor,
        drag_table=table.name,
    )
    mv_mps = mv_fps * _MPS_PER_FPS
    template = FiringConditions(
        muzzle_velocity_mps=mv_mps,
        departure_angle_deg=1.0,  # placeholder; the solver sets the elevation
        atmosphere=atmos,
    )
    elevation_deg = solve_qe_for_range(proj, template, table, range_yd * _M_PER_YD)
    trajectory = integrate_trajectory(
        proj,
        FiringConditions(
            muzzle_velocity_mps=mv_mps,
            departure_angle_deg=elevation_deg,
            atmosphere=atmos,
        ),
        table,
    )
    return KdEstimate(
        range_yd=range_yd,
        mv_fps=mv_fps,
        drag_table=table.name,
        form_factor=form_factor,
        atmosphere=atmos,
        elevation_deg=elevation_deg,
        trajectory=trajectory,
    )


def estimate_sweep(
    *,
    caliber_mm: float,
    mass_kg: float,
    mv_fps: float | None,
    ranges_yd: Iterable[float],
    nation: str | None = None,
    atmosphere: AtmosphereModel | None = None,
    drag_table: str = DEFAULT_DRAG_TABLE,
    form_factor: float = DEFAULT_FORM_FACTOR,
) -> list[KdSweepPoint]:
    """`estimate_at_range` at each of `ranges_yd`, for a pen-vs-range chart.

    Same arguments and same modelling choices as `estimate_at_range`, so a
    chart built from this cannot disagree with the single-shot estimate. It
    never raises for a range (or a gun) the estimator refuses: that sample
    comes back with `refused=True`, NaN values and the reason, so the chart
    can leave a gap and say why.
    """
    out: list[KdSweepPoint] = []
    for r_yd in ranges_yd:
        try:
            est = estimate_at_range(
                caliber_mm=caliber_mm, mass_kg=mass_kg, mv_fps=mv_fps, range_yd=r_yd,
                nation=nation, atmosphere=atmosphere,
                drag_table=drag_table, form_factor=form_factor,
            )
        except KdOutOfRange as exc:
            out.append(KdSweepPoint(
                range_yd=r_yd, vstrike_fps=float("nan"), aof_deg=float("nan"),
                refused=True, refusal_reason=str(exc),
            ))
            continue
        out.append(KdSweepPoint(
            range_yd=r_yd, vstrike_fps=est.vstrike_fps, aof_deg=est.aof_deg,
            refused=False, refusal_reason=None,
        ))
    return out
