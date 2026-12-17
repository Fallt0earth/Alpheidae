"""Atmosphere, sound speed, gravity and the deg/rad constant of Jurens's listing.

Port of Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS, lines
220-240, 880-890 and 1770-1810 (BASIC line numbers):

    220  RD = 57.295779513                         deg/rad conversion
    230  DF = 1.2250                               sea-level density, kg/m^3
    240  Z4 = 1.34279408E-18 : Z3 = -9.87941429E-14 : Z2 = 3.90848966E-9
         : Z1 = -9.69888125E-5                     ICAO polynomial terms
    880  G = 9.80665 - (0.0000030665 * AO)         gravity vs altitude, m/s^2
    890  CS = 344 - (0.004 * AO)                   sound speed vs altitude, m/s
    1770 LL = 10 ^ - (0.000045 * Y)                density, US pre-1945 std
    1790 LL = 0.1 ^ (0.141 * (Y / 3048))           density, British std
    1810 LL = Z4*Y^4 + Z3*Y^3 + Z2*Y^2 + Z1*Y + 1  density, ICAO std

tests/test_kd_atmosphere.py reads these constants back out of the listing's
text and compares them with the ones below.

`density_factor` returns the listing's LL, a dimensionless multiplier (1.0
at altitude 0); multiply by SEA_LEVEL_DENSITY_KG_M3 for an absolute density.

Nothing here is clamped, because nothing in the listing is: the three
density laws are evaluated at whatever altitude they are given, including
below 0 (the listing does so on its last step, when the corrector's
altitude estimate is already under the plane of impact - BAS:1140/1370).
All three are smooth there; e.g. the US law gives 1.0104 at -100 m.
"""

from __future__ import annotations

from alpheidae.ballistics.kd.models import AtmosphereModel

# BAS:220 - the listing's own deg/rad constant (9 significant digits is what
# an Applesoft real holds). It differs from 180/pi by 1.4e-12 relative.
RD = 57.295779513

# BAS:230 - sea-level density, the DF of RO = KD * (DF / 10000) * VO ^ 2 (BAS:980).
SEA_LEVEL_DENSITY_KG_M3 = 1.2250

# BAS:240 - polynomial terms for the ICAO standard atmosphere.
_ICAO_Z4 = 1.34279408e-18
_ICAO_Z3 = -9.87941429e-14
_ICAO_Z2 = 3.90848966e-9
_ICAO_Z1 = -9.69888125e-5


def gravity_mps2(altitude_m: float) -> float:
    """Port of BAS:880 - G = 9.80665 - (0.0000030665 * AO)."""
    return 9.80665 - (0.0000030665 * altitude_m)


def sound_speed_mps(altitude_m: float) -> float:
    """Port of BAS:890 - CS = 344 - (0.004 * AO). Returns m/s.

    Linear in altitude with no floor, as in the listing: it reaches 0 at
    86 km. Callers that divide by it must refuse there (kd_solver does).
    """
    return 344 - (0.004 * altitude_m)


def density_factor(altitude_m: float, model: AtmosphereModel) -> float:
    """Density relative to altitude 0 - port of BAS:1770 / 1790 / 1810 (LL).

    No clamp at negative altitude; see the module docstring.
    """
    Y = altitude_m

    if model is AtmosphereModel.US_PRE_1945:
        # 1770 LL = 10 ^ - (0.000045 * Y)
        return 10.0 ** -(0.000045 * Y)

    if model is AtmosphereModel.BRITISH:
        # 1790 LL = 0.1 ^ (0.141 * (Y / 3048))
        return 0.1 ** (0.141 * (Y / 3048))

    if model is AtmosphereModel.ICAO:
        # 1810 LL = Z4 * Y ^ 4 + Z3 * Y ^ 3 + Z2 * Y ^ 2 + Z1 * Y + 1
        # VALIDITY ENVELOPE (the listing's behaviour, not fixed up): this
        # polynomial falls to 0.048 at 20 km, is slightly NEGATIVE between
        # about 24.7 and 27.1 km (minimum -0.0024 at 25.9 km) and then rises
        # again without limit (0.49 at 40 km, 1.96 at 50 km). A negative LL
        # would turn drag into thrust. Naval trajectories (maximum ordinate
        # below ~14 km) never reach that band. Do not use this law above
        # ~20 km.
        return (
            _ICAO_Z4 * Y**4
            + _ICAO_Z3 * Y**3
            + _ICAO_Z2 * Y**2
            + _ICAO_Z1 * Y
            + 1
        )

    raise ValueError(f"unknown AtmosphereModel: {model!r}")


# ----- degree <-> radian, with the listing's constant ---------------------


def deg_to_rad(deg: float) -> float:
    """Port of BAS:720 - LD = LD / RD."""
    return deg / RD


def rad_to_deg(rad: float) -> float:
    """Port of BAS:2010 - AL * RD."""
    return rad * RD
