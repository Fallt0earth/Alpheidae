"""Tests for the classical penetration kernels: De Marre, USN Empirical, Krupp."""

from __future__ import annotations

import math

import pytest

from alpheidae.calc.de_marre import DeMarreKernel, de_marre_v_nbl
from alpheidae.calc.kernels import ShotInputs
from alpheidae.calc.krupp_allpurpose import (
    KRUPP_C_TABLE,
    KruppAllPurposeKernel,
    KruppCKey,
    PlateState,
    krupp_v_nbl,
    lookup_krupp_C,
)
from alpheidae.calc.result import Applicability
from alpheidae.calc.usn_empirical import UsnEmpiricalKernel, usn_empirical_v_nbl


# ----- De Marre -----------------------------------------------------------------


def test_de_marre_round_trip_at_normal_obliquity() -> None:
    """Solve V from T,D,W,C,Ob then plug back into the formula and recover T."""
    D, W, C, Ob = 16.0, 2700.0, 1.21, 0.0
    T = 12.0
    v = de_marre_v_nbl(T, D, W, Ob, C)
    # Formula: T/D = 0.00005021 · D^0.07144 · [(W/D³)·(V/C)²·cos³(Ob)]^0.71429
    w_d3 = W / D**3
    inner = (w_d3 * (v / C) ** 2 * math.cos(math.radians(Ob)) ** 3) ** 0.71429
    t_recovered = D * 0.00005021 * D ** 0.07144 * inner
    assert abs(t_recovered - T) < 1e-6


def test_de_marre_obliquity_increases_v_required() -> None:
    """Higher obliquity → higher V required for same T."""
    D, W, C = 12.0, 1500.0, 1.21
    T = 8.0
    v0 = de_marre_v_nbl(T, D, W, 0.0, C)
    v20 = de_marre_v_nbl(T, D, W, 20.0, C)
    assert v20 > v0


def test_de_marre_kernel_refuses_high_obliquity(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    inp = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=40.0,
        plate_thickness_in=12.0,
        armor=armor_us_sts_b_wwii,
        shell=shell_us_ap_mk8,
    )
    kernel = DeMarreKernel()
    res = kernel.compute(inp)
    assert res.applicability.level is Applicability.REFUSE


def test_de_marre_warns_on_face_hardened(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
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
    res = DeMarreKernel().compute(inp)
    assert res.applicability.level is Applicability.WARN
    assert "face-hardened" in res.applicability.message


def test_de_marre_calibration_against_okun_C_for_sts(
    armor_us_sts_b_wwii, shell_us_ap_mk8
) -> None:
    """Per reference §1.3: C ≈ 1.21 reproduces M79APCLC for STS at 1.0-cal
    thickness, normal obliquity. We verify the kernel uses C=1.21 for
    homogeneous armor by default and yields a sensible V_NBL."""
    inp = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=0.0,
        plate_thickness_in=16.0,  # T/D = 1.0 caliber
        armor=armor_us_sts_b_wwii,
        shell=shell_us_ap_mk8,
    )
    res = DeMarreKernel().compute(inp)
    assert res.intermediates["C_de_marre"] == 1.21
    # Sanity: a 16" gun must have a multi-thousand-fps NBL through 16" of STS
    assert 1000.0 < res.naval_limit_fps < 5000.0


def test_de_marre_bracket_widens_with_obliquity(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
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
    res = DeMarreKernel().compute(inp)
    assert res.bracket.nbl_low_fps < res.naval_limit_fps < res.bracket.nbl_high_fps
    assert res.bracket.hbl_low_fps < res.holing_limit_fps < res.bracket.hbl_high_fps


# ----- USN Empirical ------------------------------------------------------------


def test_usn_empirical_formula_self_consistency() -> None:
    """Plug V back into T = s·(W/D²)·V²·cos(Ob) and recover T."""
    D, W, Ob = 14.0, 1500.0, 10.0
    T = 9.0
    v = usn_empirical_v_nbl(T, D, W, Ob)
    s = 5.091e-7
    t_check = s * (W / D**2) * v**2 * math.cos(math.radians(Ob))
    assert abs(t_check - T) < 1e-6


def test_usn_empirical_kernel_warns_always(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    """USN Empirical must always warn — it's a reverse-engineered approximation."""
    inp = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=0.0,
        plate_thickness_in=12.0,
        armor=armor_us_sts_b_wwii,
        shell=shell_us_ap_mk8,
    )
    res = UsnEmpiricalKernel().compute(inp)
    assert res.applicability.level is Applicability.WARN


def test_usn_empirical_nbl_equals_hbl(armor_us_sts_b_wwii, shell_us_ap_mk8) -> None:
    inp = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=10.0,
        plate_thickness_in=12.0,
        armor=armor_us_sts_b_wwii,
        shell=shell_us_ap_mk8,
    )
    res = UsnEmpiricalKernel().compute(inp)
    assert res.naval_limit_fps == res.holing_limit_fps


# ----- Krupp All-Purpose --------------------------------------------------------


def test_krupp_C_table_matches_reference_doc() -> None:
    """Spot-check several entries against naval_penetration_data.md §1.3 Table."""
    assert lookup_krupp_C("DE_380mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.INTACT) == 685.0
    assert lookup_krupp_C("DE_380mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.BROKEN) == 676.0
    assert lookup_krupp_C("DE_283mm_skc34_L44_apc", "DE_KCnA_1934", PlateState.INTACT) == 704.0
    assert lookup_krupp_C("DE_203mm_skc34_L44_apc", "DE_Wh_homogeneous", PlateState.HOMOGENEOUS) == 660.0


def test_krupp_refuses_undocumented_pair(armor_us_class_a_wwii, shell_us_ap_mk8) -> None:
    """No documented C-value for US shell vs US armor → refuse."""
    inp = ShotInputs(
        projectile_diameter_in=16.0,
        projectile_weight_lb=2700.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=0.0,
        plate_thickness_in=12.0,
        armor=armor_us_class_a_wwii,
        shell=shell_us_ap_mk8,
    )
    res = KruppAllPurposeKernel().compute(inp)
    assert res.applicability.level is Applicability.REFUSE
    assert math.isnan(res.naval_limit_fps)


def test_krupp_bismarck_vs_kcna_intact(armor_de_kc_na, shell_de_38cm_apc) -> None:
    """38cm SK C/34 APC vs KC n/A intact at normal obliquity.

    Documented C=685 for this pair (reference §1.3). The Krupp formula is
    known to give lower V_NBL (i.e., overpredict penetration) than FACEHARD —
    Krupp ignores shatter/plug physics. We assert the formula produces a
    finite positive result with the expected C-lookup, and verify monotonicity
    rather than absolute calibration.
    """
    inp = ShotInputs(
        projectile_diameter_in=14.96,
        projectile_weight_lb=1764.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=0.0,
        plate_thickness_in=14.0,
        armor=armor_de_kc_na,
        shell=shell_de_38cm_apc,
    )
    res = KruppAllPurposeKernel().compute(inp)
    assert res.applicability.level is Applicability.OK
    assert res.intermediates["C_krupp"] == 685.0
    assert math.isfinite(res.naval_limit_fps)
    assert 800.0 < res.naval_limit_fps < 3000.0
    # Monotonicity: thicker plate → higher V_NBL
    inp_thicker = ShotInputs(
        projectile_diameter_in=14.96,
        projectile_weight_lb=1764.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        obliquity_deg=0.0,
        plate_thickness_in=18.0,
        armor=armor_de_kc_na,
        shell=shell_de_38cm_apc,
    )
    res_thicker = KruppAllPurposeKernel().compute(inp_thicker)
    assert res_thicker.naval_limit_fps > res.naval_limit_fps


def test_krupp_obliquity_secant_correction(armor_de_kc_na, shell_de_38cm_apc) -> None:
    """Obliquity raises V_NBL via secant correction."""
    base = dict(
        projectile_diameter_in=14.96,
        projectile_weight_lb=1764.0,
        projectile_body_weight_lb=None,
        striking_velocity_fps=2000.0,
        plate_thickness_in=14.0,
        armor=armor_de_kc_na,
        shell=shell_de_38cm_apc,
    )
    inp0 = ShotInputs(obliquity_deg=0.0, **base)
    inp30 = ShotInputs(obliquity_deg=30.0, **base)
    r0 = KruppAllPurposeKernel().compute(inp0)
    r30 = KruppAllPurposeKernel().compute(inp30)
    assert r30.naval_limit_fps > r0.naval_limit_fps
    # secant: 1/cos(30°) = 2/√3 ≈ 1.1547
    assert abs(r30.naval_limit_fps / r0.naval_limit_fps - 1.0 / math.cos(math.radians(30))) < 1e-9


def test_krupp_C_table_has_all_expected_keys() -> None:
    """Sanity: the table has every entry mentioned in reference doc §1.3."""
    expected_pairs = {
        ("DE_15cm_skc25_L37_apc", "DE_Wh_homogeneous"),
        ("DE_15cm_skc25_L37_apc", "DE_KCnA_1934"),
        ("DE_203mm_skc34_L44_apc", "DE_Wh_homogeneous"),
        ("DE_203mm_skc34_L44_apc", "DE_KCnA_1934"),
        ("DE_283mm_skc34_L44_apc", "DE_Wh_homogeneous"),
        ("DE_283mm_skc34_L44_apc", "DE_KCnA_1934"),
        ("DE_380mm_skc34_L44_apc", "DE_Wh_homogeneous"),
        ("DE_380mm_skc34_L44_apc", "DE_KCnA_1934"),
    }
    seen = {(k.shell_id, k.armor_id) for k in KRUPP_C_TABLE}
    for pair in expected_pairs:
        assert pair in seen, f"missing Krupp C-table entry for {pair}"
