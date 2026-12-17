"""Trajectory solver, inverse solvers and the fitting tool.

Layers:
  1. Vacuum-degenerate sanity (negligible drag -> Galilean parabola).
  2. Published outputs of Jurens's program (forum runs, article example):
     what the product solver gives for the same inputs, and why it is not
     the same number.
  3. Monotonicity / sensitivity.
  4. Inverse solvers (form factor, elevation) and the chart sweep.
  5. Iowa 16"/50 cross-check against rows of its published range table.
  6. Refusals: everything the model cannot answer is a KdOutOfRange.
  7. Maximum ordinate against the listing's own step table.
  8. tools/fit_form_factor.py.

How the product solver relates to Jurens's listing is tested in
tests/test_kd_jurens_parity.py; this file does not repeat it.
"""

from __future__ import annotations

import importlib.util
import math
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from alpheidae.ballistics.kd import (
    AtmosphereModel,
    DragTable,
    FiringConditions,
    FormFactorOutOfRange,
    KdOutOfRange,
    Projectile,
    integrate_trajectory,
    kd_sweep_v_strike_aof,
    load_drag_table,
    solve_form_factor_for_range,
    solve_qe_for_range,
)
from alpheidae.ballistics.kd.atmosphere import gravity_mps2
from tests.kd_reference.applesoft import run_listing
from tests.kd_reference.jurens_3pass import PUBLISHED_RUNS

REPO_ROOT = Path(__file__).resolve().parents[1]
US = AtmosphereModel.US_PRE_1945

# --- 0. Fixtures ---------------------------------------------------------


@pytest.fixture
def kd8():
    return load_drag_table("KD8")


@pytest.fixture
def near_vacuum_table():
    """Drag table with effectively zero KD at all Mach (to Mach 10)."""
    return DragTable(
        name="VACUUM",
        mach=(0.0, 1.0, 5.0, 10.0),
        cd=(1e-15, 1e-15, 1e-15, 1e-15),
        citation="synthetic for tests",
    )


def _fly_inputs(inp: dict, table: DragTable | None = None, **kw):
    """Fly a tests/kd_reference-style inputs dict with the product solver."""
    return integrate_trajectory(
        Projectile(mass_kg=inp["mass_kg"], caliber_mm=inp["caliber_mm"],
                   form_factor=inp["form_factor"], drag_table=inp["drag_table"]),
        FiringConditions(muzzle_velocity_mps=inp["muzzle_velocity_mps"],
                         departure_angle_deg=inp["departure_angle_deg"],
                         altitude_m=inp["altitude_m"],
                         atmosphere=AtmosphereModel(inp["atmosphere"]),
                         air_density_factor=inp["air_density_factor"]),
        table or load_drag_table(inp["drag_table"]), **kw,
    )


_PUBLISHED = {run["name"]: run for run in PUBLISHED_RUNS}


# --- 1. Vacuum-degenerate ------------------------------------------------


def test_vacuum_range_matches_galilean(near_vacuum_table):
    """With negligible drag, range = V^2 sin(2 theta) / g to within the
    0.1 % by which g falls over the 3.2 km this shot climbs (BAS:880)."""
    proj = Projectile(mass_kg=1000, caliber_mm=400,
                       form_factor=1.0, drag_table="VACUUM")
    fire = FiringConditions(muzzle_velocity_mps=500, departure_angle_deg=30.0,
                             atmosphere=US)
    res = integrate_trajectory(proj, fire, near_vacuum_table)
    expected = (500.0 ** 2 * math.sin(math.radians(60.0))) / 9.80665
    assert res.range_m == pytest.approx(expected, rel=1e-3)
    assert res.range_m > expected          # weaker gravity aloft: a little further


def test_vacuum_max_ordinate_matches_galilean(near_vacuum_table):
    """Max ordinate = (V sin theta)^2 / (2g) in vacuum."""
    proj = Projectile(mass_kg=1000, caliber_mm=400,
                       form_factor=1.0, drag_table="VACUUM")
    fire = FiringConditions(muzzle_velocity_mps=500, departure_angle_deg=45.0,
                             atmosphere=US)
    res = integrate_trajectory(proj, fire, near_vacuum_table)
    vy0 = 500.0 * math.sin(math.radians(45.0))
    expected_max_ord = (vy0 ** 2) / (2 * 9.80665)
    assert res.max_ordinate_m == pytest.approx(expected_max_ord, rel=1e-3)


def test_vacuum_aof_equals_qe(near_vacuum_table):
    """Symmetry: angle of fall equals departure angle in vacuum."""
    proj = Projectile(mass_kg=1000, caliber_mm=400,
                       form_factor=1.0, drag_table="VACUUM")
    for qe in (10.0, 25.0, 45.0):
        fire = FiringConditions(muzzle_velocity_mps=500, departure_angle_deg=qe,
                                 atmosphere=US)
        res = integrate_trajectory(proj, fire, near_vacuum_table)
        assert res.angle_of_fall_deg == pytest.approx(qe, abs=1e-4)


def test_vacuum_impact_velocity_equals_muzzle(near_vacuum_table):
    """Energy conservation: V_impact == V_muzzle when ground = launch altitude."""
    proj = Projectile(mass_kg=1000, caliber_mm=400,
                       form_factor=1.0, drag_table="VACUUM")
    fire = FiringConditions(muzzle_velocity_mps=600, departure_angle_deg=20.0,
                             atmosphere=US)
    res = integrate_trajectory(proj, fire, near_vacuum_table)
    assert res.impact_velocity_mps == pytest.approx(600.0, rel=1e-6)


# --- 2. Published outputs of Jurens's program ------------------------------
#
# These three runs are the only numbers in the repository that the ORIGINAL
# program printed. tests/test_kd_bas_verbatim.py shows the listing reproduces
# them (the forum runs digit for digit). All three were made with the
# program's "auto-set intervals" option, which lets its integration interval
# grow to seconds; its three-pass scheme is first-order in that interval, so
# the printed figures carry a step error of +0.4 % to +1.0 % in range.
#
# The product solver solves the same equations without that step error
# (tests/test_kd_jurens_parity.py). It therefore does NOT print these
# numbers, and the tests below say by how much instead of hiding the
# difference inside a tolerance. Each test pins (a) the solver's own result
# and (b) its distance from the published figure.


def _gap(got: float, published: float) -> float:
    return got / published - 1.0


def test_forum_colorado_run_solver_vs_published():
    """16"/45, 768 m/s, 30 deg, 1016 kg, FF 0.925, US density.

    Published (program, auto-set):  32,857 m   450.0 m/s   40.79 deg   68.46 s
    Product solver:                 32,726 m   451.3 m/s   40.72 deg   68.29 s
    Difference:                     -0.40 %    +0.29 %     -0.07 deg   -0.25 %

    The same inputs run through the listing at a fixed 0.05 s interval give
    32,733 m (fixture colorado_16in45_mk5_qe30_us), i.e. the 131 m is the
    original program's step error in auto-set mode, not a modelling
    difference.
    """
    run = _PUBLISHED["forum_colorado_16in45_qe30"]
    res = _fly_inputs(run["inputs"])
    assert res.range_m == pytest.approx(32726.45, abs=0.5)
    assert res.impact_velocity_mps == pytest.approx(451.292, abs=0.01)
    assert res.angle_of_fall_deg == pytest.approx(40.7223, abs=0.001)
    assert res.time_of_flight_s == pytest.approx(68.2904, abs=0.002)

    p = run["printed"]
    assert _gap(res.range_m, p["range_m"]) == pytest.approx(-0.0040, abs=0.0005)
    assert _gap(res.impact_velocity_mps, p["velocity_mps"]) == pytest.approx(+0.0029, abs=0.0005)
    assert res.angle_of_fall_deg - p["angle_of_fall_deg"] == pytest.approx(-0.068, abs=0.01)
    assert _gap(res.time_of_flight_s, p["time_s"]) == pytest.approx(-0.0025, abs=0.0005)


def test_forum_kwk40_run_solver_vs_published():
    """7.5 cm KwK 40 Pzgr.39: 790 m/s, 0.5 deg, 75 mm, 6.8 kg, FF 0.925, ICAO.

    Published (program, auto-set):  1032 m     701.8 m/s   1.39 s
    Product solver:                 1026.9 m   702.3 m/s   1.378 s
    Difference:                     -0.49 %    +0.07 %     -0.83 %

    This is the regression test Docs/v1.7-exterior-ballistics-prompt.md asked
    for ("Test 2") with a +/-0.5 % tolerance. It cannot honestly pass at
    +/-0.5 %, and the reason is the published figure, not the solver:
    the program covered this 1.4 s flight in 19 intervals, the last ones a
    quarter of a second long, and overshot. Two things stack up in the
    time: the listing's unrounded value is 1.3858 s (0.53 % above the
    solver, step error) and the program prints it rounded to 0.01 s as 1.39
    (another 0.30 %). The listing at a fixed 1 ms interval gives 1026.9 m /
    702.3 m/s / 1.378 s - the solver's numbers.
    """
    run = _PUBLISHED["forum_kwk40_75mm_qe0p5"]
    res = _fly_inputs(run["inputs"])
    assert res.range_m == pytest.approx(1026.914, abs=0.02)
    assert res.impact_velocity_mps == pytest.approx(702.274, abs=0.005)
    assert res.angle_of_fall_deg == pytest.approx(0.54082, abs=0.0001)
    assert res.time_of_flight_s == pytest.approx(1.37844, abs=0.0001)

    p = run["printed"]
    assert _gap(res.range_m, p["range_m"]) == pytest.approx(-0.0049, abs=0.0006)
    assert _gap(res.impact_velocity_mps, p["velocity_mps"]) == pytest.approx(+0.0007, abs=0.0002)
    assert _gap(res.time_of_flight_s, p["time_s"]) == pytest.approx(-0.0083, abs=0.0005)


def test_article_example_solver_vs_published():
    """Article pp. 61-62: 16"/45 at 46.4166 deg, 768.096 m/s, 1016.057 kg,
    406.4 mm, form factor .9868, auto-set with tolerance .01 m/s from .10 s.

    Published "Computed":   37,116 m   481.4 m/s   56.391 deg   97.27 s
    Product solver:         36,758 m   483.5 m/s   56.347 deg   96.75 s
    Difference:             -0.97 %    +0.44 %     -0.044 deg   -0.54 %

    Largest of the three gaps because it is a maximum-range shot (97 s in 41
    intervals). Consequence for form factors, pinned in
    test_form_factors_do_not_transfer_from_the_original_program.
    """
    run = _PUBLISHED["article_colorado_16in45_max_range_ff0p9868"]
    res = _fly_inputs(run["inputs"])
    assert res.range_m == pytest.approx(36757.72, abs=0.5)
    assert res.impact_velocity_mps == pytest.approx(483.509, abs=0.01)
    assert res.angle_of_fall_deg == pytest.approx(56.3470, abs=0.001)
    assert res.time_of_flight_s == pytest.approx(96.7466, abs=0.002)

    p = run["printed"]
    assert _gap(res.range_m, p["range_m"]) == pytest.approx(-0.0097, abs=0.0005)
    assert _gap(res.impact_velocity_mps, p["velocity_mps"]) == pytest.approx(+0.0044, abs=0.0005)
    assert res.angle_of_fall_deg - p["angle_of_fall_deg"] == pytest.approx(-0.044, abs=0.01)
    assert _gap(res.time_of_flight_s, p["time_s"]) == pytest.approx(-0.0054, abs=0.0005)


def test_form_factors_do_not_transfer_from_the_original_program(kd8):
    """A form factor fitted with Jurens's program (auto-set) is too high for
    this solver, because the program's range is too long.

    Article: .9868 reproduces the official maximum range, 37,124 m, in the
    program. This solver needs .9650 for 37,124 m (2.2 % lower).
    Forum: .925 gives 32,857 m in the program; this solver needs .9157.
    """
    fire = FiringConditions(muzzle_velocity_mps=768.096, departure_angle_deg=46.4166,
                            atmosphere=US)
    proj = Projectile(mass_kg=1016.057, caliber_mm=406.4, form_factor=1.0, drag_table="KD8")
    assert solve_form_factor_for_range(proj, fire, kd8, 37124.0) == pytest.approx(0.9650, abs=0.0003)

    fire = FiringConditions(muzzle_velocity_mps=768.0, departure_angle_deg=30.0, atmosphere=US)
    proj = Projectile(mass_kg=1016.0, caliber_mm=406.0, form_factor=1.0, drag_table="KD8")
    assert solve_form_factor_for_range(proj, fire, kd8, 32857.0) == pytest.approx(0.9157, abs=0.0003)


def test_kd8_unassigned_slots_lengthen_a_mach_2p6_shot_by_0p68_percent(kd8):
    """The size of the "reproduce the listing" decision, in one number.

    German 28 cm at 890.016 m/s (Mach 2.587), 20 deg, ICAO, FF 1: with the
    listing's arrays (slots 37-40 unassigned) the shell lands at 26,776 m;
    with the article's .109/.108/.106/.105 put into those slots it would
    land at 26,595 m. The port ships the listing's arrays.
    """
    M, K = list(kd8.mach), list(kd8.cd)
    for n, mach, kd in ((37, 2.55, 0.109), (38, 2.6, 0.108), (39, 2.65, 0.106), (40, 2.7, 0.105)):
        M[n], K[n] = mach, kd
    article_filled = DragTable(name="KD8", mach=tuple(M), cd=tuple(K), citation="test")
    inp = dict(muzzle_velocity_mps=890.016, departure_angle_deg=20.0, caliber_mm=283.0,
               mass_kg=330.0, form_factor=1.0, air_density_factor=1.0, altitude_m=0.0,
               atmosphere="icao", drag_table="KD8")
    shipped = _fly_inputs(inp)
    filled = _fly_inputs(inp, table=article_filled)
    assert shipped.range_m == pytest.approx(26775.7, abs=1.5)
    assert filled.range_m == pytest.approx(26594.8, abs=1.5)
    assert shipped.range_m / filled.range_m - 1 == pytest.approx(0.0068, abs=0.0002)
    assert shipped.impact_velocity_mps - filled.impact_velocity_mps == pytest.approx(0.69, abs=0.03)


# --- 3. Monotonicity / sensitivity --------------------------------------


def test_range_increases_with_qe_up_to_35(kd8):
    """Range is monotone in QE on [5, 35] deg (low-angle leg)."""
    proj = Projectile(mass_kg=1016, caliber_mm=406,
                       form_factor=0.925, drag_table="KD8")
    last = -1.0
    for qe in range(5, 36, 5):
        fire = FiringConditions(muzzle_velocity_mps=768,
                                 departure_angle_deg=float(qe),
                                 atmosphere=US)
        rng = integrate_trajectory(proj, fire, kd8).range_m
        assert rng > last, f"non-monotone at QE={qe}: {rng} <= {last}"
        last = rng


def test_form_factor_sensitivity_is_monotone(kd8):
    """Increasing form factor (more drag) shortens range."""
    fire = FiringConditions(muzzle_velocity_mps=768, departure_angle_deg=20.0,
                             atmosphere=US)
    last_range = float("inf")
    for ff in (0.7, 0.85, 1.0, 1.15, 1.3):
        proj = Projectile(mass_kg=1016, caliber_mm=406,
                           form_factor=ff, drag_table="KD8")
        rng = integrate_trajectory(proj, fire, kd8).range_m
        assert rng < last_range, f"FF={ff}: range {rng} not less than last {last_range}"
        last_range = rng


def test_angle_of_fall_exceeds_angle_of_departure(kd8):
    """With drag the descending branch is always the steeper one."""
    proj = Projectile(mass_kg=1016, caliber_mm=406, form_factor=0.925, drag_table="KD8")
    for qe in (0.5, 2.0, 5.0, 15.0, 30.0, 45.0):
        fire = FiringConditions(muzzle_velocity_mps=768, departure_angle_deg=qe, atmosphere=US)
        assert integrate_trajectory(proj, fire, kd8).angle_of_fall_deg > qe


# --- 4. Form-factor / QE solvers ----------------------------------------


def test_solve_form_factor_round_trips(kd8):
    """Solve for FF that matches a target range; verify FF reproduces range."""
    proj_template = Projectile(mass_kg=1016, caliber_mm=406,
                                form_factor=1.0,  # will be overridden
                                drag_table="KD8")
    fire = FiringConditions(muzzle_velocity_mps=768, departure_angle_deg=30.0,
                             atmosphere=US)
    target = 32857.0  # m

    ff = solve_form_factor_for_range(proj_template, fire, kd8, target)
    proj_check = Projectile(mass_kg=1016, caliber_mm=406,
                             form_factor=ff, drag_table="KD8")
    rng = integrate_trajectory(proj_check, fire, kd8).range_m
    # xtol 1e-4 in FF is about 1.5 m here
    assert rng == pytest.approx(target, abs=3.0)


def test_solve_qe_round_trips(kd8):
    proj = Projectile(mass_kg=1016, caliber_mm=406,
                       form_factor=0.925, drag_table="KD8")
    fire_template = FiringConditions(muzzle_velocity_mps=768, departure_angle_deg=10.0,
                                      atmosphere=US)
    target = 25000.0  # m

    qe = solve_qe_for_range(proj, fire_template, kd8, target)
    assert qe == pytest.approx(18.9498, abs=0.002)   # low-angle solution

    fire_check = FiringConditions(muzzle_velocity_mps=768, departure_angle_deg=qe,
                                   atmosphere=US)
    rng = integrate_trajectory(proj, fire_check, kd8).range_m
    # xtol 0.001 deg is about 1 m here
    assert rng == pytest.approx(target, abs=2.0)


def test_sweep_returns_values_and_refusals_without_raising(kd8):
    proj = Projectile(mass_kg=1224.7, caliber_mm=406.4, form_factor=1.0, drag_table="KD8")
    pts = kd_sweep_v_strike_aof(proj, kd8, 762.0, US, [50.0, 20000.0, 60000.0])
    assert [p.range_yd for p in pts] == [50.0, 20000.0, 60000.0]
    # 50 yd is shorter than the shot at the bracket's lower elevation (0.05 deg)
    assert pts[0].refused and "not reachable" in pts[0].refusal_reason
    assert not pts[1].refused
    assert pts[1].vstrike_fps == pytest.approx(1720.7, abs=1.0)
    assert pts[1].aof_deg == pytest.approx(15.09, abs=0.02)
    # 60,000 yd is beyond the 45-deg shot
    assert pts[2].refused and math.isnan(pts[2].vstrike_fps)

    # a muzzle velocity above the drag table refuses every range, with the reason
    pts = kd_sweep_v_strike_aof(proj, kd8, 1600.0, US, [10000.0, 20000.0])
    assert all(p.refused and "BAD SUBSCRIPT" in p.refusal_reason for p in pts)


# --- 5. Iowa Mk 7 vs published range table -------------------------
#
# Four rows of data/range_tables/us_16in_50_mk7__ap_mk8__mv2500.csv, BuOrd
# OP 770 (range_yd, elev_deg, aof_deg, vstrike_fps; angles to two decimals).
# The form factor is fitted to the 30,000 yd row's RANGE only; the other
# rows are then predictions.
#
# What the solver can and cannot match, measured:
#   range    within 0.22 % at every row (the table's elevations are consistent
#            with KD8 at a form factor of 0.99-1.00 throughout);
#   V_strike low by 0.25 % at 10,000 yd growing to 1.6 % at 35,000 yd - a
#            constant form factor cannot match range AND velocity, so this
#            is a modelling limit, not noise;
#   AoF      within 0.34 deg at 20,000-35,000 yd, 0.03 deg at 10,000 yd.
#
# The 10,000 yd angle of fall is OP 770's 5 deg 42' (p.14). Until 2026-12-17
# the shipped table carried 5.01 there, a figure copied from NavWeaps that is
# below the row's own elevation - which no trajectory with drag can do. The
# solver gives 5.73 deg, and the listing run as text agrees.

# Iowa Mk 7 / Mk 8 AP physical parameters
_IOWA_MASS_KG = 2700 * 0.45359237      # 2700 lb
_IOWA_CALIBER_MM = 16.0 * 25.4         # 16 in
_IOWA_MV_MPS = 2500.0 * 0.3048         # 2500 fps
_YD_PER_M = 1.0 / 0.9144

_IOWA_ROWS = [
    (10000, 5.05, 5.70, 2074),
    (20000, 11.77, 14.92, 1740),
    (30000, 21.11, 28.25, 1567),
    (35000, 27.37, 36.27, 1556),
]
_IOWA_RANGE_RTOL = 0.003        # measured worst 0.22 %
_IOWA_VSTRIKE_RTOL = 0.02       # measured worst 1.6 % (systematic, see above)
_IOWA_AOF_TOL_DEG_DEFAULT = 0.45   # measured worst 0.34 deg
_IOWA_AOF_TOL_DEG: dict[int, float] = {}   # no row needs its own tolerance


@pytest.fixture
def iowa_form_factor(kd8):
    """Solve form factor against the 30-kyd reference row, return it once."""
    proj_t = Projectile(mass_kg=_IOWA_MASS_KG, caliber_mm=_IOWA_CALIBER_MM,
                         form_factor=1.0, drag_table="KD8")
    fire = FiringConditions(muzzle_velocity_mps=_IOWA_MV_MPS,
                             departure_angle_deg=21.11,
                             atmosphere=US)
    ff = solve_form_factor_for_range(proj_t, fire, kd8, 30000.0 / _YD_PER_M)
    return ff


def test_iowa_fitted_form_factor(iowa_form_factor):
    """KD8 fits the Iowa table at the 30,000 yd row with a form factor of 0.9937."""
    assert iowa_form_factor == pytest.approx(0.9937, abs=0.0005)


@pytest.mark.parametrize("range_yd,qe_deg,aof_expected,vstrike_expected", _IOWA_ROWS)
def test_iowa_cross_check_other_rows(
    kd8, iowa_form_factor, range_yd, qe_deg, aof_expected, vstrike_expected
):
    """With FF fitted to 30 kyd, the other rows' range, V_strike and AoF."""
    proj = Projectile(mass_kg=_IOWA_MASS_KG, caliber_mm=_IOWA_CALIBER_MM,
                       form_factor=iowa_form_factor, drag_table="KD8")
    fire = FiringConditions(muzzle_velocity_mps=_IOWA_MV_MPS,
                             departure_angle_deg=qe_deg,
                             atmosphere=US)
    res = integrate_trajectory(proj, fire, kd8)

    range_m_expected = range_yd / _YD_PER_M
    assert res.range_m == pytest.approx(range_m_expected, rel=_IOWA_RANGE_RTOL), (
        f"range@QE={qe_deg}: got {res.range_m:.0f} m, expected {range_m_expected:.0f} m"
    )
    aof_tol = _IOWA_AOF_TOL_DEG.get(range_yd, _IOWA_AOF_TOL_DEG_DEFAULT)
    assert res.angle_of_fall_deg == pytest.approx(aof_expected, abs=aof_tol), (
        f"AoF@QE={qe_deg}: got {res.angle_of_fall_deg:.2f} deg, expected {aof_expected} deg"
    )
    assert res.vstrike_fps == pytest.approx(vstrike_expected, rel=_IOWA_VSTRIKE_RTOL), (
        f"V_strike@QE={qe_deg}: got {res.vstrike_fps:.0f} fps, expected {vstrike_expected} fps"
    )
    # the solver's velocity is below the table's at every row (see above)
    assert res.vstrike_fps < vstrike_expected


# --- 6. Refusals: one typed exception ---------------------------------------


def test_form_factor_out_of_range_is_the_same_class():
    """Old callers catch FormFactorOutOfRange; it must catch everything."""
    assert FormFactorOutOfRange is KdOutOfRange
    assert issubclass(KdOutOfRange, ValueError)


@pytest.mark.parametrize("mv_fps", [100.0, 150.0, 200.0, 600.0, 2500.0, 4000.0])
def test_very_short_flights_land_where_they_should(kd8, mv_fps):
    """0.05 deg (the elevation solver's lower bracket) at any velocity the
    GUI accepts (100-4000 ft/s). At 100 ft/s the whole flight lasts 5 ms; it
    must come back as a flight, not as an "impact" at the launch instant."""
    proj = Projectile(mass_kg=1016, caliber_mm=406, form_factor=1.0, drag_table="KD8")
    v = mv_fps * 0.3048
    res = integrate_trajectory(
        proj, FiringConditions(muzzle_velocity_mps=v, departure_angle_deg=0.05, atmosphere=US), kd8)
    vacuum = v * v * math.sin(math.radians(0.1)) / 9.80665
    assert res.range_m == pytest.approx(vacuum, rel=4e-3)
    assert res.range_m <= vacuum
    assert res.time_of_flight_s == pytest.approx(2 * v * math.sin(math.radians(0.05)) / 9.80665, rel=4e-3)
    assert res.angle_of_fall_deg == pytest.approx(0.05, abs=2e-4)
    assert res.angle_of_fall_deg >= 0.05


@pytest.mark.parametrize("qe", [0.0, -1.0])
def test_no_flight_from_altitude_zero_at_or_below_the_horizontal(kd8, qe):
    proj = Projectile(mass_kg=1016, caliber_mm=406, form_factor=1.0, drag_table="KD8")
    fire = FiringConditions(muzzle_velocity_mps=768, departure_angle_deg=qe, atmosphere=US)
    with pytest.raises(KdOutOfRange, match="no flight"):
        integrate_trajectory(proj, fire, kd8)


def test_depressed_fire_from_a_height_is_a_flight(kd8):
    proj = Projectile(mass_kg=152, caliber_mm=203.2, form_factor=0.9, drag_table="KD8")
    fire = FiringConditions(muzzle_velocity_mps=762, departure_angle_deg=-1.0,
                            altitude_m=200.0, atmosphere=US)
    res = integrate_trajectory(proj, fire, kd8)
    assert res.max_ordinate_m == 200.0            # no vertex: the muzzle is the top
    assert res.range_m == pytest.approx(3796.37, abs=0.05)
    assert res.angle_of_fall_deg == pytest.approx(5.2225, abs=0.0005)


def test_muzzle_velocity_above_the_drag_table_is_refused(kd8):
    """KD8 ends at Mach 4.4 = 1513.6 m/s at sea level; the listing stops
    there with ?BAD SUBSCRIPT ERROR and the port refuses, not clamps."""
    proj = Projectile(mass_kg=4.0, caliber_mm=120, form_factor=1.0, drag_table="KD8")
    ok = FiringConditions(muzzle_velocity_mps=1513.0, departure_angle_deg=10.0)
    assert integrate_trajectory(proj, ok, kd8).range_m > 0
    too_fast = FiringConditions(muzzle_velocity_mps=1514.0, departure_angle_deg=10.0)
    with pytest.raises(KdOutOfRange, match="BAD SUBSCRIPT"):
        integrate_trajectory(proj, too_fast, kd8)
    # KD1 ends at Mach 3.2
    kd1 = load_drag_table("KD1")
    proj1 = Projectile(mass_kg=4.0, caliber_mm=120, form_factor=1.0, drag_table="KD1")
    with pytest.raises(KdOutOfRange, match=r"Mach 3\.2"):
        integrate_trajectory(proj1, FiringConditions(muzzle_velocity_mps=1110.0,
                                                     departure_angle_deg=10.0), kd1)


def test_fuse_and_table_mismatch(kd8, near_vacuum_table):
    proj = Projectile(mass_kg=1016, caliber_mm=406, form_factor=1.0, drag_table="KD8")
    fire = FiringConditions(muzzle_velocity_mps=768, departure_angle_deg=45.0, atmosphere=US)
    with pytest.raises(KdOutOfRange, match="did not come down"):
        integrate_trajectory(proj, fire, kd8, max_tof_s=10.0)
    # the wrong table for the projectile is a caller bug: ValueError, not a refusal
    with pytest.raises(ValueError) as exc:
        integrate_trajectory(proj, fire, near_vacuum_table)
    assert not isinstance(exc.value, KdOutOfRange)


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(mass_kg=0.0, caliber_mm=406, form_factor=1.0, drag_table="KD8"),
        dict(mass_kg=-5.0, caliber_mm=406, form_factor=1.0, drag_table="KD8"),
        dict(mass_kg=float("nan"), caliber_mm=406, form_factor=1.0, drag_table="KD8"),
        dict(mass_kg=1016, caliber_mm=0.0, form_factor=1.0, drag_table="KD8"),
        dict(mass_kg=1016, caliber_mm=406, form_factor=0.0, drag_table="KD8"),
        dict(mass_kg=1016, caliber_mm=406, form_factor=1.0, drag_table="KD8", oops=1),
    ],
)
def test_bad_projectile_is_a_typed_refusal(kwargs):
    """Not a pydantic ValidationError: callers catch one type."""
    with pytest.raises(KdOutOfRange, match="Projectile outside the KD model"):
        Projectile(**kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(muzzle_velocity_mps=0.0, departure_angle_deg=10.0),
        dict(muzzle_velocity_mps=-10.0, departure_angle_deg=10.0),
        dict(muzzle_velocity_mps=768.0, departure_angle_deg=95.0),
        dict(muzzle_velocity_mps=768.0, departure_angle_deg=10.0, altitude_m=-1.0),
        dict(muzzle_velocity_mps=768.0, departure_angle_deg=10.0, air_density_factor=0.0),
        dict(muzzle_velocity_mps=768.0, departure_angle_deg=float("inf")),
    ],
)
def test_bad_firing_conditions_are_a_typed_refusal(kwargs):
    with pytest.raises(KdOutOfRange, match="FiringConditions outside the KD model"):
        FiringConditions(**kwargs)


def test_no_upper_limit_on_mass_or_caliber(kd8):
    """The listing takes any caliber and mass (BAS:290-320). An 80 cm,
    7,100 kg shell is outside the shipped guns, not outside the model."""
    proj = Projectile(mass_kg=7100.0, caliber_mm=800.0, form_factor=1.0, drag_table="KD8")
    fire = FiringConditions(muzzle_velocity_mps=720.0, departure_angle_deg=30.0)
    res = integrate_trajectory(proj, fire, kd8)
    assert res.range_m == pytest.approx(34364.6, abs=1.0)


def test_inverse_solvers_refuse_with_the_same_type(kd8):
    proj = Projectile(mass_kg=1016, caliber_mm=406, form_factor=0.925, drag_table="KD8")
    fire = FiringConditions(muzzle_velocity_mps=768, departure_angle_deg=10.0, atmosphere=US)
    for target in (0.0, -5.0, float("nan")):
        with pytest.raises(KdOutOfRange):
            solve_qe_for_range(proj, fire, kd8, target)
        with pytest.raises(KdOutOfRange):
            solve_form_factor_for_range(proj, fire, kd8, target)
    with pytest.raises(KdOutOfRange, match="not reachable"):
        solve_qe_for_range(proj, fire, kd8, 60000.0)      # beyond the 45-deg shot
    with pytest.raises(KdOutOfRange, match="not reachable"):
        solve_qe_for_range(proj, fire, kd8, 50.0)         # short of the 0.05-deg shot
    with pytest.raises(KdOutOfRange, match="not bracketed"):
        solve_form_factor_for_range(proj, fire, kd8, 30000.0)   # no FF in 0.5-2.0 does this


def test_the_gui_path_raises_nothing_but_kd_out_of_range(kd8):
    """What gui/calc_view.py does for one estimate (build the inputs, solve
    the elevation, fly the shot), over the whole range of its manual-MV and
    range spin boxes. Every outcome is a result or a KdOutOfRange."""
    answers = refusals = 0
    for mass_kg, caliber_mm in ((1224.7, 406.4), (45.5, 149.1), (7100.0, 800.0)):
        for mv_fps in (100.0, 175.0, 1000.0, 2500.0, 3150.0, 4000.0):
            for range_yd in (0.0, 50.0, 1000.0, 20000.0, 45000.0, 60000.0):
                try:
                    proj = Projectile(mass_kg=mass_kg, caliber_mm=caliber_mm,
                                      form_factor=1.0, drag_table="KD8")
                    template = FiringConditions(
                        muzzle_velocity_mps=mv_fps / 3.280839895013123,
                        departure_angle_deg=10.0, atmosphere=AtmosphereModel.ICAO)
                    qe = solve_qe_for_range(proj, template, kd8, range_yd * 0.9144)
                    res = integrate_trajectory(
                        proj,
                        FiringConditions(muzzle_velocity_mps=template.muzzle_velocity_mps,
                                         departure_angle_deg=qe,
                                         atmosphere=AtmosphereModel.ICAO),
                        kd8)
                except KdOutOfRange:
                    refusals += 1
                    continue
                answers += 1
                assert res.range_yd == pytest.approx(range_yd, abs=max(3.0, 2e-4 * range_yd))
                assert 0.0 < res.angle_of_fall_deg < 90.0
                assert 0.0 < res.vstrike_fps < mv_fps
    assert answers >= 30 and refusals >= 60      # 39 and 69 when written


# --- 7. Maximum ordinate (a port addition) against the listing's step table ----


@pytest.mark.parametrize(
    "VO,LD,DS,M,FF,PW,atmosphere",
    [
        (768.0, 30.0, 406.0, 1016.0, 0.925, 1, AtmosphereModel.US_PRE_1945),
        (762.0, 21.11, 406.4, 1224.7, 0.92, 3, AtmosphereModel.ICAO),
        (749.0, 25.0, 381.0, 879.0, 0.95, 2, AtmosphereModel.BRITISH),
    ],
)
def test_max_ordinate_matches_the_listings_step_table(kd8, VO, LD, DS, M, FF, PW, atmosphere):
    """The listing prints no maximum ordinate, only HEIGHT at every interval
    (BAS:760, rounded to 0.1 m). The highest of those, at a 0.02 s interval,
    is the reference: the solver's vertex must sit within 0.03 % of it (the
    listing's step error at this interval, plus its 0.1 m rounding)."""
    it = run_listing(VO=VO, LD=LD, DS=DS, M=M, FF=FF, I=0.02, PW=PW)
    heights = [float(r[2]) for r in (ln.split() for ln in it.out if re.match(r"^[0-9.]", ln))
               if len(r) == 5]
    res = integrate_trajectory(
        Projectile(mass_kg=M, caliber_mm=DS, form_factor=FF, drag_table="KD8"),
        FiringConditions(muzzle_velocity_mps=VO, departure_angle_deg=LD, atmosphere=atmosphere),
        kd8)
    assert res.max_ordinate_m == pytest.approx(max(heights), rel=3e-4)


def test_max_ordinate_with_drag_is_below_vacuum(kd8):
    proj = Projectile(mass_kg=1000, caliber_mm=400,
                       form_factor=1.0, drag_table="KD8")
    fire = FiringConditions(muzzle_velocity_mps=300, departure_angle_deg=30.0,
                             atmosphere=US)
    res = integrate_trajectory(proj, fire, kd8)
    vy0 = 300.0 * math.sin(math.radians(30.0))
    vacuum_max_ord = (vy0 ** 2) / (2 * gravity_mps2(0.0))
    assert res.max_ordinate_m == pytest.approx(1099.04, abs=0.05)
    assert res.max_ordinate_m == pytest.approx(0.958 * vacuum_max_ord, rel=1e-3)


# --- 8. tools/fit_form_factor.py ------------------------------------------------


@pytest.fixture(scope="module")
def fit_tool():
    spec = importlib.util.spec_from_file_location(
        "fit_form_factor", REPO_ROOT / "tools" / "fit_form_factor.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _stub_registry(rows, *, nation="UK", weight_kg=879.0, caliber_mm=381.0, mv_fps=2458.0):
    """A one-gun, one-table registry shaped like alpheidae.data.registry's.

    The tool is tested on rows written out here, not on data/range_tables/,
    so that correcting or extending a shipped table cannot change what
    these tests mean.
    """
    shell = SimpleNamespace(weight_kg=weight_kg, type=SimpleNamespace(value="APCBC"))
    gun = SimpleNamespace(nation=nation, name="stub gun", caliber_mm=caliber_mm)
    table = SimpleNamespace(gun_id="G", shell_id="S", mv_fps=mv_fps, rows=[
        SimpleNamespace(range_yd=r, elev_deg=e) for r, e in rows])
    return SimpleNamespace(range_tables={"T": table}, guns={"G": gun},
                           shell=lambda gun_id, shell_id: shell)


def test_fit_tool_names_the_rows_that_define_no_form_factor(fit_tool):
    reason = fit_tool.unfittable_row_reason
    assert reason(20000.0, 11.77) is None
    assert "no elev_deg" in reason(20000.0, None)
    # the muzzle row some tables carry: every form factor "fits" it
    assert "muzzle row" in reason(0.0, 0.0)
    assert "not above 0" in reason(5000.0, 0.0)


def test_fit_tool_reports_no_fit_for_a_table_with_only_a_muzzle_elevation(
    fit_tool, capsys, monkeypatch
):
    """A table whose only elevation is on its range-0 row (two shipped tables
    were like this when the test was written). The tool used to print
    "median FF = 0.5000, scatter = 0.00%" for them - the lower end of the
    search bracket, i.e. a number it made up."""
    monkeypatch.setattr(
        fit_tool, "load_all",
        lambda: _stub_registry([(0.0, 0.0), (10000.0, None), (20000.0, None)]))
    summary = fit_tool.fit_one_table("T")
    assert summary["median_ff"] is None and summary["scatter_pct"] is None
    assert [r["form_factor"] for r in summary["rows"]] == [None, None, None]
    assert "muzzle row" in summary["rows"][0]["skipped_reason"]
    assert "no elev_deg" in summary["rows"][1]["skipped_reason"]
    fit_tool._print_report(summary)
    out = capsys.readouterr().out
    assert "no row of this table defines a form factor" in out
    assert "median FF" not in out


def test_fit_tool_fits_the_rows_that_can_be_fitted(fit_tool, monkeypatch):
    """Muzzle row skipped, an unreachable row skipped with the solver's
    reason, and a real row fitted - the median is over fitted rows only."""
    # 15 in, 879 kg, 2458 ft/s, British density, 20 deg at FF 1.0: take the
    # range that shot reaches as the "published" range -> the fit must return
    # FF 1.0. A row asking for 5,000 yd at 20 deg cannot be met by any FF in
    # the bracket.
    kd8 = load_drag_table("KD8")
    fire = FiringConditions(muzzle_velocity_mps=2458.0 / 3.280839895013123,
                            departure_angle_deg=20.0, atmosphere=AtmosphereModel.BRITISH)
    proj = Projectile(mass_kg=879.0, caliber_mm=381.0, form_factor=1.0, drag_table="KD8")
    range_yd = integrate_trajectory(proj, fire, kd8).range_yd
    monkeypatch.setattr(
        fit_tool, "load_all",
        lambda: _stub_registry([(0.0, 0.0), (5000.0, 20.0), (range_yd, 20.0)]))
    summary = fit_tool.fit_one_table("T")
    ffs = [r["form_factor"] for r in summary["rows"]]
    assert ffs[0] is None and ffs[1] is None
    assert "not bracketed" in summary["rows"][1]["skipped_reason"]
    assert ffs[2] == pytest.approx(1.0, abs=2e-4)
    assert summary["median_ff"] == pytest.approx(1.0, abs=2e-4)
    assert summary["scatter_pct"] == 0.0


def test_fit_tool_iowa_nine_row_headline(fit_tool, monkeypatch):
    """The figure quoted in the v1.7 documents - "Iowa fits at FF = 0.99 with
    3.09 % scatter" - reproduced from the nine (range, elevation) pairs the
    Iowa table had then: 16"/50, 2,700 lb, 2,500 ft/s, KD8, US pre-1945
    density -> median form factor 0.9944, spread (max - min) / median =
    3.09 %.

    (The shipped table has since been replaced by a 27-row one with
    four-decimal elevations; on that the tool gives a median of 0.9919, and
    0.985-1.009 for every row from 4,000 yd out.)
    """
    rows = [(5000, 2.36), (10000, 5.05), (15000, 8.16), (20000, 11.77), (25000, 16.03),
            (30000, 21.11), (35000, 27.37), (40000, 36.08), (42345, 45.00)]
    monkeypatch.setattr(
        fit_tool, "load_all",
        lambda: _stub_registry(rows, nation="US", weight_kg=_IOWA_MASS_KG,
                               caliber_mm=_IOWA_CALIBER_MM, mv_fps=2500.0))
    summary = fit_tool.fit_one_table("T")
    ffs = [r["form_factor"] for r in summary["rows"]]
    assert all(ff is not None for ff in ffs)
    assert ffs[0] == pytest.approx(1.0177, abs=0.0005)      # 5,000 yd: the highest
    assert ffs[3] == pytest.approx(0.9870, abs=0.0005)      # 20,000 yd: the lowest
    assert summary["atmosphere"] == "us_pre_1945"
    assert summary["median_ff"] == pytest.approx(0.9944, abs=0.0003)
    assert summary["scatter_pct"] == pytest.approx(3.09, abs=0.05)
