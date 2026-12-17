"""Port of FH80SBM1.BAS:1202-1240 SUB SCALEFACTOR.

Computes the scaling-factor term `SC = AZ·D^BZ + CZ` used in FACEHARD's NBL
formula, branched on the unhardened back-layer fraction (UB). Includes the
Harvey-armor modifier (BAS lines 1229-1237).

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

from alpheidae.calc.facehard.qb import f32


def scale_factor(diameter_in: float, back_layer_pct: float, is_harvey: bool) -> float:
    """Compute SC = AZ·D^BZ + CZ, with Harvey adjustment if applicable.

    Branched on UB (back-layer percentage):
      UB > 90:  AZ=0,         BZ=1,    CZ=79     (extrapolated very-thin face)
      UB > 75:  AZ=6.65e-7,   BZ=5.35, CZ=78.5   (Harvey & US Bethlehem TC)
      UB > 67.5: AZ=3.7e-4,   BZ=3.23, CZ=77.8   (British WWII CA)
      UB > 62:  AZ=3e-3,      BZ=2.75, CZ=77.7   (Standard German WWI KC a/A)
      UB > 52:  AZ=3e-2,      BZ=2.1,  CZ=77     (German WWII KC n/A)
      UB > 30:  AZ=1,         BZ=1.25, CZ=67     (US WWII Thick Chill Class A)
      UB ≤ 30:  AZ=10.57,     BZ=0.80625, CZ=17.26 (Midvale Non-Cemented)

    Harvey adjustment (BAS lines 1231-1237): for ARMR=3 or 4 (Harvey-MS or
    Harvey-NiS), apply
        SCMOD = 0.00027694 · D^2.0291 - 0.0396135
        SC *= (1 + SCMOD)

    D, AZ, BZ, CZ, SC and SCMOD are SINGLE variables; `.00027694#` is the
    one DOUBLE literal (BAS:1232).
    """
    az, bz, cz = _select_scaling_constants(back_layer_pct)
    d = f32(diameter_in)
    sc = f32(az * (d ** bz) + cz)
    if is_harvey:
        scmod = f32(0.00027694 * (d ** f32(2.0291)) - f32(0.0396135))
        sc = f32(sc * (1.0 + scmod))
    return sc


def _select_scaling_constants(back_layer_pct: float) -> tuple[float, float, float]:
    """Branch on UB to select (AZ, BZ, CZ). Direct port of BAS lines 1211-1225."""
    if back_layer_pct > 90:
        return (0.0, 1.0, 79.0)
    if back_layer_pct > 75:
        return (f32(6.65e-7), f32(5.35), f32(78.5))
    if back_layer_pct > 67.5:
        return (f32(0.00037), f32(3.23), f32(77.8))
    if back_layer_pct > 62:
        return (f32(0.003), f32(2.75), f32(77.7))
    if back_layer_pct > 52:
        return (f32(0.03), f32(2.1), 77.0)
    if back_layer_pct > 30:
        return (1.0, 1.25, 67.0)
    return (f32(10.57), f32(0.80625), f32(17.26))
