"""Form-factor and quadrant-elevation solvers via scipy.optimize.brentq.

Two inverse problems on top of `integrate_trajectory`. Neither exists in
Jurens's listing, which only flies one shot per run; the article fits a
form factor by hand (pp. 61-62: run at form factor 1.00, run again at .95,
interpolate linearly to .9868, re-run to check). They are port conveniences
around the same trajectory:

1. `solve_form_factor_for_range(proj_template, fire, drag, target_range_m)` -
   given a known range produced by a known elevation and muzzle velocity,
   find the form factor that reproduces it. Used by tools/fit_form_factor.py
   against the published range tables in data/range_tables/.

2. `solve_qe_for_range(proj, fire_template, drag, target_range_m)` -
   given a fixed projectile and muzzle velocity, find the departure angle
   that produces the target range. Used by the GUI estimator when no range
   table covers the requested range. Returns the LOW-ANGLE solution.

Form factors found here belong to THIS solver. One fitted with the original
program in its usual auto-set-interval mode is about 1-2 % higher for the
same range-table row (see the kd_solver module docstring).
"""

from __future__ import annotations

import scipy.optimize

from alpheidae.ballistics.kd.kd_solver import integrate_trajectory
from alpheidae.ballistics.kd.models import (
    DragTable,
    FiringConditions,
    KdOutOfRange,
    Projectile,
)

# Search envelopes. Outside them the solvers refuse (KdOutOfRange) rather
# than extrapolate.
_FORM_FACTOR_BRACKET = (0.5, 2.0)
# Lower edge > 0: a shot from altitude 0 at zero elevation has no flight.
# Upper edge 45 deg: only the ascending (low-angle) leg of range-vs-elevation
# is searched, so a range the gun only reaches above 45 deg is refused.
_QE_BRACKET_DEG = (0.05, 45.0)

# The original name of the refusal type. It is the same class as
# KdOutOfRange (not a subclass), so `except FormFactorOutOfRange` in existing
# callers catches every typed KD refusal, including the ones raised by the
# trajectory solver and the drag-table lookup.
FormFactorOutOfRange = KdOutOfRange


def _set_form_factor(proj: Projectile, ff: float) -> Projectile:
    return Projectile(
        mass_kg=proj.mass_kg,
        caliber_mm=proj.caliber_mm,
        form_factor=ff,
        drag_table=proj.drag_table,
    )


def _set_qe(fire: FiringConditions, qe_deg: float) -> FiringConditions:
    return FiringConditions(
        muzzle_velocity_mps=fire.muzzle_velocity_mps,
        departure_angle_deg=qe_deg,
        altitude_m=fire.altitude_m,
        atmosphere=fire.atmosphere,
        air_density_factor=fire.air_density_factor,
    )


def solve_form_factor_for_range(
    proj_template: Projectile,
    fire: FiringConditions,
    drag: DragTable,
    target_range_m: float,
    *,
    bracket: tuple[float, float] = _FORM_FACTOR_BRACKET,
    xtol: float = 1e-4,
) -> float:
    """Find FF such that the trajectory lands at target_range_m.

    Range decreases as FF increases (more drag), so the target must lie
    strictly between the range at the low and at the high end of `bracket`.
    Raises KdOutOfRange when it does not - which includes a target range of
    zero or less: there is no form factor to find for a shot that goes
    nowhere, and returning a bracket end for it would be a made-up fit.
    """
    if not target_range_m > 0.0:
        raise KdOutOfRange(
            f"target range {target_range_m!r} m: a form factor can only be fitted "
            f"to a range greater than zero"
        )
    lo, hi = bracket

    def err(ff: float) -> float:
        proj = _set_form_factor(proj_template, ff)
        traj = integrate_trajectory(proj, fire, drag)
        return traj.range_m - target_range_m

    err_lo = err(lo)
    err_hi = err(hi)
    if not err_lo * err_hi < 0:
        raise KdOutOfRange(
            f"target range {target_range_m:.0f} m not bracketed by FF in {bracket} "
            f"(range@FF={lo}: {target_range_m + err_lo:.0f} m, "
            f"range@FF={hi}: {target_range_m + err_hi:.0f} m). "
            f"Either MV/QE is wrong or the projectile shape is outside the "
            f"envelope for the assigned KD table."
        )

    return float(scipy.optimize.brentq(err, lo, hi, xtol=xtol))


def solve_qe_for_range(
    proj: Projectile,
    fire_template: FiringConditions,
    drag: DragTable,
    target_range_m: float,
    *,
    bracket_deg: tuple[float, float] = _QE_BRACKET_DEG,
    xtol: float = 1e-3,
) -> float:
    """Find the elevation in degrees that lands at target_range_m. Low-angle solution.

    Range increases with elevation from 0 up to the maximum-range elevation
    and decreases beyond it. Only `bracket_deg` is searched, so the result
    is the direct-fire solution, and a range shorter than the lower-edge
    shot or longer than the upper-edge shot raises KdOutOfRange (as does
    anything the trajectory solver itself refuses, e.g. a muzzle velocity
    above the drag table).

    `xtol` is in degrees; 0.001 deg moves the point of fall by a few yards
    at most.
    """
    if not target_range_m > 0.0:
        raise KdOutOfRange(
            f"target range {target_range_m!r} m: must be greater than zero"
        )
    lo, hi = bracket_deg

    def err(qe_deg: float) -> float:
        fire = _set_qe(fire_template, qe_deg)
        traj = integrate_trajectory(proj, fire, drag)
        return traj.range_m - target_range_m

    err_lo = err(lo)
    err_hi = err(hi)
    if not err_lo * err_hi < 0:
        raise KdOutOfRange(
            f"target range {target_range_m:.0f} m not reachable in QE {bracket_deg} "
            f"with MV={fire_template.muzzle_velocity_mps:.0f} m/s; "
            f"range@QE={lo}deg: {target_range_m + err_lo:.0f} m, "
            f"range@QE={hi}deg: {target_range_m + err_hi:.0f} m"
        )

    return float(scipy.optimize.brentq(err, lo, hi, xtol=xtol))
