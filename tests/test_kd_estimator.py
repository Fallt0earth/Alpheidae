"""`alpheidae.ballistics.kd.estimate_at_range` - the one call a GUI makes when
no range table covers a shot.

The trajectory physics is tested elsewhere (test_kd_jurens_parity.py,
test_kd_solver.py). Here: that the entry point holds the estimator's
modelling choices, converts units correctly, is the same thing as doing the
steps by hand, and refuses with one exception type.
"""

from __future__ import annotations

import math

import pytest

from alpheidae.ballistics.kd import (
    DEFAULT_DRAG_TABLE,
    DEFAULT_FORM_FACTOR,
    AtmosphereModel,
    FiringConditions,
    KdEstimate,
    KdOutOfRange,
    Projectile,
    atmosphere_for_nation,
    estimate_at_range,
    estimate_sweep,
    integrate_trajectory,
    kd_sweep_v_strike_aof,
    load_drag_table,
    solve_qe_for_range,
)

# Iowa 16"/50: 2,700 lb, 16 in, 2,500 ft/s
_IOWA = dict(caliber_mm=406.4, mass_kg=1224.7, mv_fps=2500.0, nation="US")


def test_defaults_are_kd8_at_form_factor_one():
    """The estimator is uncalibrated by default, and says so in its result."""
    assert DEFAULT_DRAG_TABLE == "KD8"
    assert DEFAULT_FORM_FACTOR == 1.0
    est = estimate_at_range(**_IOWA, range_yd=20000.0)
    assert isinstance(est, KdEstimate)
    assert (est.drag_table, est.form_factor) == ("KD8", 1.0)
    assert est.atmosphere is AtmosphereModel.US_PRE_1945
    assert (est.range_yd, est.mv_fps) == (20000.0, 2500.0)


@pytest.mark.parametrize(
    "nation,expected",
    [
        ("US", AtmosphereModel.US_PRE_1945),
        ("us", AtmosphereModel.US_PRE_1945),
        ("UK", AtmosphereModel.BRITISH),
        ("BR", AtmosphereModel.BRITISH),
        ("DE", AtmosphereModel.ICAO),
        ("JP", AtmosphereModel.ICAO),
        ("", AtmosphereModel.ICAO),
        (None, AtmosphereModel.ICAO),
    ],
)
def test_atmosphere_by_nation(nation, expected):
    assert atmosphere_for_nation(nation) is expected


def test_iowa_at_20000_yd():
    """KD8, FF 1.0, US density: elevation 11.82 deg, 1,721 ft/s, 15.09 deg,
    29.7 s, 3,549 ft. (The published table: 11.78 deg, 1,740 ft/s, 14.92 deg,
    29.59 s, 3,530 ft - the estimate is 19 ft/s low here.)"""
    est = estimate_at_range(**_IOWA, range_yd=20000.0)
    assert est.elevation_deg == pytest.approx(11.817, abs=0.002)
    assert est.vstrike_fps == pytest.approx(1720.7, abs=0.5)
    assert est.aof_deg == pytest.approx(15.092, abs=0.005)
    assert est.time_of_flight_s == pytest.approx(29.71, abs=0.01)
    assert est.max_ord_ft == pytest.approx(3549, abs=2)
    # the shot flown lands at the range asked for (elevation solved to 0.001 deg)
    assert est.trajectory.range_yd == pytest.approx(20000.0, abs=2.0)


def test_same_as_doing_the_steps_by_hand():
    """Units: ft/s -> m/s by 0.3048, yd -> m by 0.9144. Then solve, then fly."""
    est = estimate_at_range(caliber_mm=283.0, mass_kg=330.0, mv_fps=2920.0,
                            range_yd=25000.0, nation="DE")
    kd8 = load_drag_table("KD8")
    proj = Projectile(mass_kg=330.0, caliber_mm=283.0, form_factor=1.0, drag_table="KD8")
    template = FiringConditions(muzzle_velocity_mps=2920.0 * 0.3048,
                                departure_angle_deg=5.0, atmosphere=AtmosphereModel.ICAO)
    qe = solve_qe_for_range(proj, template, kd8, 25000.0 * 0.9144)
    traj = integrate_trajectory(
        proj, FiringConditions(muzzle_velocity_mps=2920.0 * 0.3048, departure_angle_deg=qe,
                               atmosphere=AtmosphereModel.ICAO), kd8)
    assert est.elevation_deg == qe
    assert est.trajectory == traj
    assert est.vstrike_fps == traj.vstrike_fps and est.aof_deg == traj.angle_of_fall_deg


def test_agrees_with_the_chart_sweep():
    est = estimate_at_range(**_IOWA, range_yd=30000.0)
    (pt,) = kd_sweep_v_strike_aof(
        Projectile(mass_kg=1224.7, caliber_mm=406.4, form_factor=1.0, drag_table="KD8"),
        load_drag_table("KD8"), 2500.0 * 0.3048, AtmosphereModel.US_PRE_1945, [30000.0])
    assert not pt.refused
    assert est.vstrike_fps == pytest.approx(pt.vstrike_fps, rel=1e-12)
    assert est.aof_deg == pytest.approx(pt.aof_deg, rel=1e-12)


def test_overrides():
    base = estimate_at_range(**_IOWA, range_yd=20000.0)
    icao = estimate_at_range(**_IOWA, range_yd=20000.0, atmosphere=AtmosphereModel.ICAO)
    assert icao.atmosphere is AtmosphereModel.ICAO          # overrides the nation
    assert icao.vstrike_fps != base.vstrike_fps
    slick = estimate_at_range(**_IOWA, range_yd=20000.0, form_factor=0.9)
    assert slick.form_factor == 0.9
    assert slick.vstrike_fps > base.vstrike_fps             # less drag, more velocity
    kd7 = estimate_at_range(**_IOWA, range_yd=20000.0, drag_table="kd7")
    assert kd7.drag_table == "KD7"


@pytest.mark.parametrize(
    "kwargs,match",
    [
        (dict(mv_fps=None), "no muzzle velocity"),
        (dict(mv_fps=0.0), "FiringConditions outside the KD model"),
        (dict(mass_kg=0.0), "Projectile outside the KD model"),
        (dict(caliber_mm=-1.0), "Projectile outside the KD model"),
        (dict(range_yd=0.0), "greater than zero"),
        (dict(range_yd=50.0), "not reachable"),            # short of the 0.05-deg shot
        (dict(range_yd=60000.0), "not reachable"),         # beyond the 45-deg shot
        (dict(mv_fps=5000.0), "BAD SUBSCRIPT"),            # Mach 4.43 > KD8's 4.4
        (dict(drag_table="KD99"), "not found"),
    ],
)
def test_every_refusal_is_kd_out_of_range(kwargs, match):
    args = {**_IOWA, "range_yd": 20000.0, **kwargs}
    with pytest.raises(KdOutOfRange, match=match):
        estimate_at_range(**args)


def test_fast_cruiser_gun_goes_through_the_kd8_hole():
    """German 15 cm/60 at 3,150 ft/s (Mach 2.79): the estimate uses the
    listing's KD8 arrays, unassigned slots and all. 10,000 yd: 1,598 ft/s
    and 6.91 deg (the article-filled table would have given 1,580 and 7.05)."""
    est = estimate_at_range(caliber_mm=149.1, mass_kg=45.5, mv_fps=3150.0,
                            range_yd=10000.0, nation="DE")
    assert est.vstrike_fps == pytest.approx(1597.8, abs=0.5)
    assert est.aof_deg == pytest.approx(6.91, abs=0.01)


def test_sweep_is_estimate_at_range_point_by_point():
    """The chart's samples are the single-shot estimate at each range - same
    table, form factor and density law - and a refused range is a refused
    sample with its reason, not an exception."""
    ranges = [50.0, 10000.0, 20000.0, 30000.0, 60000.0]
    pts = estimate_sweep(**_IOWA, ranges_yd=ranges)
    assert [p.range_yd for p in pts] == ranges
    assert [p.refused for p in pts] == [True, False, False, False, True]
    for p in pts[1:4]:
        est = estimate_at_range(**_IOWA, range_yd=p.range_yd)
        assert (p.vstrike_fps, p.aof_deg) == (est.vstrike_fps, est.aof_deg)
        assert p.refusal_reason is None
    for p in (pts[0], pts[4]):
        assert math.isnan(p.vstrike_fps) and math.isnan(p.aof_deg)
        assert "not reachable" in p.refusal_reason


def test_sweep_never_raises_for_inputs_the_estimator_refuses():
    for bad in (dict(mv_fps=None), dict(mass_kg=0.0), dict(mv_fps=5000.0), dict(drag_table="KD99")):
        pts = estimate_sweep(**{**_IOWA, **bad}, ranges_yd=[10000.0, 20000.0])
        assert len(pts) == 2 and all(p.refused and p.refusal_reason for p in pts)
