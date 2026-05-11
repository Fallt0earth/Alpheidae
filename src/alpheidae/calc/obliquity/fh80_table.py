"""Port of FH80SBM1.BAS:1030-1048 (SUB OBMULT) and 1290-1347 (SUB SETOBMULT).

Implements the canonical FACEHARD obliquity-multiplier strategy:
  - 16-element M[] table for unshattered projectile MO (5° increments, OB 0-75°)
  - 18-element MS[] table for shattered projectile, thin-plate MSHAT (5° increments, OB 0-85°)
  - 3-point forward-looking quadratic interpolation for OB < 60° (linear above)
  - Special closed-form `MSHATTHK = 1/cos(1.061·OB)` for thick-plate shattered
  - Thin-plate / TRUTHIN step-down logic for the shatter regime

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

import math

from alpheidae.calc.obliquity.base import ObliquityModel, ObliquityMultiplier


# Port of SUB OBMULT (FH80SBM1.BAS:1030-1048).
# M[0..15]: unshattered projectile MO at OB = 0°, 5°, 10°, ..., 75°.
# M[14] is for 70°; M[15]=15.0 is the cap value (effectively no penetration).
M_TABLE: tuple[float, ...] = (
    1.000, 1.045, 1.090, 1.135, 1.180,
    1.235, 1.310, 1.400, 1.530, 1.695,
    1.900, 2.300, 3.200, 4.900, 8.000, 15.000,
)
assert len(M_TABLE) == 16

# MS[0..17]: shattered projectile thin-plate MSHAT at OB = 0°..85°.
# MS[16] is for 80°; MS[17]=1.6036 is for 85° (dummy/extrapolation, max thin-plate OB is 80°).
MS_TABLE: tuple[float, ...] = (
    1.0000, 1.0020, 1.0078, 1.0176, 1.0314,
    1.0495, 1.0722, 1.0994, 1.1317, 1.1672,
    1.2018, 1.2377, 1.2782, 1.3236, 1.3715,
    1.4290, 1.5100, 1.6036,
)
assert len(MS_TABLE) == 18


# Precomputed constants from BAS lines 1311-1316
_MSHATTHK_MAX = 5.5264          # Max thick-plate shattered (corresponds to OB=75°)
_MSHATTHIN_MAX = 1.51           # Max thin-plate shattered (OB=80°)
_MSHATTHK_K = 1.061             # Modified-secant formula constant


class Fh80TableModel(ObliquityModel):
    """Default FH80 obliquity strategy: table interpolation per BAS source."""

    name = "fh80_table"

    def multiplier(
        self,
        ob_deg: float,
        plate_thickness_caliber: float,
        thin_threshold_caliber: float,
        truthin_caliber: float,
    ) -> ObliquityMultiplier:
        audit: list[str] = []
        ob_rad = math.radians(ob_deg)

        # ---------- MO (unshattered) ----------
        mo = _interp_mo(ob_deg, audit)

        # ---------- MSHATTHK (thick plate, shattered) ----------
        mshatthk = 1.0 / math.cos(_MSHATTHK_K * ob_rad)
        # ---------- MSHATTHIN (thin plate, shattered) — table interp ----------
        if ob_deg >= 80.0:
            mshatthin = _MSHATTHIN_MAX
        else:
            mshatthin = _interp_ms(ob_deg)

        # ---------- Plate-class selection (BAS lines 1324-1345) ----------
        tpcal = plate_thickness_caliber
        thin = thin_threshold_caliber
        truthin = truthin_caliber

        if tpcal < thin:
            # Thin plate path
            if tpcal > truthin:
                # Step down between MSHATTHIN and MSHATTHK
                if tpcal > truthin + 0.05:
                    mshat = mshatthin + 0.625 * abs(mshatthk - mshatthin)
                    audit.append(f"MSHAT step: upper-mid (TPCAL={tpcal:.3f} > TRUTHIN+0.05)")
                else:
                    mshat = mshatthin + 0.300 * abs(mshatthk - mshatthin)
                    audit.append(f"MSHAT step: lower-mid (TPCAL={tpcal:.3f} ≤ TRUTHIN+0.05)")
            else:
                mshat = mshatthin
                audit.append(f"MSHAT: thin-table value (TPCAL={tpcal:.3f} ≤ TRUTHIN={truthin:.3f})")
        else:
            # Thick plate path; max obliquity is 75°
            if ob_deg > 75.0:
                mshat = 100.0
                audit.append(f"MSHAT: killed (thick plate, OB={ob_deg:.2f}° > 75°)")
            elif ob_deg == 75.0:
                mshat = _MSHATTHK_MAX
                audit.append(f"MSHAT: thick-plate max ({_MSHATTHK_MAX})")
            else:
                mshat = mshatthk
                audit.append(f"MSHAT: thick-plate secant {mshatthk:.4f}")

        return ObliquityMultiplier(mo=mo, mshat=mshat, audit=audit)


def _interp_mo(ob_deg: float, audit: list[str]) -> float:
    """Compute MO via 3-point quadratic interpolation on M_TABLE (BAS:1297-1307).

    For OB < 60°: full quadratic interpolation (POINT5 = 0.5).
    For 60° ≤ OB < 70°: linear interpolation (POINT5 = 0).
    OB == 70°: MO = 8.0 (max usable value).
    OB > 70°: MO = 100.0 (kill penetration).
    """
    if ob_deg > 70.0:
        audit.append(f"MO: killed (OB={ob_deg:.2f}° > 70° unshattered cap)")
        return 100.0
    if ob_deg == 70.0:
        audit.append("MO: hard-coded max 8.0 at OB=70°")
        return 8.0

    int1 = int(ob_deg / 5.0)
    int2 = (ob_deg - 5.0 * int1) / 5.0  # fractional position in 5° bin
    point5 = 0.5 if int1 <= 11 else 0.0  # linear above OB=60° (BAS:1300)

    # 3-point forward-looking quadratic: requires M[INT1+2]; INT1 may be ≤ 13
    # so INT1+2 ≤ 15 = M_TABLE upper bound.
    if int1 + 2 > 15:
        # Defensive clamp; should not happen given OB ≤ 70 above
        return M_TABLE[15]

    m_i = M_TABLE[int1]
    m_ip1 = M_TABLE[int1 + 1]
    m_ip2 = M_TABLE[int1 + 2]

    mo = (
        m_i
        + int2 * (m_ip1 - m_i)
        + point5 * int2 * (int2 - 1.0) * (m_ip2 - 2.0 * m_ip1 + m_i)
    )
    return mo


def _interp_ms(ob_deg: float) -> float:
    """Compute MSHATTHIN via 3-point quadratic interp on MS_TABLE (BAS:1321).

    Uses POINT5 = 0.5 throughout (no linear fallback in BAS for MS).
    """
    int1 = int(ob_deg / 5.0)
    int2 = (ob_deg - 5.0 * int1) / 5.0

    if int1 + 2 > 17:
        return MS_TABLE[17]

    ms_i = MS_TABLE[int1]
    ms_ip1 = MS_TABLE[int1 + 1]
    ms_ip2 = MS_TABLE[int1 + 2]

    return (
        ms_i
        + int2 * (ms_ip1 - ms_i)
        + 0.5 * int2 * (int2 - 1.0) * (ms_ip2 - 2.0 * ms_ip1 + ms_i)
    )
