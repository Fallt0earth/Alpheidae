"""Atmosphere, gravity, sound speed and the deg/rad constant against the listing.

The expected values are not re-typed formulas: the listing's own lines
(220-240, 880, 890, 1770-1820 of
Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS) are executed by
the Applesoft interpreter in tests/kd_reference and the port has to return
the same numbers.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import pytest

from alpheidae.ballistics.kd.atmosphere import (
    RD,
    SEA_LEVEL_DENSITY_KG_M3,
    deg_to_rad,
    density_factor,
    gravity_mps2,
    rad_to_deg,
    sound_speed_mps,
)
from alpheidae.ballistics.kd.models import AtmosphereModel
from tests.kd_reference.applesoft import Interp, read_listing

REPO_ROOT = Path(__file__).resolve().parents[1]

# Altitudes to compare at: below the plane of impact (the listing evaluates
# its density laws there on the last step), sea level, and up to above the
# highest ordinate a shipped gun reaches (~14 km).
ALTITUDES_M = (-500.0, -100.0, 0.0, 1.0, 1000.0, 3048.0, 5000.0, 10000.0, 13800.0, 20000.0)


def _listing_lines() -> dict[int, str]:
    out = {}
    for raw in read_listing().splitlines():
        m = re.match(r"\s*(\d+)", raw)
        if m:
            out[int(m.group(1))] = raw
    return out


@pytest.fixture(scope="module")
def listing_atmosphere() -> Interp:
    """The listing's own constant, gravity, sound-speed and density lines.

    Lines 220-240 set RD, DF and the ICAO terms; 880 and 890 are G and CS;
    1770-1820 are the three density GOSUBs. The four glue lines (300, 895,
    896-898) only feed an altitude in and park each density in its own
    variable.
    """
    L = _listing_lines()
    program = [L[220], L[230], L[240], "245 END",
               "300 AO = QQ:Y = QQ", L[880], L[890],
               "895 GOSUB 1770:D1 = LL",
               "896 GOSUB 1790:D2 = LL",
               "897 GOSUB 1810:D3 = LL",
               "898 END",
               L[1770], L[1780], L[1790], L[1800], L[1810], L[1820]]
    it = Interp("\n".join(program))
    it.run()            # constants
    return it


def _at(it: Interp, altitude: float) -> dict[str, float]:
    it.scal["QQ"] = altitude
    it.run(start=300)
    return dict(it.scal)


# ----- constants -------------------------------------------------------------


def test_constants_are_the_listings(listing_atmosphere: Interp):
    s = listing_atmosphere.scal
    assert RD == s["RD"] == 57.295779513                    # BAS:220
    assert SEA_LEVEL_DENSITY_KG_M3 == s["DF"] == 1.2250     # BAS:230
    # BAS:240 - the listing prints these as "1.34279408E - 18" etc.
    assert s["Z4"] == 1.34279408e-18
    assert s["Z3"] == -9.87941429e-14
    assert s["Z2"] == 3.90848966e-9
    assert s["Z1"] == -9.69888125e-5


def test_deg_rad_use_the_listings_constant():
    # BAS:720 LD = LD / RD ; BAS:2010 AL * RD. RD has 11 significant digits,
    # so 180 deg is pi to 1.4 parts in 10^12, not exactly.
    assert deg_to_rad(57.295779513) == 1.0
    assert rad_to_deg(1.0) == 57.295779513
    assert deg_to_rad(180.0) == pytest.approx(math.pi, rel=1e-11)
    assert deg_to_rad(180.0) != math.pi


# ----- the functions against the listing's lines, run as text -----------------


@pytest.mark.parametrize("altitude", ALTITUDES_M)
def test_gravity_and_sound_speed_equal_bas_880_890(listing_atmosphere, altitude):
    s = _at(listing_atmosphere, altitude)
    assert gravity_mps2(altitude) == s["G"]       # 880 G = 9.80665 - (0.0000030665 * AO)
    assert sound_speed_mps(altitude) == s["CS"]   # 890 CS = 344 - (0.004 * AO)


@pytest.mark.parametrize("altitude", ALTITUDES_M)
def test_density_laws_equal_bas_1770_1790_1810(listing_atmosphere, altitude):
    s = _at(listing_atmosphere, altitude)
    # same expression, same order of operations -> the same double
    assert density_factor(altitude, AtmosphereModel.US_PRE_1945) == pytest.approx(s["D1"], rel=1e-15)
    assert density_factor(altitude, AtmosphereModel.BRITISH) == pytest.approx(s["D2"], rel=1e-15)
    assert density_factor(altitude, AtmosphereModel.ICAO) == pytest.approx(s["D3"], rel=1e-15)


# ----- spot values, so a reader can see the size of things -----------------------


def test_sea_level_values():
    assert gravity_mps2(0.0) == 9.80665
    assert sound_speed_mps(0.0) == 344
    for model in AtmosphereModel:
        assert density_factor(0.0, model) == 1.0


def test_values_aloft():
    assert gravity_mps2(5000.0) == pytest.approx(9.7913175, abs=1e-12)
    assert sound_speed_mps(10000.0) == pytest.approx(304.0, abs=1e-12)
    assert density_factor(5000.0, AtmosphereModel.US_PRE_1945) == pytest.approx(0.595662, abs=1e-6)
    assert density_factor(3048.0, AtmosphereModel.BRITISH) == pytest.approx(0.722770, abs=1e-6)
    assert density_factor(5000.0, AtmosphereModel.ICAO) == pytest.approx(0.601258, abs=1e-6)
    assert density_factor(10000.0, AtmosphereModel.ICAO) == pytest.approx(0.335595, abs=1e-6)


@pytest.mark.parametrize("model", list(AtmosphereModel))
def test_density_decreases_with_altitude_to_20_km(model: AtmosphereModel):
    last = float("inf")
    for y in range(-500, 20001, 500):
        d = density_factor(float(y), model)
        assert d < last, f"{model}: density not decreasing at y={y}"
        last = d


def test_no_clamp_below_the_plane_of_impact():
    """The listing evaluates LL at negative Y (its last step) and so does the
    port: density is ABOVE 1 there, not held at 1."""
    assert density_factor(-100.0, AtmosphereModel.US_PRE_1945) == pytest.approx(10 ** 0.0045, rel=1e-15)
    assert density_factor(-100.0, AtmosphereModel.US_PRE_1945) == pytest.approx(1.010416, abs=1e-6)
    assert density_factor(-100.0, AtmosphereModel.BRITISH) == pytest.approx(1.010709, abs=1e-6)
    assert density_factor(-100.0, AtmosphereModel.ICAO) == pytest.approx(1.009738, abs=1e-6)
    for model in AtmosphereModel:
        assert density_factor(-100.0, model) > 1.0


def test_icao_polynomial_goes_negative_near_26_km_as_in_the_listing():
    """BAS:1810 is a 4th-order fit with no upper limit: slightly negative
    between about 24.7 and 27.1 km, then rising. Reproduced, not fixed;
    documented in atmosphere.density_factor. Naval trajectories stay below
    ~14 km."""
    assert density_factor(24000.0, AtmosphereModel.ICAO) > 0
    assert density_factor(25900.0, AtmosphereModel.ICAO) == pytest.approx(-0.002365, abs=1e-6)
    assert density_factor(28000.0, AtmosphereModel.ICAO) > 0
    assert density_factor(40000.0, AtmosphereModel.ICAO) == pytest.approx(0.48876, abs=1e-5)


def test_unknown_model_is_an_error():
    with pytest.raises(ValueError):
        density_factor(0.0, "icao2")  # type: ignore[arg-type]
