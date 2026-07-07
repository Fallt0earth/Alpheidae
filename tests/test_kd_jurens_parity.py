"""KD-solver parity vs a direct transcription of Jurens's 1984 BAS integrator.

Implements the harness planned in Docs/exterior_ballistics_provenance.md §6.

tests/kd_reference/jurens_3pass.py is a line-cited Python transcription of
the three-pass predictor-corrector in Docs/Jurens_Ballistics/
Ballistics_Jurens_1984_Original.BAS (labels 720-2160), quirks included.
Its outputs for six naval-envelope scenarios are frozen as JSON fixtures
under tests/fixtures/kd_solver/jurens_3pass_*.json. This module checks that
the product solver (`alpheidae.ballistics.kd.kd_solver`, scipy RK45) agrees
with the BAS scheme on identical inputs — closing the gap where the only
cross-check against Jurens's own algorithm was the single forum-sourced
Colorado regression in test_kd_solver.py.

Tolerance rationale (FAIL LOUDLY — read before loosening):
    The §6 plan budgeted ~0.5% range / ~1% V_strike / ~0.5 deg AoF for
    RK45-vs-three-pass method differences. Observed agreement at the
    fixtures' fixed 0.05 s interval is far better (worst case across the
    six scenarios: 0.031% range, 0.006% V_strike, 0.003 deg AoF,
    0.018% ToF), so the gates below are set ~3-15x above observed:

        range   +/-0.1%     V_strike  +/-0.1%
        AoF     +/-0.05 deg ToF       +/-0.1%

    At these margins a failure canNOT be integrator method noise — it
    means a genuine port divergence (an atmosphere constant, the
    retardation formula, a unit conversion, a drag-table edit). Do not
    loosen these tolerances to make a failure pass; investigate the
    divergence and report it. Anything needing looser than the original
    ~0.5-1% plan budget (let alone 2%) is a real bug in one of the two
    implementations.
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
from tests.kd_reference.jurens_3pass import run_scenario

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "kd_solver"

# Tolerances — see module docstring before touching these.
RANGE_RTOL = 0.001      # +/-0.1 %
VSTRIKE_RTOL = 0.001    # +/-0.1 %
AOF_ATOL_DEG = 0.05     # +/-0.05 deg
TOF_RTOL = 0.001        # +/-0.1 %

_FIXTURE_PATHS = sorted(FIXTURES_DIR.glob("jurens_3pass_*.json"))


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _fixture_params():
    return [
        pytest.param(_load(p), id=p.stem.removeprefix("jurens_3pass_"))
        for p in _FIXTURE_PATHS
    ]


def test_fixture_corpus_present():
    """Guard: the six-scenario corpus must exist (regenerate via
    `.venv/Scripts/python.exe tests/kd_reference/jurens_3pass.py`)."""
    assert len(_FIXTURE_PATHS) >= 6, (
        f"expected >= 6 jurens_3pass_*.json fixtures in {FIXTURES_DIR}, "
        f"found {len(_FIXTURE_PATHS)}"
    )


@pytest.mark.parametrize("fixture", _fixture_params())
def test_kd_solver_parity_vs_jurens_3pass(fixture: dict):
    """RK45 product solver reproduces the BAS three-pass scheme's terminal
    conditions on identical inputs, within method-difference tolerances."""
    inp = fixture["inputs"]
    exp = fixture["expected"]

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
    res = integrate_trajectory(proj, fire, load_drag_table(inp["drag_table"]))

    assert res.range_m == pytest.approx(exp["range_m"], rel=RANGE_RTOL), (
        f"range: RK45 {res.range_m:.1f} m vs BAS 3-pass {exp['range_m']:.1f} m "
        f"({(res.range_m / exp['range_m'] - 1) * 100:+.3f}%)"
    )
    assert res.impact_velocity_mps == pytest.approx(
        exp["vstrike_mps"], rel=VSTRIKE_RTOL
    ), (
        f"V_strike: RK45 {res.impact_velocity_mps:.2f} m/s vs BAS 3-pass "
        f"{exp['vstrike_mps']:.2f} m/s "
        f"({(res.impact_velocity_mps / exp['vstrike_mps'] - 1) * 100:+.3f}%)"
    )
    assert res.angle_of_fall_deg == pytest.approx(
        exp["aof_deg"], abs=AOF_ATOL_DEG
    ), (
        f"AoF: RK45 {res.angle_of_fall_deg:.3f} deg vs BAS 3-pass "
        f"{exp['aof_deg']:.3f} deg"
    )
    assert res.time_of_flight_s == pytest.approx(exp["tof_s"], rel=TOF_RTOL), (
        f"ToF: RK45 {res.time_of_flight_s:.3f} s vs BAS 3-pass "
        f"{exp['tof_s']:.3f} s "
        f"({(res.time_of_flight_s / exp['tof_s'] - 1) * 100:+.3f}%)"
    )


@pytest.mark.parametrize("fixture", _fixture_params())
def test_fixtures_reproduce_from_transcription(fixture: dict):
    """Freshness guard: re-running the BAS transcription live on the stored
    inputs must reproduce the stored expected values (bitwise, modulo JSON
    float round-trip). Catches stale fixtures after edits to the
    transcription or the shipped drag-table CSVs."""
    res = run_scenario(fixture["inputs"])
    exp = fixture["expected"]
    assert res.range_m == pytest.approx(exp["range_m"], rel=1e-12)
    assert res.vstrike_mps == pytest.approx(exp["vstrike_mps"], rel=1e-12)
    assert res.aof_deg == pytest.approx(exp["aof_deg"], rel=1e-12)
    assert res.tof_s == pytest.approx(exp["tof_s"], rel=1e-12)
