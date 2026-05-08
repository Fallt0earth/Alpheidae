"""Okun M79APCLC — faithful Python port of M79apclc.bas (419 lines).

Source: Nathan Okun's M79APCLC (combinedfleet.com / navweaps.com), distributed
freely. The original BAS source is bundled at Docs/M79APCLC/M79apclc.bas.

In remembrance of Nathan Okun (d. 2024). This port is undertaken in gratitude
for his decades of community contribution. Every nontrivial function below
documents the BAS line range it implements.

Scope:
- Returns the Navy Ballistic Limit (NBL = full-body penetration through plate
  back) for ductile homogeneous armor at 25% elongation as the reference. The
  Plate Quality Factor (QA) and percent-elongation (PE) terms scale the NBL
  away from the reference STS / Class B baseline.
- Calibration projectile: 3" M79 AP Shot (tangent ogive, 1.667-CRH). The same
  formulas extend to other AP-class projectiles via the W/D³ density term.
  More extreme nose shapes require HCWCALC / FLATNS20 (out of v1 scope).

Holing Limit handling:
- M79APCLC does NOT distinguish HBL from NBL natively. We report HBL = 0.92×NBL
  per Okun's customary approximation, with a note in the result.

PORT STATUS (v1.4 audit, 2026-05-08):

Ported & parity-validated (12/12 fixtures within ±1 fps of M79apclc.exe):
  - Master NBL formula (BAS:66) and PE scale-effect penalty (BAS:68).
  - Geometric scale factor (BAS:30).
  - Greens-function correction J for thin plates (BAS:196-199).
  - M' obliquity multiplier — both low-OB MPLTBITE table (BAS:206-207) and
    high-OB MPTABLE 2D interpolation (BAS:211-217).
  - 11-row TSLASHDMAX/NC/TCOEF coefficient selector (BAS:177-187).

NOT PORTED — post-impact analytics gap (cut corner #11 in v1.4 checkpoint):
  - NBL_NF — nose-first NBL at OB > 65/67.5° + thin plate (BAS:1000-1015).
    The MPNF table is loaded but unused.
  - VMIN — effective NBL for VR calc when nose-first pen at OB > 45°
    (BAS:1100-1105).
  - BFPEN — base-first vs nose-first penetration regime flag (BAS:75-77).
  - EX/DF — exit angle and deflection angle at NBL (BAS:1200-1213).
  - VR — remaining velocity (BAS:145).
  - Energy density and cos²(OB)·energy density outputs (BAS:130-131).

The un-ported pieces are roughly analogous to the FACEHARD post-impact damage
state machine (v1.3 Phases 1-3). Adding them would extend M79APCLC's
historian-facing outputs to include VR, EX, and the nose-first-vs-base-first
regime. Estimated cost ~5% context.

No analogous bugs to the FACEHARD ones closed in v1.4 (cut corners #2 / #3 /
#6 / #9 / #10) found here — the homogeneous-armor formula is single-equation
and does not have the projectile-quality / dispatch / Mk 8 override machinery
that drove those.
"""

from __future__ import annotations

import math

from navpen.calc.kernels import (
    PenetrationKernel,
    ShotInputs,
    is_homogeneous,
    m79_geometric_scale_factor,
    m79_scale_penalty,
    pqf_apply,
)
from navpen.calc.result import (
    Applicability,
    ApplicabilityNote,
    BoundedResult,
    Result,
    ResultBracket,
)
from navpen.citations import Citation


_HBL_TO_NBL_RATIO = 0.92


_CITATION_M79APCLC = Citation(
    source="Okun, M79APCLC (faithful Python port of M79apclc.bas, August 2018). "
    "In remembrance of Nathan Okun (d. 2024).",
    url="http://navweaps.com/index_nathan/M79apdoc.php",
)


# ---------------------------------------------------------------------------
# Static tables: ports of M79apclc.bas SUB 500 / SUB 800
# ---------------------------------------------------------------------------

# T/D thickness range coefficients (M79apclc.bas:177-187, SUB 500).
# 11-row table: TSLASHDMAX, NC, TCOEF, JA, JB, JC for plate-thickness regime.
# Each row defines a thickness range up to TSLASHDMAX[i] inclusive; the formula
# constants NC/TCOEF determine the V-NBL master formula's NUM and TEXP, while
# JA/JB/JC define an optional Green's-function correction (J = 1 + JA·sin(JB·T/D - JC)).
_TSLASHDMAX = (
    0.01156, 0.05, 0.075, 0.1, 0.2549, 0.47931, 1.0, 2.0, 3.0, 4.0, 6.0,
)
_NC = (
    335.25392, 516.85756, 902.41425, 1290.90181, 1687.6956,
    1361.41055, 1179.94178, 1179.94178, 1173.77728, 1201.73299, 1227.31234,
)
_TCOEF = (
    0.4336513, 0.5306597, 0.7166931, 0.8549115, 0.9713125,
    0.8141355, 0.619609, 0.6387357, 0.6462927, 0.6248678, 0.609576,
)
_JA = (
    0.0, -0.02, -0.01, 0.0, 0.0, 0.02, 0.0, 0.0, 0.0, 0.0, 0.0,
)
_JB = (
    0.0, 4682.6223, 7200.0, 0.0, 0.0, 802.10329, 0.0, 0.0, 0.0, 0.0, 0.0,
)
_JC = (
    0.0, 54.131113, 360.0, 0.0, 0.0, 204.45613, 0.0, 0.0, 0.0, 0.0, 0.0,
)

assert (
    len(_TSLASHDMAX) == len(_NC) == len(_TCOEF) == len(_JA) == len(_JB) == len(_JC) == 11
)


# MPLTBITE[0..18]: M' table for obliquity 0° to 45° in 2.5° increments.
# Port of M79apclc.bas:223-226 (SUB 800 first table).
_MPLTBITE = (
    1.000, 0.999, 0.998, 0.995, 0.991, 0.986, 0.981, 0.974, 0.966, 0.958,
    0.948, 0.937, 0.925, 0.912, 0.901, 0.889, 0.881, 0.879, 0.885,
)
assert len(_MPLTBITE) == 19


# MPTABLE[obliq_idx 0..14, thick_idx 0..18]: M' for obliquity 45.0° to 80.0°
# (2.5° steps, 15 rows) and T/D 0.0 to 0.9 caliber (0.05-caliber steps, 19 cols).
# Port of M79apclc.bas:231-275 (SUB 800 second table).
_MPTABLE = (
    # 45.0° row: constant 0.885 across all thickness columns
    (0.885,) * 19,
    # 47.5°
    (0.918, 0.916, 0.912, 0.906, 0.902, 0.901, 0.905, 0.909, 0.912, 0.914,
     0.914, 0.914, 0.914, 0.914, 0.914, 0.914, 0.914, 0.914, 0.914),
    # 50.0°
    (0.968, 0.960, 0.949, 0.932, 0.922, 0.921, 0.928, 0.936, 0.944, 0.951,
     0.956, 0.960, 0.961, 0.961, 0.961, 0.961, 0.961, 0.961, 0.961),
    # 52.5°
    (1.050, 1.028, 1.000, 0.970, 0.958, 0.952, 0.960, 0.968, 0.982, 0.995,
     1.005, 1.015, 1.021, 1.023, 1.023, 1.023, 1.023, 1.023, 1.023),
    # 55.0°
    (1.153, 1.111, 1.057, 1.008, 0.992, 0.987, 0.993, 1.006, 1.024, 1.042,
     1.062, 1.076, 1.088, 1.094, 1.098, 1.098, 1.098, 1.098, 1.098),
    # 57.5°
    (1.272, 1.203, 1.120, 1.053, 1.027, 1.021, 1.031, 1.049, 1.072, 1.094,
     1.120, 1.140, 1.154, 1.165, 1.172, 1.179, 1.182, 1.184, 1.184),
    # 60.0°
    (1.376, 1.290, 1.178, 1.092, 1.058, 1.052, 1.067, 1.089, 1.116, 1.142,
     1.172, 1.197, 1.215, 1.231, 1.241, 1.250, 1.257, 1.260, 1.261),
    # 62.5°
    (1.441, 1.354, 1.213, 1.119, 1.083, 1.079, 1.095, 1.119, 1.147, 1.178,
     1.211, 1.240, 1.262, 1.280, 1.294, 1.302, 1.310, 1.315, 1.316),
    # 65.0°
    (1.500, 1.400, 1.232, 1.134, 1.099, 1.094, 1.111, 1.139, 1.165, 1.194,
     1.232, 1.262, 1.291, 1.313, 1.326, 1.339, 1.345, 1.351, 1.353),
    # 67.5°
    (1.519, 1.414, 1.232, 1.130, 1.098, 1.092, 1.109, 1.138, 1.165, 1.195,
     1.232, 1.265, 1.295, 1.320, 1.337, 1.350, 1.360, 1.365, 1.370),
    # 70.0°
    (1.498, 1.386, 1.200, 1.109, 1.075, 1.070, 1.087, 1.114, 1.140, 1.171,
     1.209, 1.240, 1.270, 1.293, 1.311, 1.325, 1.337, 1.344, 1.349),
    # 72.5°
    (1.448, 1.326, 1.157, 1.064, 1.029, 1.020, 1.037, 1.064, 1.091, 1.119,
     1.156, 1.189, 1.217, 1.240, 1.257, 1.268, 1.280, 1.287, 1.292),
    # 75.0°
    (1.360, 1.255, 1.087, 1.004, 0.968, 0.961, 0.977, 1.000, 1.026, 1.055,
     1.087, 1.112, 1.149, 1.170, 1.190, 1.202, 1.212, 1.218, 1.221),
    # 77.5°
    (1.260, 1.167, 1.013, 0.932, 0.897, 0.891, 0.906, 0.929, 0.957, 0.980,
     1.012, 1.040, 1.066, 1.088, 1.109, 1.121, 1.132, 1.140, 1.145),
    # 80.0°
    (1.153, 1.071, 0.933, 0.858, 0.826, 0.820, 0.837, 0.853, 0.881, 0.908,
     0.933, 0.961, 0.982, 1.007, 1.025, 1.039, 1.049, 1.055, 1.060),
)
assert len(_MPTABLE) == 15
assert all(len(row) == 19 for row in _MPTABLE)


# MPNF[0..5]: special M' for nose-first penetration above 65° (port of line 278).
_MPNF = (1.519, 1.414, 1.232, 1.134, 1.099, 1.094)
assert len(_MPNF) == 6


# ---------------------------------------------------------------------------
# Subroutine ports
# ---------------------------------------------------------------------------


def _select_thickness_range(t_over_d: float) -> int:
    """Select the row of the 11-row coefficient table whose TSLASHDMAX bounds T/D.

    Direct port of M79apclc.bas:192-194 (SUB 600 selector loop).
    Returns 0-indexed N (BAS uses 1-indexed; converted at boundary).
    """
    for n in range(len(_TSLASHDMAX)):
        if t_over_d <= _TSLASHDMAX[n]:
            return n
    # If T/D > 6 (TSLASHDMAX[10]), the BAS code keeps incrementing N which
    # would index out of bounds. Per validity envelope (T/D ≤ 6), we clamp.
    return len(_TSLASHDMAX) - 1


def _greens_function(t_over_d: float, ja: float, jb: float, jc: float) -> float:
    """Optional Green's-function correction J (M79apclc.bas:196-199, SUB 600 tail).

        if JA != 0:
            JDEG = JB·(T/D) - JC
            J = 1 + JA · sin(JDEG)   (with sin clipped to ≥0)
        else:
            J = 1
    """
    if ja == 0.0:
        return 1.0
    j_deg = jb * t_over_d - jc
    j_rad = math.radians(j_deg)
    j_sin = math.sin(j_rad)
    if j_sin < 0.0:
        j_sin = 0.0
    return 1.0 + ja * j_sin


def _m_prime_low_obliquity(ob_deg: float) -> float:
    """M' for obliquity 0°-45°. Port of M79apclc.bas:206-207 (SUB 700 first branch).

    Linear interp on MPLTBITE in 2.5° steps; 19 values cover [0°, 45°].
    """
    i1_float = ob_deg / 2.5
    i1 = int(i1_float)
    i2 = (ob_deg - 2.5 * i1) / 2.5  # fractional position in the 2.5° bin
    if i1 >= len(_MPLTBITE) - 1:
        return _MPLTBITE[-1]
    return _MPLTBITE[i1] + i2 * (_MPLTBITE[i1 + 1] - _MPLTBITE[i1])


def _m_prime_high_obliquity(ob_deg: float, t_over_d: float) -> float:
    """M' for obliquity 45°-80°. Port of M79apclc.bas:211-217 (SUB 700 second branch).

    2D linear interp on MPTABLE: obliquity (15 rows, 2.5° steps from 45°) and
    T/D (19 cols, 0.05-caliber steps from 0). T/D clamped at 0.899 caliber per
    BAS line 212.
    """
    c1_float = (ob_deg - 45.0) / 2.5
    c1 = int(c1_float)
    c2 = ((ob_deg - 45.0) - 2.5 * c1) / 2.5

    t_clamped = min(t_over_d, 0.899)
    t1_float = t_clamped / 0.05
    t1 = int(t1_float)
    t2 = (t_clamped - 0.05 * t1) / 0.05

    # Defensive bounds — BAS would index out of range only if OB > 80° or T/D
    # were unreasonable; we clamp.
    c1 = min(c1, len(_MPTABLE) - 2)
    t1 = min(t1, len(_MPTABLE[0]) - 2)

    # Interpolate first along T axis at both OB rows, then between the two OB rows.
    mp_low_t = _MPTABLE[c1][t1] + t2 * (_MPTABLE[c1][t1 + 1] - _MPTABLE[c1][t1])
    mp_high_t = _MPTABLE[c1 + 1][t1] + t2 * (
        _MPTABLE[c1 + 1][t1 + 1] - _MPTABLE[c1 + 1][t1]
    )
    return mp_low_t + c2 * (mp_high_t - mp_low_t)


def _m_obliquity(ob_deg: float, t_over_d: float) -> tuple[float, float]:
    """Compute M' and the velocity multiplier MOBLIQUITY = M'/cos(OB).

    Port of M79apclc.bas SUB 700.
    Returns (M', MOBLIQUITY).
    """
    if ob_deg < 45.0:
        m_prime = _m_prime_low_obliquity(ob_deg)
    else:
        m_prime = _m_prime_high_obliquity(ob_deg, t_over_d)
    cos_ob = math.cos(math.radians(ob_deg))
    if cos_ob <= 0.0:
        raise ValueError("M79APCLC: cos(Ob) must be > 0")
    return m_prime, m_prime / cos_ob


# ---------------------------------------------------------------------------
# Master NBL formula
# ---------------------------------------------------------------------------


def m79apclc_navy_ballistic_limit(
    plate_thickness_in: float,
    diameter_in: float,
    weight_lb: float,
    obliquity_deg: float,
    plate_quality_factor: float,
    pct_elongation: float,
) -> float:
    """Compute Navy Ballistic Limit V_NBL per M79APCLC.

    Port of M79apclc.bas:30 (scale factor), SUB 700 (M'), SUB 600 (NC/TCOEF),
    line 66 (master formula), line 68 (scale-effect penalty).

    Inputs:
        plate_thickness_in: T (inches)
        diameter_in: D (inches), 0.001·D ≤ T ≤ 6·D
        weight_lb: W (pounds), shell total weight
        obliquity_deg: Ob (degrees from plate normal), 0 ≤ Ob ≤ 80
        plate_quality_factor: QA (dimensionless), reference STS = 1.00
        pct_elongation: PE (percent, e.g. 25 for STS), >=10

    Returns:
        Navy Ballistic Limit in feet/second.
    """
    if min(plate_thickness_in, diameter_in, weight_lb, plate_quality_factor) <= 0:
        raise ValueError("M79APCLC inputs must be positive")
    if pct_elongation < 10.0:
        raise ValueError("M79APCLC requires PE ≥ 10%")
    t_over_d = plate_thickness_in / diameter_in
    if t_over_d < 0.001 or t_over_d > 6.0:
        raise ValueError(f"M79APCLC validity envelope is 0.001 ≤ T/D ≤ 6.0; got {t_over_d:.4f}")
    if obliquity_deg < 0 or obliquity_deg > 80.0:
        raise ValueError(f"M79APCLC: 0 ≤ Ob ≤ 80°; got {obliquity_deg:.2f}")
    # BAS line 47: at exactly 80°, the interp formula crashes; clamp just under.
    ob_clamped = min(obliquity_deg, 79.9999)

    proj_density = weight_lb / (diameter_in ** 3)  # PROJDENSITY
    scale_factor = m79_geometric_scale_factor(diameter_in)  # SCALEFACTOR
    _, m_obliquity = _m_obliquity(ob_clamped, t_over_d)  # MOBLIQUITY

    n_idx = _select_thickness_range(t_over_d)
    num = _NC[n_idx]
    texp = _TCOEF[n_idx]
    j = _greens_function(t_over_d, _JA[n_idx], _JB[n_idx], _JC[n_idx])

    # Master formula (M79apclc.bas:66):
    #   NAVYBLM79 = NUM * J * MOBLIQUITY * SCALEFACTOR * (QA * T/D)^TEXP / sqrt(PROJDENSITY)
    nbl = (
        num
        * j
        * m_obliquity
        * scale_factor
        * ((plate_quality_factor * t_over_d) ** texp)
        / math.sqrt(proj_density)
    )

    # Scale-effect penalty (M79apclc.bas:68): only fires when PE<25 AND D>8".
    nbl *= m79_scale_penalty(diameter_in, pct_elongation)

    return nbl


# ---------------------------------------------------------------------------
# Kernel adapter
# ---------------------------------------------------------------------------


class M79APCLCKernel(PenetrationKernel):
    """Okun M79APCLC kernel (homogeneous ductile armor only)."""

    name = "m79apclc"
    primary_target_class = "homogeneous"

    def applicable(self, inputs: ShotInputs) -> ApplicabilityNote:
        if not is_homogeneous(inputs.armor):
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"M79APCLC is for homogeneous ductile plate only; "
                f"armor {inputs.armor.id!r} is type {inputs.armor.type.value}",
            )
        if inputs.armor.pqf_m79apclc is None:
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"armor {inputs.armor.id!r} has no pqf_m79apclc block",
            )
        t_over_d = inputs.plate_thickness_in / inputs.projectile_diameter_in
        if not (0.001 <= t_over_d <= 6.0):
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"M79APCLC validity envelope is 0.001 ≤ T/D ≤ 6.0; got {t_over_d:.4f}",
            )
        if not (0.0 <= inputs.obliquity_deg <= 80.0):
            return ApplicabilityNote(
                Applicability.REFUSE,
                f"M79APCLC: 0 ≤ Ob ≤ 80°; got {inputs.obliquity_deg:.2f}",
            )
        return ApplicabilityNote(Applicability.OK, "")

    def compute(self, inputs: ShotInputs) -> Result | BoundedResult:
        applicability = self.applicable(inputs)
        if applicability.level is Applicability.REFUSE:
            return _refused_result(inputs, applicability)

        pqf_block = inputs.armor.pqf_m79apclc
        assert pqf_block is not None  # checked in applicable
        if not pqf_block.is_sourced:
            # Per locked-in requirement: refuse single-number; surface neighbors
            return _bounded_via_neighbors(self, inputs, applicability)

        qa = pqf_apply(inputs.plate_thickness_in, pqf_block)
        # M79APCLC's PE is in percent (e.g. 25.0), our model stores fraction (0.25)
        pe_pct = inputs.armor.pct_elongation * 100.0

        nbl = m79apclc_navy_ballistic_limit(
            plate_thickness_in=inputs.plate_thickness_in,
            diameter_in=inputs.projectile_diameter_in,
            weight_lb=inputs.projectile_weight_lb,
            obliquity_deg=inputs.obliquity_deg,
            plate_quality_factor=qa,
            pct_elongation=pe_pct,
        )
        hbl = _HBL_TO_NBL_RATIO * nbl

        bracket = _bracket(inputs, qa, pe_pct)
        scale_pen = m79_scale_penalty(inputs.projectile_diameter_in, pe_pct)

        notes = [
            f"M79APCLC port: HBL approximated as {_HBL_TO_NBL_RATIO}×NBL "
            f"(M79APCLC outputs only Navy Ballistic Limit natively).",
        ]
        if scale_pen < 1.0:
            notes.append(
                f"Scale-effect penalty applied: factor={scale_pen:.4f} "
                f"(D={inputs.projectile_diameter_in}\", PE={pe_pct:.1f}%)"
            )

        return Result(
            kernel=self.name,
            naval_limit_fps=nbl,
            holing_limit_fps=hbl,
            striking_velocity_fps=inputs.striking_velocity_fps,
            pct_nbl_of_strike=100.0 * inputs.striking_velocity_fps / nbl,
            pct_hbl_of_strike=100.0 * inputs.striking_velocity_fps / hbl,
            bracket=bracket,
            intermediates={
                "QA": qa,
                "PE_pct": pe_pct,
                "T_over_D": inputs.plate_thickness_in / inputs.projectile_diameter_in,
                "W_over_D3": inputs.projectile_weight_lb
                / (inputs.projectile_diameter_in ** 3),
                "scale_factor": m79_geometric_scale_factor(inputs.projectile_diameter_in),
                "scale_penalty": scale_pen,
                "M_obliquity": _m_obliquity(
                    min(inputs.obliquity_deg, 79.9999),
                    inputs.plate_thickness_in / inputs.projectile_diameter_in,
                )[1],
            },
            formula_used=(
                "M79APCLC (Okun): "
                "NBL = NC·J·MOB·SF·(QA·T/D)^TCOEF / sqrt(W/D³) · scale_penalty"
            ),
            citations=[_CITATION_M79APCLC],
            applicability=applicability,
            obliquity_breakdown=inputs.obliquity_breakdown,
            notes=notes,
        )


def _refused_result(inputs: ShotInputs, applicability: ApplicabilityNote) -> Result:
    return Result(
        kernel="m79apclc",
        naval_limit_fps=float("nan"),
        holing_limit_fps=float("nan"),
        striking_velocity_fps=inputs.striking_velocity_fps,
        pct_nbl_of_strike=float("nan"),
        pct_hbl_of_strike=float("nan"),
        bracket=ResultBracket(float("nan"), float("nan"), float("nan"), float("nan")),
        formula_used="(refused)",
        citations=[_CITATION_M79APCLC],
        applicability=applicability,
        obliquity_breakdown=inputs.obliquity_breakdown,
        notes=[applicability.message],
    )


def _bracket(inputs: ShotInputs, qa: float, pe_pct: float) -> ResultBracket:
    """±2.5° Ob bracket on NBL (V perturbation affects %strike, not the NBL itself)."""
    base = dict(
        plate_thickness_in=inputs.plate_thickness_in,
        diameter_in=inputs.projectile_diameter_in,
        weight_lb=inputs.projectile_weight_lb,
        plate_quality_factor=qa,
        pct_elongation=pe_pct,
    )
    nbl_low = m79apclc_navy_ballistic_limit(
        obliquity_deg=min(80.0, inputs.obliquity_deg + 2.5), **base
    )
    nbl_high = m79apclc_navy_ballistic_limit(
        obliquity_deg=max(0.0, inputs.obliquity_deg - 2.5), **base
    )
    if nbl_low > nbl_high:
        nbl_low, nbl_high = nbl_high, nbl_low
    return ResultBracket(
        nbl_low_fps=nbl_low,
        nbl_high_fps=nbl_high,
        hbl_low_fps=_HBL_TO_NBL_RATIO * nbl_low,
        hbl_high_fps=_HBL_TO_NBL_RATIO * nbl_high,
    )


def _bounded_via_neighbors(
    kernel: PenetrationKernel,
    inputs: ShotInputs,
    applicability: ApplicabilityNote,
) -> BoundedResult:
    """Stub for unsourced-PQF path; full implementation lives in calc/uncertainty.py.

    For v1 of this kernel we return a minimally-populated BoundedResult so that
    callers see a typed sentinel; the proper neighbor-based bounds resolver is
    built later when the registry is wired in.
    """
    return BoundedResult(
        kernel=kernel.name,
        nbl_low_fps=float("nan"),
        nbl_high_fps=float("nan"),
        hbl_low_fps=float("nan"),
        hbl_high_fps=float("nan"),
        striking_velocity_fps=inputs.striking_velocity_fps,
        reason=(
            f"PQF for armor {inputs.armor.id!r} is not in the historical record "
            f"(Okun §7.5). Single-value estimate refused. "
            "Neighbor-based bounds will be computed by uncertainty.compute_bounded()."
        ),
        applicability=applicability,
        obliquity_breakdown=inputs.obliquity_breakdown,
        notes=[
            "BoundedResult stub — neighbor PQF resolution requires a Registry.",
        ],
    )
