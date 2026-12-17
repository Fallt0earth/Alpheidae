"""Point-mass trajectory solver on the equations of Jurens's 1984 listing.

Source of record: Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS
(W. J. Jurens, "Exterior Ballistics with MICROCOMPUTERS", Warship
International No. 1, 1984). "BAS:nnn" is a BASIC line number in that file.

WHAT IS PORTED, AND WHAT IS NOT

The forces are the listing's, statement for statement (`_make_rhs`:
BAS:300, 740, 880-980, 1000-1060). The stepping is not. The listing
advances the shell with a three-pass predictor-corrector over a fixed or
self-adjusting interval I (BAS:1070-1760) and then interpolates the last
three table rows to altitude 0 with a 3-point Lagrange formula
(BAS:1830-2160). This module hands the same equations to
`scipy.integrate.solve_ivp` (RK45, adaptive) and lets its event finder
locate altitude 0.

How the two relate, measured (tests/test_kd_jurens_parity.py for the first
point, tests/test_kd_solver.py section 2 for the second):

* The listing's scheme is first-order in I. Run at a FIXED interval it
  approaches this solver as I shrinks: its range is high by 0.001-0.04 %
  at I = 0.05 s and by a fifth of that at 0.01 s. Its I -> 0 limit
  (extrapolated from I = 0.02 and 0.01 s) agrees with this solver to
  1 part in 10^6 with the solver at rtol = 1e-10, and to 2 in 10^5 at the
  default tolerance, for all three atmospheres and all three drag tables.
  (For KD8 shots that cross the step at Mach 2.5 the extrapolation itself
  is only good to 2 parts in 10^4.) So this solver is the step-size limit
  of the listing's own scheme, not a different model.
* The listing as its author ran it is NOT at that limit. The article's
  examples and the forum-published runs use the "auto-set intervals"
  option (BAS:1640-1670), which stretches I to seconds. Those printed
  results carry the scheme's step error: range +0.1 % to +1.2 % and
  striking velocity -0.04 % to -0.9 % relative to this solver (largest at
  maximum-range elevations). A form factor fitted with the original
  program is therefore about 1-2 % higher than the one this solver needs
  for the same range table row.

Outputs: the listing prints range, velocity, angle of fall (negative) and
time at altitude 0 (BAS:1980-2020). This solver returns those four
unrounded, the angle as a positive number, plus the maximum ordinate,
which the listing does not print.

State vector: [x, y, vx, vy] in metres and m/s.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
from pydantic import ValidationError
from scipy.integrate import solve_ivp

from alpheidae.ballistics.kd.atmosphere import (
    SEA_LEVEL_DENSITY_KG_M3,
    deg_to_rad,
    density_factor,
    gravity_mps2,
    rad_to_deg,
    sound_speed_mps,
)
from alpheidae.ballistics.kd.models import (
    AtmosphereModel,
    DragTable,
    FiringConditions,
    KdOutOfRange,
    Projectile,
    TrajectoryResult,
)

_FPS_PER_MPS = 3.280839895013123


# Plane-of-impact event: y comes down through 0. Replaces the listing's
# `IF AO < 0 THEN GOSUB 1840` (BAS:830) and its 3-point interpolation back
# to altitude 0 (BAS:1830-2160); solve_ivp locates the crossing on the
# step's own interpolant.
def _ground_impact(_t: float, state: np.ndarray, *_args: object) -> float:
    return float(state[1])


_ground_impact.terminal = True       # type: ignore[attr-defined]
_ground_impact.direction = -1        # type: ignore[attr-defined]


def _apogee(_t: float, state: np.ndarray, *_args: object) -> float:
    """Vertex (vy = 0) - used for the maximum ordinate (not a BAS output)."""
    return float(state[3])


_apogee.terminal = False             # type: ignore[attr-defined]
_apogee.direction = -1               # type: ignore[attr-defined]


def _make_rhs(drag: DragTable, proj: Projectile, fire: FiringConditions):
    """Build the ODE right-hand side: the listing's retardation and gravity.

    Port of Ballistics_Jurens_1984_Original.BAS:300, 740, 880-980 and
    1000-1060, evaluated at the current state instead of once per interval:

        300  D = DS / 10                                   caliber in cm
        740  C = M / (FF * AD * D ^ 2)                     ballistic coefficient
        880  G = 9.80665 - (0.0000030665 * AO)
        890  CS = 344 - (0.004 * AO)
        930  KK = VO / CS                                  Mach no.
        940-970  KD from M()/K()                           DragTable.cd_at
        980  RO = KD * (DF / 10000) * VO ^ 2
        1000-1030  DO = LL                                 density_factor
        1040 EO = RO / (C / DO)                            actual retardation
        1050 HO = EO * COS (LD)                            horizontal component
        1060 JO = (EO * SIN (LD) + G)                      vertical component

    With LD = ATN(vy / vx) (BAS:1100) and vx > 0, COS(LD) = vx / v and
    SIN(LD) = vy / v, so dvx/dt = -EO * vx / v and dvy/dt = -EO * vy / v - G.
    C is constant along a trajectory (the listing recomputes it every pass
    from unchanged inputs), so it is formed once.

    The listing's own quirks of WHEN it samples these quantities - CS and G
    frozen at the start of each interval, the first-pass density taken at a
    stale altitude (BAS:990) - are properties of its stepping, vanish as
    the interval shrinks, and are not reproduced (see module docstring).
    """
    d_cm = proj.caliber_mm / 10.0                                               # 300
    C = proj.mass_kg / (proj.form_factor * fire.air_density_factor * d_cm**2)   # 740
    df_over_10000 = SEA_LEVEL_DENSITY_KG_M3 / 10000.0
    atmos = fire.atmosphere
    cd_at = drag.cd_at

    def rhs(_t: float, state: np.ndarray) -> list[float]:
        _x, y, vx, vy = state
        v = math.sqrt(vx * vx + vy * vy)
        g = gravity_mps2(y)                         # 880
        cs = sound_speed_mps(y)                     # 890
        if cs <= 0.0:
            # BAS:930 KK = VO / CS would stop with ?DIVISION BY ZERO ERROR
            # (or go negative) at 86 km and above.
            raise KdOutOfRange(
                f"altitude {y:.0f} m: the listing's sound-speed law "
                f"CS = 344 - 0.004 * AO (BAS:890) is not positive there"
            )
        kd = cd_at(v / cs)                          # 930-970 (may raise KdOutOfRange)
        RO = kd * df_over_10000 * v * v             # 980
        # 1040 EO = RO / (C / DO), written as a product so that DO = 0 is
        # not a division by zero here.
        EO = RO * density_factor(y, atmos) / C

        if v > 0.0:
            ax = -EO * vx / v                       # 1050
            ay = -EO * vy / v - g                   # 1060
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
    """Fly one shot from the muzzle to the plane of impact (altitude 0).

    Raises KdOutOfRange - and, for a physics or input reason, nothing else -
    when the model cannot produce a trajectory:

    * the shot leaves altitude 0 at zero or negative elevation (there is no
      flight; the listing stops with ?DIVISION BY ZERO ERROR in its 3-point
      routine, BAS:2120, because its history rows are still empty);
    * the muzzle Mach number, or any Mach number reached later, is above
      the drag table (the listing stops with ?BAD SUBSCRIPT ERROR, BAS:970);
    * the shell has not come down within `max_tof_s` (a fuse; the listing
      has none and would run on);
    * the integrator reports failure, or the flight is too short to resolve.

    Raises plain ValueError if `drag` is not the table `proj.drag_table`
    names (a caller bug, not a property of the shot).

    Default tolerances, measured against rtol = atol = 1e-11 over every
    shipped gun at seven elevations (0.5-45 deg): range within 0.5 m,
    striking velocity within 0.007 m/s, angle of fall within 0.0004 deg; for
    shots that pass through the KD8 step at Mach 2.5 (see DragTable.cd_at)
    within 1.1 m, 0.02 m/s (0.06 ft/s) and 0.0006 deg.
    """
    if proj.drag_table.upper() != drag.name.upper():
        raise ValueError(
            f"drag table mismatch: projectile expects {proj.drag_table!r}, "
            f"got {drag.name!r}"
        )

    v0 = fire.muzzle_velocity_mps
    y0 = fire.altitude_m
    if y0 <= 0.0 and fire.departure_angle_deg <= 0.0:
        raise KdOutOfRange(
            f"fired from the plane of impact (altitude {y0:g} m) at elevation "
            f"{fire.departure_angle_deg:g} deg: there is no flight. (The 1984 "
            f"listing stops with ?DIVISION BY ZERO ERROR here, BAS:2120.)"
        )

    cs0 = sound_speed_mps(y0)
    if cs0 <= 0.0:
        raise KdOutOfRange(
            f"launch altitude {y0:.0f} m: the listing's sound-speed law "
            f"CS = 344 - 0.004 * AO (BAS:890) is not positive there"
        )
    mach0 = v0 / cs0                                    # BAS:930 KK = VO / CS
    if mach0 > drag.mach_max:
        raise KdOutOfRange(
            f"muzzle velocity {v0:.1f} m/s ({v0 * _FPS_PER_MPS:.0f} ft/s) is Mach "
            f"{mach0:.3f}, above the last entry of drag table {drag.name} (Mach "
            f"{drag.mach_max:g} = {drag.mach_max * cs0:.1f} m/s at this altitude). "
            f"The 1984 listing stops here with ?BAD SUBSCRIPT ERROR (BAS:940-970)."
        )

    qe_rad = deg_to_rad(fire.departure_angle_deg)       # BAS:720 LD = LD / RD
    vx0 = v0 * math.cos(qe_rad)                         # BAS:900 XO = VO * COS (LD)
    vy0 = v0 * math.sin(qe_rad)                         # BAS:910 YO = VO * SIN (LD)
    state0 = np.array([0.0, y0, vx0, vy0])

    # solve_ivp reports an event when the event function changes sign between
    # the two ends of a step. A shell fired from altitude 0 starts ON the
    # plane of impact, so a first step long enough to contain the whole flight
    # would have y <= 0 at both ends and the root-finder would hand back the
    # launch instant as the "impact". No step may therefore exceed a quarter
    # of the vacuum time to the vertex (the flight lasts at least until the
    # vertex). This only binds for very short flights; from a raised position
    # (y0 > 0) there is nothing to guard against.
    max_step = math.inf
    if y0 == 0.0:
        max_step = 0.25 * vy0 / gravity_mps2(0.0)

    rhs = _make_rhs(drag, proj, fire)

    sol = solve_ivp(
        rhs,
        t_span=(0.0, max_tof_s),
        y0=state0,
        method="RK45",
        events=[_ground_impact, _apogee],
        rtol=rtol,
        atol=atol,
        max_step=max_step,
        dense_output=False,
    )

    if not sol.success:
        raise KdOutOfRange(
            f"integrator failed: {sol.message} "
            f"(t_last={sol.t[-1]:.2f}s, state_last={sol.y[:, -1]})"
        )

    impact_events = sol.t_events[0]
    impact_states = sol.y_events[0]
    if len(impact_events) == 0:
        raise KdOutOfRange(
            f"projectile did not come down within max_tof_s={max_tof_s}s; "
            f"last state x={sol.y[0, -1]:.0f} y={sol.y[1, -1]:.0f} "
            f"vy={sol.y[3, -1]:.1f}"
        )

    t_impact = float(impact_events[0])
    x_imp, _y_imp, vx_imp, vy_imp = (float(s) for s in impact_states[0])

    if not (t_impact > 0.0 and vy_imp < 0.0):
        # Belt and braces for the launch-instant artefact described above.
        raise KdOutOfRange(
            f"flight too short to resolve (event at t={t_impact:.3g} s with "
            f"vy={vy_imp:.3g} m/s); elevation {fire.departure_angle_deg:g} deg, "
            f"velocity {v0:g} m/s"
        )

    v_imp = math.sqrt(vx_imp * vx_imp + vy_imp * vy_imp)
    # Angle of fall, positive below the horizontal. The listing prints
    # AL * RD (BAS:2010) with AL = ATN (Y3 / X3) < 0 on the way down; this is
    # the same angle with the sign dropped.
    aof_deg = rad_to_deg(math.atan2(-vy_imp, vx_imp))

    # Maximum ordinate from the vertex event (vy falling through 0). A shot
    # fired downward from a raised position has no vertex: its highest point
    # is the muzzle.
    if len(sol.t_events[1]) > 0:
        max_ord = float(sol.y_events[1][0][1])
    else:
        max_ord = float(np.max(sol.y[1])) if sol.y.shape[1] > 0 else y0
    max_ord = max(max_ord, y0)

    try:
        return TrajectoryResult(
            range_m=x_imp,
            impact_velocity_mps=v_imp,
            angle_of_fall_deg=aof_deg,
            time_of_flight_s=t_impact,
            max_ordinate_m=max_ord,
        )
    except ValidationError as exc:
        raise KdOutOfRange(
            f"solver produced an impossible terminal state "
            f"(range={x_imp!r}, v={v_imp!r}, aof={aof_deg!r}, t={t_impact!r})"
        ) from exc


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

    For each range in `ranges_yd`, find the elevation that lands the shell
    there (`solve_qe_for_range`), then fly that shot. Any KdOutOfRange -
    range not reachable between the bracket elevations, Mach above the drag
    table, and so on - becomes a refused sample (V_strike = AoF = NaN, with
    the reason) so the chart can leave a gap; this function does not raise
    for a single bad range.
    """
    # Late import to avoid a circular form_factor -> kd_solver dependency
    from alpheidae.ballistics.kd.form_factor import solve_qe_for_range

    yd_per_m = 1.0 / 0.9144

    out: list[KdSweepPoint] = []
    for r_yd in ranges_yd:
        target_m = r_yd / yd_per_m
        try:
            fire_template = FiringConditions(
                muzzle_velocity_mps=mv_mps,
                departure_angle_deg=qe_bracket_deg[0] * 2,  # seed; solver overrides
                atmosphere=atmosphere,
                air_density_factor=air_density_factor,
            )
            qe_deg = solve_qe_for_range(
                proj, fire_template, drag, target_m, bracket_deg=qe_bracket_deg
            )
            fire = FiringConditions(
                muzzle_velocity_mps=mv_mps,
                departure_angle_deg=qe_deg,
                atmosphere=atmosphere,
                air_density_factor=air_density_factor,
            )
            traj = integrate_trajectory(proj, fire, drag)
        except KdOutOfRange as exc:
            out.append(KdSweepPoint(
                range_yd=r_yd, vstrike_fps=float("nan"), aof_deg=float("nan"),
                refused=True, refusal_reason=str(exc),
            ))
            continue

        out.append(KdSweepPoint(
            range_yd=r_yd,
            vstrike_fps=traj.impact_velocity_mps * _FPS_PER_MPS,
            aof_deg=traj.angle_of_fall_deg,
            refused=False, refusal_reason=None,
        ))
    return out
