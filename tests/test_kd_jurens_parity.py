"""The product solver (scipy RK45) against Jurens's own program.

"Jurens's own program" here is tests/kd_reference/jurens_3pass.py, a
transcription of Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS
whose outputs for seventeen scenarios are frozen under
tests/fixtures/kd_solver/. That transcription is itself checked against the
listing executed as text in tests/test_kd_bas_verbatim.py, and it reads its
drag arrays from the listing, not from data/drag_tables/ - so a mistake in
the shipped tables or in the product's lookup shows up here as a
difference rather than cancelling out.

WHAT AGREEMENT TO EXPECT, AND WHY (read before changing a tolerance)

The product solver does not step the way the listing does. The listing's
three-pass predictor-corrector is first-order in its interval I; the
product solver is its I -> 0 limit. So:

* Fixtures of class "fixed_interval" (IC$ = "N", I = 0.05 s). The listing
  is high in range by 0.001-0.041 % at this interval (worst: a light shell
  at high elevation), and within 0.008 % in velocity, 0.005 deg in angle of
  fall and 0.025 % in time. Gate: 0.1 % / 0.1 % / 0.05 deg / 0.1 %.
  A failure here is not integrator noise.

* The same fixtures with the step error removed. Running the listing at
  I = 0.02 and 0.01 s and extrapolating to I = 0 leaves agreement to 1 part
  in 10^6 (solver at rtol 1e-10) wherever the drag curve is continuous.
  This is the sharp test that the two integrate the SAME equations.

* Fixtures of class "auto_set" (IC$ = "Y"): the three published runs. Here
  the listing stretches I to seconds and its results sit 0.4-1.0 % high in
  range. The product solver is NOT expected to reproduce them, and no
  tolerance is widened to pretend it does: the gap is asserted as a gap.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from alpheidae.ballistics.kd import (
    AtmosphereModel,
    FiringConditions,
    Projectile,
    integrate_trajectory,
    load_drag_table,
)
from tests.kd_reference.jurens_3pass import SCENARIOS, bas_printed, run_scenario

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "kd_solver"

# Fixed-interval gate - see module docstring before touching these.
RANGE_RTOL = 0.001      # +/-0.1 %   (observed worst 0.041 %)
VSTRIKE_RTOL = 0.001    # +/-0.1 %   (observed worst 0.008 %)
AOF_ATOL_DEG = 0.05     # +/-0.05 deg (observed worst 0.005 deg)
TOF_RTOL = 0.001        # +/-0.1 %   (observed worst 0.025 %)

_FIXTURES = {
    p.stem.removeprefix("jurens_3pass_"): json.loads(p.read_text(encoding="utf-8"))
    for p in sorted(FIXTURES_DIR.glob("jurens_3pass_*.json"))
}
_FIXED = [f for f in _FIXTURES.values() if f["class"] == "fixed_interval"]
_AUTO = [f for f in _FIXTURES.values() if f["class"] == "auto_set"]


def _ids(fixtures):
    return [f["name"] for f in fixtures]


def _fly(inp: dict, **kw):
    proj = Projectile(
        mass_kg=inp["mass_kg"],
        caliber_mm=inp["caliber_mm"],
        form_factor=inp["form_factor"],
        drag_table=inp["drag_table"],
    )
    fire = FiringConditions(
        muzzle_velocity_mps=inp["muzzle_velocity_mps"],
        departure_angle_deg=inp["departure_angle_deg"],
        altitude_m=inp["altitude_m"],
        atmosphere=AtmosphereModel(inp["atmosphere"]),
        air_density_factor=inp["air_density_factor"],
    )
    return integrate_trajectory(proj, fire, load_drag_table(inp["drag_table"]), **kw)


def _muzzle_mach(inp: dict) -> float:
    return inp["muzzle_velocity_mps"] / (344 - 0.004 * inp["altitude_m"])   # BAS:890, 930


# ----- the corpus ------------------------------------------------------------


def test_fixture_corpus_is_the_scenario_list():
    """One fixture per scenario, nothing stale (regenerate with
    `.venv/Scripts/python.exe tests/kd_reference/jurens_3pass.py`)."""
    assert set(_FIXTURES) == {s["name"] for s in SCENARIOS}


def test_fixture_corpus_covers_what_it_claims_to():
    inputs = [f["inputs"] for f in _FIXED]
    machs = [_muzzle_mach(i) for i in inputs if i["drag_table"] == "KD8"]
    # KD8 through the listing's unassigned slots (Mach 2.5-2.75): one shot
    # that starts inside the band and one that starts above it
    assert any(2.5 < m <= 2.75 for m in machs)
    assert any(m > 2.75 for m in machs)
    assert {i["atmosphere"] for i in inputs} == {"us_pre_1945", "british", "icao"}
    assert {i["drag_table"] for i in inputs} == {"KD1", "KD7", "KD8"}
    assert any(i["air_density_factor"] != 1.0 for i in inputs)
    assert any(i["altitude_m"] > 0.0 for i in inputs)
    assert any(i["departure_angle_deg"] < 0.0 for i in inputs)
    assert all(not i["auto_set"] and i["integration_interval_s"] == 0.05 for i in inputs)
    assert len(_AUTO) == 3 and all(f["inputs"]["auto_set"] for f in _AUTO)
    assert all(f["inputs"]["error_tolerance_mps"] is not None for f in _AUTO)


@pytest.mark.parametrize("fixture", list(_FIXTURES.values()), ids=_ids(_FIXTURES.values()))
def test_fixtures_are_fresh(fixture: dict):
    """Freshness guard ONLY: re-running the transcription on the stored
    inputs reproduces the stored values. This compares the reference with
    itself and validates nothing; it catches a fixture left stale after an
    edit to the transcription or to the article-table fragments."""
    res = run_scenario(fixture["inputs"])
    exp = fixture["expected"]
    assert res.range_m == pytest.approx(exp["range_m"], rel=1e-12)
    assert res.vstrike_mps == pytest.approx(exp["vstrike_mps"], rel=1e-12)
    assert res.aof_deg == pytest.approx(exp["aof_deg"], rel=1e-12)
    assert res.tof_s == pytest.approx(exp["tof_s"], rel=1e-12)
    assert bas_printed(res) == fixture["bas_printed"]


# ----- fixed interval: +/-0.1 % ----------------------------------------------------


@pytest.mark.parametrize("fixture", _FIXED, ids=_ids(_FIXED))
def test_product_solver_vs_listing_at_fixed_interval(fixture: dict):
    """RK45 against the listing run at I = 0.05 s, on identical inputs."""
    inp = fixture["inputs"]
    exp = fixture["expected"]
    res = _fly(inp)

    assert res.range_m == pytest.approx(exp["range_m"], rel=RANGE_RTOL), (
        f"range: RK45 {res.range_m:.1f} m vs listing {exp['range_m']:.1f} m "
        f"({(res.range_m / exp['range_m'] - 1) * 100:+.3f}%)"
    )
    assert res.impact_velocity_mps == pytest.approx(
        exp["vstrike_mps"], rel=VSTRIKE_RTOL
    ), (
        f"V_strike: RK45 {res.impact_velocity_mps:.2f} m/s vs listing "
        f"{exp['vstrike_mps']:.2f} m/s "
        f"({(res.impact_velocity_mps / exp['vstrike_mps'] - 1) * 100:+.3f}%)"
    )
    assert res.angle_of_fall_deg == pytest.approx(
        exp["aof_deg"], abs=AOF_ATOL_DEG
    ), (
        f"AoF: RK45 {res.angle_of_fall_deg:.3f} deg vs listing "
        f"{exp['aof_deg']:.3f} deg"
    )
    assert res.time_of_flight_s == pytest.approx(exp["tof_s"], rel=TOF_RTOL), (
        f"ToF: RK45 {res.time_of_flight_s:.3f} s vs listing {exp['tof_s']:.3f} s "
        f"({(res.time_of_flight_s / exp['tof_s'] - 1) * 100:+.3f}%)"
    )
    # The listing's step error has a sign: at a fixed interval it never
    # falls short of the converged range by more than rounding.
    assert res.range_m <= exp["range_m"] * (1 + 1e-5)


# ----- step error removed: the same differential equations ----------------------------


@pytest.mark.parametrize("fixture", _FIXED, ids=_ids(_FIXED))
def test_listing_scheme_converges_to_the_product_solver(fixture: dict):
    """The listing at I = 0.02 and 0.01 s, extrapolated to I = 0, against RK45.

    The listing's error is proportional to I, so 2*R(0.01) - R(0.02) removes
    it. What is left is the difference between the two sets of equations -
    and it is nil: 1 part in 10^6 with the solver at tight tolerance, 2 in
    10^5 at its default tolerance.

    Exception, stated rather than hidden: KD8 shots that start above Mach
    2.5 cross the step in the listing's drag curve (0.0946 -> 0.111 at Mach
    2.5, from the unassigned slots 37-40). The interval in which the listing
    happens to cross it makes its error jump about instead of shrinking
    smoothly, so the extrapolation is only good to 2 parts in 10^4 there.
    """
    inp = fixture["inputs"]
    a = run_scenario({**inp, "integration_interval_s": 0.02})
    b = run_scenario({**inp, "integration_interval_s": 0.01})
    lim_range = 2 * b.range_m - a.range_m
    lim_v = 2 * b.vstrike_mps - a.vstrike_mps
    lim_aof = 2 * b.aof_deg - a.aof_deg
    lim_tof = 2 * b.tof_s - a.tof_s

    crosses_step = inp["drag_table"] == "KD8" and _muzzle_mach(inp) > 2.5
    for tol, rel, aof_abs in (
        (1e-10, 2e-4 if crosses_step else 1e-6, 1e-3 if crosses_step else 1e-5),
        (1e-7, 2e-4 if crosses_step else 2e-5, 1e-3 if crosses_step else 5e-4),
    ):
        res = _fly(inp, rtol=tol, atol=tol)
        assert res.range_m == pytest.approx(lim_range, rel=rel), f"range at tol {tol}"
        assert res.impact_velocity_mps == pytest.approx(lim_v, rel=rel), f"V at tol {tol}"
        assert res.angle_of_fall_deg == pytest.approx(lim_aof, abs=aof_abs), f"AoF at tol {tol}"
        assert res.time_of_flight_s == pytest.approx(lim_tof, rel=rel), f"ToF at tol {tol}"


# ----- auto-set intervals: a stated gap, not a match ------------------------------------


@pytest.mark.parametrize("fixture", _AUTO, ids=_ids(_AUTO))
def test_product_solver_differs_from_auto_set_runs_by_the_listings_step_error(fixture: dict):
    """With IC$ = "Y" the listing's interval grows to seconds, and its
    first-order error with it. For the three published runs the listing's
    range is 0.40 %, 0.55 % and 0.98 % above the product solver's, its
    striking velocity 0.07-0.40 % below and its time of flight 0.25-0.54 %
    above. The product solver is the converged answer to the same equations
    (previous test); it does not reproduce these and is not meant to.

    The bands below are that measured gap with room either side. A result
    INSIDE 0.1 % of an auto-set run would be as wrong as one 2 % away.
    """
    inp = fixture["inputs"]
    exp = fixture["expected"]
    res = _fly(inp)
    d_range = res.range_m / exp["range_m"] - 1
    d_v = res.impact_velocity_mps / exp["vstrike_mps"] - 1
    d_tof = res.time_of_flight_s / exp["tof_s"] - 1
    d_aof = res.angle_of_fall_deg - exp["aof_deg"]
    assert -0.012 < d_range < -0.003, f"range gap {d_range * 100:+.3f}%"
    assert 0.0005 < d_v < 0.005, f"V_strike gap {d_v * 100:+.3f}%"
    assert -0.007 < d_tof < -0.002, f"ToF gap {d_tof * 100:+.3f}%"
    assert -0.08 < d_aof < 0.0, f"AoF gap {d_aof:+.4f} deg"
