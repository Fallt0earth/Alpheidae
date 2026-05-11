"""Atmosphere model tests — sea-level identity, monotonicity, BAS-line parity."""

from __future__ import annotations

import math

import pytest

from alpheidae.ballistics.kd.atmosphere import (
    SEA_LEVEL_DENSITY_KG_M3,
    deg_to_rad,
    density_factor,
    gravity_mps2,
    rad_to_deg,
    sound_speed_mps,
)
from alpheidae.ballistics.kd.models import AtmosphereModel


def test_sea_level_density_constant_matches_jurens():
    # BAS:230 — DF = 1.2250 (kg/m^3).
    assert SEA_LEVEL_DENSITY_KG_M3 == pytest.approx(1.2250)


def test_gravity_at_sea_level():
    # BAS:880 — G = 9.80665 - 3.0665e-6 * y; at y=0 → 9.80665
    assert gravity_mps2(0.0) == pytest.approx(9.80665)


def test_gravity_decreases_with_altitude():
    # 5 km up: ~ 9.80665 - 3.0665e-6 * 5000 = 9.79132
    g5km = gravity_mps2(5000.0)
    assert g5km == pytest.approx(9.80665 - 3.0665e-6 * 5000)
    assert g5km < gravity_mps2(0.0)


def test_sound_speed_at_sea_level():
    # BAS:890 — CS = 344 - 0.004 * AO
    assert sound_speed_mps(0.0) == pytest.approx(344.0)


def test_sound_speed_decreases_with_altitude():
    assert sound_speed_mps(10000.0) == pytest.approx(344.0 - 40.0)


@pytest.mark.parametrize("model", list(AtmosphereModel))
def test_density_factor_unity_at_sea_level(model: AtmosphereModel):
    # All three models give density / sea-level-density = 1.0 at y=0.
    assert density_factor(0.0, model) == pytest.approx(1.0, abs=1e-3)


@pytest.mark.parametrize("model", list(AtmosphereModel))
def test_density_factor_monotonic_decrease(model: AtmosphereModel):
    # Atmosphere thins with altitude — strictly monotonic up to 20 km.
    last = float("inf")
    for y in range(0, 20001, 2000):
        d = density_factor(float(y), model)
        assert d < last, f"{model}: density not monotonic at y={y}"
        last = d


def test_us_pre_1945_at_5km_matches_closed_form():
    # BAS:1770 — LL = 10^(-0.000045 * y) → at y=5000: 10^-0.225 ≈ 0.5957
    assert density_factor(5000.0, AtmosphereModel.US_PRE_1945) == pytest.approx(
        10.0 ** (-0.225), rel=1e-6
    )


def test_british_at_3048m_one_decade():
    # BAS:1790 — LL = 0.1^(0.141 * y/3048); at y=3048 → 0.1^0.141 = 0.7227...
    assert density_factor(3048.0, AtmosphereModel.BRITISH) == pytest.approx(
        0.1 ** 0.141, rel=1e-6
    )


def test_negative_altitude_clamped_to_zero():
    # solve_ivp's terminal event interpolates exactly to y=0, but during the
    # bracket scan it may evaluate slightly below. Ensure no math blow-up.
    assert density_factor(-100.0, AtmosphereModel.ICAO) == pytest.approx(1.0)
    assert density_factor(-100.0, AtmosphereModel.US_PRE_1945) == pytest.approx(1.0)
    assert density_factor(-100.0, AtmosphereModel.BRITISH) == pytest.approx(1.0)


def test_deg_rad_round_trip():
    assert deg_to_rad(180.0) == pytest.approx(math.pi)
    assert rad_to_deg(math.pi) == pytest.approx(180.0)
