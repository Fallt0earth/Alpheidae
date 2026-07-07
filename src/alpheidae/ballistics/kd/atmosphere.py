"""Three atmosphere models + sound speed + gravity, ported from Jurens 1984.

Port of FH80-equivalent helpers, drawn from the Jurens BAS:

    BAS:230   DF = 1.2250                         (sea-level density, kg/m^3)
    BAS:240   ICAO polynomial coefficients
    BAS:880   G = 9.80665 - 0.0000030665 * AO     (gravity vs altitude, m/s^2)
    BAS:890   CS = 344 - 0.004 * AO               (sound speed vs altitude, m/s)
    BAS:1770  LL = 10^-(0.000045 * Y)             (US pre-1945)
    BAS:1790  LL = 0.1^(0.141 * Y/3048)           (British standard)
    BAS:1810  LL = Z4*Y^4 + Z3*Y^3 + Z2*Y^2 + Z1*Y + 1   (ICAO)

`density_factor` returns a dimensionless multiplier (1.0 at sea level);
multiply by SEA_LEVEL_DENSITY_KG_M3 to get an absolute density.
"""

from __future__ import annotations

import math

from alpheidae.ballistics.kd.models import AtmosphereModel

# Sea-level density per Jurens BAS:230. Used as the reference DF in
# the retardation formula RO = KD * (DF/10000) * v^2 (BAS:980).
SEA_LEVEL_DENSITY_KG_M3 = 1.2250

# ICAO polynomial coefficients per BAS:240
_ICAO_Z4 = 1.34279408e-18
_ICAO_Z3 = -9.87941429e-14
_ICAO_Z2 = 3.90848966e-9
_ICAO_Z1 = -9.69888125e-5


def gravity_mps2(altitude_m: float) -> float:
    """g(y) = 9.80665 - 3.0665e-6 * y, BAS:880."""
    return 9.80665 - 3.0665e-6 * altitude_m


def sound_speed_mps(altitude_m: float) -> float:
    """cs(y) = 344 - 0.004 * y, BAS:890. Returns m/s."""
    return 344.0 - 0.004 * altitude_m


def density_factor(altitude_m: float, model: AtmosphereModel) -> float:
    """Density relative to sea level (dimensionless).

    Negative-altitude inputs (occur near the impact-detection event) are
    clamped to 0 because the BAS routines do not check for it and the
    polynomial / log forms misbehave there.
    """
    y = max(0.0, altitude_m)

    if model is AtmosphereModel.US_PRE_1945:
        # BAS:1770 — LL = 10^-(0.000045 * y)
        return 10.0 ** (-0.000045 * y)

    if model is AtmosphereModel.BRITISH:
        # BAS:1790 — LL = 0.1^(0.141 * y/3048)
        return 0.1 ** (0.141 * y / 3048.0)

    if model is AtmosphereModel.ICAO:
        # BAS:1810 — 4th-order polynomial truncated to + 1.
        # VALIDITY ENVELOPE (faithful BAS behavior, not fixed up): this
        # polynomial dips slightly NEGATIVE around y ≈ 24-28 km and blows up
        # above ~40 km. Historic naval trajectories (max ordinate ≲ 13 km)
        # never approach that band, but the FiringConditions model admits
        # MV/QE combinations that could — negative density silently turns
        # drag into thrust in the integrator. Do not use this model for
        # trajectories whose max ordinate exceeds ~20 km.
        return (
            _ICAO_Z4 * y**4
            + _ICAO_Z3 * y**3
            + _ICAO_Z2 * y**2
            + _ICAO_Z1 * y
            + 1.0
        )

    raise ValueError(f"unknown AtmosphereModel: {model!r}")


# ----- ASCII-bridge: degree<->radian (BAS RD = 57.295779513) ------------

_DEG_PER_RAD = math.degrees(1.0)  # 57.295779513…


def deg_to_rad(deg: float) -> float:
    return deg / _DEG_PER_RAD


def rad_to_deg(rad: float) -> float:
    return rad * _DEG_PER_RAD
