"""Form-factor and quadrant-elevation solvers via scipy.optimize.brentq.

Two inverse problems on top of `integrate_trajectory`:

1. `solve_form_factor_for_range(proj_template, fire, drag, target_range_m)` —
   given a known range produced by a known QE / MV, find the form factor
   that reproduces it. Used to fit form factors against published range
   tables (8 in the v1.7 corpus: Iowa, Bismarck, Yamato, KGV, Hood/QE,
   Richelieu, Nagato, Scharnhorst).

2. `solve_qe_for_range(proj, fire_template, drag, target_range_m)` —
   given a fixed projectile + fixed MV, find the departure-angle QE that
   produces the target range. Used in the GUI fallback path to estimate
   AoF + V_strike when the range table doesn't cover the requested range.
   Returns the LOW-ANGLE solution (QE < ~45°).
"""

from __future__ import annotations

import scipy.optimize

from alpheidae.ballistics.kd.kd_solver import integrate_trajectory
from alpheidae.ballistics.kd.models import (
    DragTable,
    FiringConditions,
    Projectile,
)


# Realistic naval-AP envelope. Outside this brentq returns immediately
# with a clear error rather than chasing a numerical ghost.
_FORM_FACTOR_BRACKET = (0.5, 2.0)
_QE_BRACKET_DEG = (0.05, 45.0)  # >0 lower edge: QE=0 yields a degenerate zero-range impact that brentq cannot bracket against


class FormFactorOutOfRange(ValueError):
    """Raised when brentq cannot bracket a solution in the allowed envelope."""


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

    Range monotonically DECREASES as FF increases (more drag = shorter
    range), so we look for a sign change in (range_at_ff - target).
    """
    lo, hi = bracket

    def err(ff: float) -> float:
        proj = _set_form_factor(proj_template, ff)
        traj = integrate_trajectory(proj, fire, drag)
        return traj.range_m - target_range_m

    err_lo = err(lo)
    err_hi = err(hi)
    if err_lo * err_hi > 0:
        raise FormFactorOutOfRange(
            f"target range {target_range_m:.0f} m not bracketed by FF in {bracket} "
            f"(range@FF={lo}: {target_range_m + err_lo:.0f} m, "
            f"range@FF={hi}: {target_range_m + err_hi:.0f} m). "
            f"Either MV/QE is wrong or the projectile shape is outside the "
            f"realistic envelope for the assigned KD table."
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
    """Find QE in degrees that lands at target_range_m. Low-angle solution.

    Range monotonically INCREASES with QE in [0°, ~45°], then decreases
    again. We bracket only the ascending leg, so the result is the
    direct-fire / level solution.
    """
    lo, hi = bracket_deg

    def err(qe_deg: float) -> float:
        fire = _set_qe(fire_template, qe_deg)
        traj = integrate_trajectory(proj, fire, drag)
        return traj.range_m - target_range_m

    err_lo = err(lo)
    err_hi = err(hi)
    if err_lo * err_hi > 0:
        raise FormFactorOutOfRange(
            f"target range {target_range_m:.0f} m not reachable in QE {bracket_deg} "
            f"with MV={fire_template.muzzle_velocity_mps:.0f} m/s; "
            f"range@QE={lo}deg: {target_range_m + err_lo:.0f} m, "
            f"range@QE={hi}deg: {target_range_m + err_hi:.0f} m"
        )

    return float(scipy.optimize.brentq(err, lo, hi, xtol=xtol))
