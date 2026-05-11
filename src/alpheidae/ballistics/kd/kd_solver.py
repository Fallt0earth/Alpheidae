"""Stepped numerical-integration trajectory solver.

The physics is a faithful port of W. R. Jurens, "Exterior Ballistics with
MICROCOMPUTERS", Warship International No. 1, 1984, BAS lines 870-980,
1030-1060. The integration scheme is `scipy.integrate.solve_ivp` with
RK45 (Dormand-Prince adaptive 4(5)) — substituted for the BAS three-pass
predictor-corrector. The math is the same physics; the integrator is
an engineering choice (better accuracy, adaptive timestep, terminal-event
detection that interpolates exactly to y=0 instead of Lagrange-extrapolating
across stored points).

State vector: [x, y, vx, vy] in metres / m·s^-1.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

import numpy as np
from scipy.integrate import solve_ivp

from alpheidae.ballistics.kd.atmosphere import (
    SEA_LEVEL_DENSITY_KG_M3,
    density_factor,
    deg_to_rad,
    gravity_mps2,
    rad_to_deg,
    sound_speed_mps,
)
from alpheidae.ballistics.kd.models import (
    AtmosphereModel,
    DragTable,
    FiringConditions,
    Projectile,
    TrajectoryResult,
)


# Ground-impact event: y crosses 0 from above. solve_ivp will interpolate
# the exact crossing instant, sparing us the Lagrange-extrapolation block
# at BAS:1830-2160.
def _ground_impact(_t: float, state: np.ndarray, *_args: object) -> float:
    return float(state[1])


_ground_impact.terminal = True       # type: ignore[attr-defined]
_ground_impact.direction = -1        # type: ignore[attr-defined]


def _apogee(_t: float, state: np.ndarray, *_args: object) -> float:
    """Detect apogee (vy = 0) — used to find max ordinate."""
    return float(state[3])


_apogee.terminal = False             # type: ignore[attr-defined]
_apogee.direction = -1               # type: ignore[attr-defined]


def _make_rhs(drag: DragTable, proj: Projectile, fire: FiringConditions):
    """Build the ODE right-hand-side closure.

    Reproduces BAS:870-980, 1030-1060 in continuous form:

        v       = sqrt(vx^2 + vy^2)
        cs(y)   = 344 - 0.004 * y                              (BAS:890)
        mach    = v / cs(y)                                     (BAS:930)
        Cd      = drag.cd_at(mach)                              (BAS:970)
        rho_rel = density_factor(y, atmosphere)                 (BAS:1770/1790/1810)
        g       = 9.80665 - 3.0665e-6 * y                       (BAS:880)

        C       = m / (FF * AD * D_cm^2)                        (BAS:740)
        RO      = Cd * (DF/10000) * v^2                         (BAS:980, DF=1.225)
        EO      = RO * rho_rel / C                              (BAS:1040)

        ax      = -EO * vx / v
        ay      = -EO * vy / v - g                              (BAS:1050-1060)

    The ballistic coefficient C is constant (all inputs are fixed at firing
    time), so it is captured in the closure rather than recomputed each step.
    """
    d_cm = proj.caliber_mm / 10.0
    C = proj.mass_kg / (proj.form_factor * fire.air_density_factor * d_cm * d_cm)
    df_over_10000 = SEA_LEVEL_DENSITY_KG_M3 / 10000.0
    atmos = fire.atmosphere

    def rhs(_t: float, state: np.ndarray) -> list[float]:
        _x, y, vx, vy = state
        v = math.sqrt(vx * vx + vy * vy)
        cs = sound_speed_mps(y)
        mach = v / cs if cs > 0 else 0.0
        cd = drag.cd_at(mach)
        rho_rel = density_factor(y, atmos)
        g = gravity_mps2(y)

        RO = cd * df_over_10000 * v * v
        EO = RO * rho_rel / C

        if v > 0.0:
            ax = -EO * vx / v
            ay = -EO * vy / v - g
        else:
            ax = 0.0
            ay = -g

        return [vx, vy, ax, ay]

    return rhs


def integrate_trajectory(
    proj: Projectile,
    fire: FiringConditions,
    drag: DragTable,
    *,
    max_tof_s: float = 200.0,
    rtol: float = 1e-7,
    atol: float = 1e-7,
) -> TrajectoryResult:
    """Run the integrator from launch to ground impact.

    `max_tof_s` is a hard fuse: at QE near 90° the projectile may take
    well over a minute to come down; 200 s covers all naval cases up to
    the maximum-elevation envelope of the historic gun set.
    """
    if proj.drag_table.upper() != drag.name.upper():
        raise ValueError(
            f"drag table mismatch: projectile expects {proj.drag_table!r}, "
            f"got {drag.name!r}"
        )

    qe_rad = deg_to_rad(fire.departure_angle_deg)
    state0 = np.array([
        0.0,
        fire.altitude_m,
        fire.muzzle_velocity_mps * math.cos(qe_rad),
        fire.muzzle_velocity_mps * math.sin(qe_rad),
    ])

    rhs = _make_rhs(drag, proj, fire)

    sol = solve_ivp(
        rhs,
        t_span=(0.0, max_tof_s),
        y0=state0,
        method="RK45",
        events=[_ground_impact, _apogee],
        rtol=rtol,
        atol=atol,
        dense_output=False,
    )

    if not sol.success:
        raise RuntimeError(
            f"integrator failed: {sol.message} "
            f"(t_last={sol.t[-1]:.2f}s, state_last={sol.y[:, -1]})"
        )

    impact_events = sol.t_events[0]
    impact_states = sol.y_events[0]
    if len(impact_events) == 0:
        raise RuntimeError(
            f"projectile did not impact ground within max_tof_s={max_tof_s}s; "
            f"last state x={sol.y[0, -1]:.0f} y={sol.y[1, -1]:.0f} "
            f"vy={sol.y[3, -1]:.1f}"
        )

    t_impact = float(impact_events[0])
    x_imp, y_imp, vx_imp, vy_imp = impact_states[0]

    v_imp = math.sqrt(vx_imp * vx_imp + vy_imp * vy_imp)
    # Angle of fall: positive number measured from horizontal (downward).
    # vy at impact is negative, so atan2(-vy, vx) gives a positive angle.
    aof_rad = math.atan2(-vy_imp, vx_imp)
    aof_deg = rad_to_deg(aof_rad)

    # Max ordinate from apogee event (vy = 0 going negative). If the gun
    # was nearly horizontal vy never crosses zero from positive — fall back
    # to the maximum y over the integrator's stored grid.
    if len(sol.t_events[1]) > 0:
        max_ord = float(sol.y_events[1][0][1])
    else:
        max_ord = float(np.max(sol.y[1])) if sol.y.shape[1] > 0 else fire.altitude_m
    max_ord = max(max_ord, fire.altitude_m)

    return TrajectoryResult(
        range_m=float(x_imp),
        impact_velocity_mps=v_imp,
        angle_of_fall_deg=aof_deg,
        time_of_flight_s=t_impact,
        max_ordinate_m=max_ord,
    )


# ----- Sweep helper for the pen-vs-range chart --------------------------


@dataclass(frozen=True, slots=True)
class KdSweepPoint:
    """One (range, V_strike, AoF) sample for the pen-vs-range chart."""

    range_yd: float
    vstrike_fps: float
    aof_deg: float
    refused: bool
    refusal_reason: str | None


def kd_sweep_v_strike_aof(
    proj: Projectile,
    drag: DragTable,
    mv_mps: float,
    atmosphere: AtmosphereModel,
    ranges_yd: Iterable[float],
    *,
    air_density_factor: float = 1.0,
    qe_bracket_deg: tuple[float, float] = (0.05, 45.0),
) -> list[KdSweepPoint]:
    """Return per-range V_strike + AoF for the chart's KD-fallback path.

    For each range in `ranges_yd`, find the QE that lands the shell there
    via brentq, then run the integrator at that QE to get V_strike + AoF.
    Ranges outside the [QE=0.05°, QE=45°] reachability envelope return
    a refused sample (V_strike=NaN, AoF=NaN) so the chart can leave a gap.

    The brentq inverse is the same one used by the GUI single-shot
    estimator — kept here as a separate sweep so chart_view doesn't have
    to import the form_factor module just for the inverse solver.
    """
    # Late import to avoid a circular form_factor → kd_solver dep
    from alpheidae.ballistics.kd.form_factor import (
        FormFactorOutOfRange,
        solve_qe_for_range,
    )

    yd_per_m = 1.0 / 0.9144
    fps_per_mps = 3.280839895013123

    fire_template = FiringConditions(
        muzzle_velocity_mps=mv_mps,
        departure_angle_deg=qe_bracket_deg[0] * 2,  # seed; solver overrides
        atmosphere=atmosphere,
        air_density_factor=air_density_factor,
    )

    out: list[KdSweepPoint] = []
    for r_yd in ranges_yd:
        target_m = r_yd / yd_per_m
        try:
            qe_deg = solve_qe_for_range(
                proj, fire_template, drag, target_m, bracket_deg=qe_bracket_deg
            )
        except FormFactorOutOfRange as exc:
            out.append(KdSweepPoint(
                range_yd=r_yd, vstrike_fps=float("nan"), aof_deg=float("nan"),
                refused=True, refusal_reason=str(exc),
            ))
            continue

        fire = FiringConditions(
            muzzle_velocity_mps=mv_mps,
            departure_angle_deg=qe_deg,
            atmosphere=atmosphere,
            air_density_factor=air_density_factor,
        )
        traj = integrate_trajectory(proj, fire, drag)
        out.append(KdSweepPoint(
            range_yd=r_yd,
            vstrike_fps=traj.impact_velocity_mps * fps_per_mps,
            aof_deg=traj.angle_of_fall_deg,
            refused=False, refusal_reason=None,
        ))
    return out
