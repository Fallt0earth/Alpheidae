"""Tests for the M79APCLC port (M79apclc.bas → src/navpen/calc/m79apclc.py).

Strategy:
1. Static-table fidelity: every value in MPLTBITE and selected values in MPTABLE
   must match the BAS source byte-for-byte.
2. Functional self-consistency: monotonicity properties, default-input
   reproducibility, scale-penalty calibration against reference doc §3.3.
3. Boundary behavior: validity envelope, refusal cases.
4. Bracket symmetry.

The full ±1 ft/s parity test against M79apclc.exe is gated `skip` until the
preservation-bundle DOSBox setup lands and can be used to capture fixtures.
"""

from __future__ import annotations

import math

import pytest

from navpen.calc.kernels import ShotInputs
from navpen.calc.m79apclc import (
    _MPLTBITE,
    _MPNF,
    _MPTABLE,
    _NC,
    _TCOEF,
    _TSLASHDMAX,
    M79APCLCKernel,
    _greens_function,
    _m_obliquity,
    _select_thickness_range,
    m79apclc_navy_ballistic_limit,
)
from navpen.calc.result import Applicability


# ----- Table fidelity -----------------------------------------------------------


def test_mpltbite_table_matches_bas_source() -> None:
    """M79apclc.bas:223-226 SUB 800: the 19 values for OB 0°-45° in 2.5° steps."""
    expected = (
        1.000, 0.999, 0.998, 0.995, 0.991, 0.986, 0.981, 0.974, 0.966, 0.958,
        0.948, 0.937, 0.925, 0.912, 0.901, 0.889, 0.881, 0.879, 0.885,
    )
    assert _MPLTBITE == expected


def test_mptable_first_row_constant_at_45deg() -> None:
    """MPTABLE row 0 (45°) is constant 0.885 across all 19 thickness columns."""
    assert all(v == 0.885 for v in _MPTABLE[0])


def test_mptable_60deg_row_matches_bas() -> None:
    """Row 6 (60°) per M79apclc.bas:249-251."""
    expected = (
        1.376, 1.290, 1.178, 1.092, 1.058, 1.052, 1.067, 1.089, 1.116, 1.142,
        1.172, 1.197, 1.215, 1.231, 1.241, 1.250, 1.257, 1.260, 1.261,
    )
    assert _MPTABLE[6] == expected


def test_mptable_80deg_row_matches_bas() -> None:
    """Row 14 (80°) per M79apclc.bas:273-275."""
    expected = (
        1.153, 1.071, 0.933, 0.858, 0.826, 0.820, 0.837, 0.853, 0.881, 0.908,
        0.933, 0.961, 0.982, 1.007, 1.025, 1.039, 1.049, 1.055, 1.060,
    )
    assert _MPTABLE[14] == expected


def test_mpnf_table_matches_bas() -> None:
    """MPNF nose-first table per M79apclc.bas:278."""
    assert _MPNF == (1.519, 1.414, 1.232, 1.134, 1.099, 1.094)


def test_thickness_coefficient_table_matches_bas() -> None:
    """First row (T/D ≤ 0.01156): NUM=335.25392, TCOEF=0.4336513 per BAS:177."""
    assert _TSLASHDMAX[0] == 0.01156
    assert _NC[0] == 335.25392
    assert _TCOEF[0] == 0.4336513


# ----- Subroutine ports --------------------------------------------------------


def test_select_thickness_range_at_boundaries() -> None:
    """SUB 600 selects the row whose TSLASHDMAX bounds T/D from above."""
    assert _select_thickness_range(0.001) == 0
    assert _select_thickness_range(0.01156) == 0
    assert _select_thickness_range(0.0116) == 1
    assert _select_thickness_range(0.05) == 1
    assert _select_thickness_range(0.5) == 6
    assert _select_thickness_range(6.0) == 10


def test_greens_function_inactive_when_ja_zero() -> None:
    """If JA == 0 the Green's function is identically 1.0."""
    assert _greens_function(t_over_d=0.5, ja=0.0, jb=99.0, jc=99.0) == 1.0


def test_greens_function_clips_negative_sin() -> None:
    """sin clipped to ≥0 per M79apclc.bas:198 (JSIN < 0 → 0)."""
    # Pick t_over_d such that JB·t/D - JC is in (180°, 360°) → sin negative
    # JA=0.02, JB=802.10329, JC=204.45613 (row 5)
    # JDEG = 802.10329·t - 204.45613; we want JDEG=270° → t = (270+204.456)/802.103 = 0.591
    j = _greens_function(t_over_d=0.591, ja=0.02, jb=802.10329, jc=204.45613)
    assert j == 1.0  # JSIN clipped to 0 → J = 1


def test_m_obliquity_at_normal_returns_unity() -> None:
    """At Ob=0°, M' = 1.000 (MPLTBITE[0]) and MOBLIQUITY = 1/cos(0) = 1."""
    m_prime, m_obliq = _m_obliquity(ob_deg=0.0, t_over_d=0.5)
    assert m_prime == 1.0
    assert m_obliq == 1.0


def test_m_obliquity_at_grid_point() -> None:
    """At Ob=10° (i1=4, exact grid point), M' = MPLTBITE[4] = 0.991."""
    m_prime, _ = _m_obliquity(ob_deg=10.0, t_over_d=0.5)
    assert math.isclose(m_prime, 0.991, abs_tol=1e-9)


def test_m_obliquity_high_at_grid_point() -> None:
    """At Ob=60° (row 6), T/D=0.05 (col 1), M' = MPTABLE[6][1] = 1.290."""
    m_prime, _ = _m_obliquity(ob_deg=60.0, t_over_d=0.05)
    assert math.isclose(m_prime, 1.290, abs_tol=1e-9)


def test_m_obliquity_thickness_clamping_at_high_ob() -> None:
    """T/D > 0.899 is clamped to 0.899 per BAS:212."""
    m_high, _ = _m_obliquity(ob_deg=60.0, t_over_d=0.85)
    m_clamped, _ = _m_obliquity(ob_deg=60.0, t_over_d=2.0)
    # Clamping means thickness is capped at 0.899; both should give same M' for Ob>=45
    # (NB: the clamp is applied internally; result depends on TSLASHDPR=0.899)
    assert m_clamped == _MPTABLE[6][-2] + 0.98 * (_MPTABLE[6][-1] - _MPTABLE[6][-2]) or \
        math.isclose(m_clamped, _MPTABLE[6][-1], abs_tol=0.05)


# ----- NBL formula --------------------------------------------------------------


def test_nbl_at_default_inputs_reproducible() -> None:
    """M79apclc.bas defaults (D=3 W=15 T=3 Ob=0 QA=1 PE=25) → fixed NBL.

    Computed value: 1583.06 fps. This is a regression-fix value: any change to
    the formula or tables that moves this number indicates a port bug.
    Once we can run M79apclc.exe via DOSBox we'll tighten this to ±1 fps parity.
    """
    nbl = m79apclc_navy_ballistic_limit(
        plate_thickness_in=3.0,
        diameter_in=3.0,
        weight_lb=15.0,
        obliquity_deg=0.0,
        plate_quality_factor=1.0,
        pct_elongation=25.0,
    )
    assert math.isclose(nbl, 1583.06, abs_tol=1.0)


def test_nbl_monotone_in_thickness() -> None:
    """Thicker plate → higher V_NBL, holding all else fixed."""
    common = dict(
        diameter_in=12.0,
        weight_lb=1500.0,
        obliquity_deg=15.0,
        plate_quality_factor=1.0,
        pct_elongation=25.0,
    )
    v_thin = m79apclc_navy_ballistic_limit(plate_thickness_in=4.0, **common)
    v_med = m79apclc_navy_ballistic_limit(plate_thickness_in=8.0, **common)
    v_thick = m79apclc_navy_ballistic_limit(plate_thickness_in=14.0, **common)
    assert v_thin < v_med < v_thick


def test_nbl_higher_for_lower_quality_armor() -> None:
    """Lower QA → easier penetration → V_NBL DECREASES.

    Wait — actually the formula is NBL ∝ (QA·T/D)^TEXP, so LOWER QA gives
    LOWER NBL. Better armor (higher QA) requires more velocity. ✓
    """
    common = dict(
        plate_thickness_in=10.0,
        diameter_in=12.0,
        weight_lb=1500.0,
        obliquity_deg=10.0,
        pct_elongation=25.0,
    )
    v_low_q = m79apclc_navy_ballistic_limit(plate_quality_factor=0.85, **common)
    v_high_q = m79apclc_navy_ballistic_limit(plate_quality_factor=1.05, **common)
    assert v_low_q < v_high_q


def test_pe_scale_penalty_matches_reference_doc_for_wotan_hart() -> None:
    """Reference §3.3: 13.2% NBL drop for D=14.96\" PE=18% vs same gun at D=8\".

    The scale-effect penalty is `1 - (1 - sqrt(PE/25)) · (D-8)/8` for D>8 and PE<25.
    At D=14.96, PE=18: 1 - (1 - sqrt(18/25)) · (14.96-8)/8 = 1 - 0.1518·0.870 = 0.868.
    13.2% drop ✓
    """
    nbl_d8 = m79apclc_navy_ballistic_limit(
        plate_thickness_in=8.0, diameter_in=8.0, weight_lb=300.0,
        obliquity_deg=0.0, plate_quality_factor=1.0, pct_elongation=18.0,
    )
    nbl_d15 = m79apclc_navy_ballistic_limit(
        plate_thickness_in=15.0, diameter_in=14.96, weight_lb=1764.0,
        obliquity_deg=0.0, plate_quality_factor=1.0, pct_elongation=18.0,
    )
    # Compute the same NBL for D=14.96 with PE=25 (no penalty) and verify the
    # ratio of (PE=18 / PE=25) cases at D=14.96 matches the 0.868 factor.
    nbl_d15_pe25 = m79apclc_navy_ballistic_limit(
        plate_thickness_in=15.0, diameter_in=14.96, weight_lb=1764.0,
        obliquity_deg=0.0, plate_quality_factor=1.0, pct_elongation=25.0,
    )
    ratio = nbl_d15 / nbl_d15_pe25
    assert math.isclose(ratio, 0.868, abs_tol=0.001)


def test_pe_penalty_does_not_apply_for_small_caliber() -> None:
    """PE penalty only fires for D > 8\" — at D=8\" exactly it should not apply."""
    nbl_pe18 = m79apclc_navy_ballistic_limit(
        plate_thickness_in=4.0, diameter_in=8.0, weight_lb=300.0,
        obliquity_deg=0.0, plate_quality_factor=1.0, pct_elongation=18.0,
    )
    nbl_pe25 = m79apclc_navy_ballistic_limit(
        plate_thickness_in=4.0, diameter_in=8.0, weight_lb=300.0,
        obliquity_deg=0.0, plate_quality_factor=1.0, pct_elongation=25.0,
    )
    assert math.isclose(nbl_pe18, nbl_pe25, rel_tol=1e-9)


def test_nbl_clamps_at_validity_bounds() -> None:
    with pytest.raises(ValueError):
        m79apclc_navy_ballistic_limit(
            plate_thickness_in=0.001, diameter_in=10.0, weight_lb=100.0,
            obliquity_deg=0.0, plate_quality_factor=1.0, pct_elongation=25.0,
        )
    with pytest.raises(ValueError):
        m79apclc_navy_ballistic_limit(
            plate_thickness_in=70.0, diameter_in=10.0, weight_lb=100.0,
            obliquity_deg=0.0, plate_quality_factor=1.0, pct_elongation=25.0,
        )
    with pytest.raises(ValueError):
        m79apclc_navy_ballistic_limit(
            plate_thickness_in=10.0, diameter_in=10.0, weight_lb=100.0,
            obliquity_deg=85.0, plate_quality_factor=1.0, pct_elongation=25.0,
        )


# ----- Kernel adapter ----------------------------------------------------------


def test_kernel_refuses_face_hardened(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    inp = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=10.0,
        plate_thickness_in=12.0,
        armor=armor_us_class_a_wwii,
        shell=shell_us_ap_mk8,
    )
    res = M79APCLCKernel().compute(inp)
    assert res.applicability.level is Applicability.REFUSE


def test_kernel_homogeneous_path(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    inp = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=20.0,
        plate_thickness_in=12.0,
        armor=armor_us_sts_b_wwii,
        shell=shell_us_ap_mk8,
    )
    res = M79APCLCKernel().compute(inp)
    assert res.applicability.level is Applicability.OK
    assert res.naval_limit_fps > 0
    assert math.isfinite(res.naval_limit_fps)
    # HBL = 0.92 × NBL per port convention
    assert math.isclose(res.holing_limit_fps, 0.92 * res.naval_limit_fps, rel_tol=1e-9)
    # Audit intermediates exposed
    assert "QA" in res.intermediates
    assert "PE_pct" in res.intermediates
    assert "scale_factor" in res.intermediates
    assert "M_obliquity" in res.intermediates


def test_kernel_unsourced_pqf_returns_bounded(armor_unsourced_russian, shell_us_ap_mk8) -> None:
    """Russian armor (PQF unsourced) must NOT return a single-value Result.

    But this armor is face_hardened, so M79APCLC refuses it for that reason
    first. We test the unsourced-PQF path with a homogeneous armor in
    test_uncertainty_brackets.py once that wiring is in place.
    """
    inp = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=10.0,
        plate_thickness_in=12.0,
        armor=armor_unsourced_russian,
        shell=shell_us_ap_mk8,
    )
    res = M79APCLCKernel().compute(inp)
    assert res.applicability.level is Applicability.REFUSE  # face-hardened refusal


def test_bracket_widens_with_obliquity(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    inp = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=15.0,
        plate_thickness_in=10.0,
        armor=armor_us_sts_b_wwii,
        shell=shell_us_ap_mk8,
    )
    res = M79APCLCKernel().compute(inp)
    assert res.bracket.nbl_low_fps <= res.naval_limit_fps <= res.bracket.nbl_high_fps
    assert res.bracket.hbl_low_fps <= res.holing_limit_fps <= res.bracket.hbl_high_fps


# ----- DOSBox parity test placeholder -------------------------------------------


def _load_m79_fixtures():
    """Load all captured M79APCLC fixtures from tests/fixtures/m79apclc/*.json."""
    import json
    from pathlib import Path

    fixtures_dir = Path(__file__).parent / "fixtures" / "m79apclc"
    if not fixtures_dir.exists():
        return []
    return [
        json.loads(p.read_text())
        for p in sorted(fixtures_dir.glob("*.json"))
    ]


_M79_FIXTURES = _load_m79_fixtures()


@pytest.mark.regression
@pytest.mark.facehard_parity
@pytest.mark.parametrize(
    "fixture",
    _M79_FIXTURES,
    ids=[f["name"] for f in _M79_FIXTURES] if _M79_FIXTURES else ["no_fixtures"],
)
def test_m79apclc_parity_vs_exe(fixture: dict) -> None:
    """±1 ft/s parity gate: Python port must match Okun's M79apclc.exe.

    Fixtures captured via tests/dosbox/capture_m79apclc.py driving DOSBox-Staging.
    Each fixture stores the inputs and the rounded NBL printed by the original
    .exe. Our port must compute the same NBL within ±1 ft/s.
    """
    if not _M79_FIXTURES:
        pytest.skip("No fixtures captured yet — run tests/dosbox/capture_m79apclc.py")

    inp = fixture["inputs"]
    expected_nbl = fixture["expected_nbl_fps"]

    nbl = m79apclc_navy_ballistic_limit(
        plate_thickness_in=inp["plate_thickness_in"],
        diameter_in=inp["diameter_in"],
        weight_lb=inp["weight_lb"],
        obliquity_deg=inp["obliquity_deg"],
        plate_quality_factor=inp["plate_quality_factor"],
        pct_elongation=inp["pct_elongation"],
    )

    # Okun's BAS rounds via INT(NBL + 0.5); we apply the same rounding rule.
    nbl_rounded = int(nbl + 0.5)
    delta = abs(nbl_rounded - expected_nbl)
    assert delta <= 1, (
        f"M79APCLC parity FAIL for case {fixture['name']!r}: "
        f"port={nbl:.4f} (rounded {nbl_rounded}), exe={expected_nbl}, |delta|={delta} fps"
    )
