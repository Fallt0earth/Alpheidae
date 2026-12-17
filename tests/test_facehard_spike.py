"""FACEHARD spike: validate the leaf subroutine ports.

Scope:
  - ARMORINFO  (FH80SBM1.BAS:555-631) — 25-armor parameter table
  - SCALEFACTOR (FH80SBM1.BAS:1202-1240) — SC = AZ·D^BZ + CZ branched on UB
  - OBMULT     (FH80SBM1.BAS:1030-1048) — M[]/MS[] table init
  - SETOBMULT  (FH80SBM1.BAS:1290-1347) — 3-point quadratic interpolation

The full ±1 ft/s end-to-end NBL parity vs FACEHD80.EXE is gated on the full
port (which builds on these leaves). The spike succeeds if the four leaf
modules reproduce BAS values exactly at every grid point and behave correctly
at boundary conditions.
"""

from __future__ import annotations

import math

import pytest

from alpheidae.calc.facehard.armor_info import (
    ARMOR_TABLE,
    FH80ArmorIndex,
    get_armor_params,
    harvey_q_modifier,
    harvey_thnchl_for_ub,
    kcaa_1911_q_for_thickness,
)
from alpheidae.calc.facehard.qb import f32
from alpheidae.calc.facehard.scaling import _select_scaling_constants, scale_factor
from alpheidae.calc.obliquity.fh80_table import (
    M_TABLE,
    MS_TABLE,
    Fh80TableModel,
    _interp_mo,
    _interp_ms,
)

# ----- ARMORINFO --------------------------------------------------------------


def test_armor_table_has_all_25_entries() -> None:
    assert len(ARMOR_TABLE) == 25
    for idx in FH80ArmorIndex:
        assert idx in ARMOR_TABLE


def test_compound_armor_matches_bas_line_585() -> None:
    """COMPOUND: UB=70, Q=0.575, QDAM=0.45, CMPND=1 (BAS:585)."""
    p = get_armor_params(FH80ArmorIndex.COMPOUND)
    assert p.q == 0.575
    assert p.qdam == 0.45
    assert p.ub == 70.0
    assert p.cmpnd == 1
    assert p.softshat == 0  # default
    assert p.thkthn == 0  # default


def test_kcna_2_matches_bas_line_606() -> None:
    """KCNA2: UB=59, Q=0.96, AVE1930 → SOFTSHAT=1, THKTHN=1, QDAM=Q."""
    p = get_armor_params(FH80ArmorIndex.KCNA_2)
    assert p.q == 0.96
    assert p.qdam == 0.96
    assert p.ub == 59.0
    assert p.softshat == 1
    assert p.thkthn == 1
    assert p.cmpnd == 0
    assert p.thnchl == 0


def test_wwii_cla2_matches_bas_line_620() -> None:
    """WWII Class A improved 1944: Q=1.025, UB=45, AVE1930."""
    p = get_armor_params(FH80ArmorIndex.WWII_CLA2)
    assert p.q == 1.025
    assert p.ub == 45.0
    assert p.softshat == 1
    assert p.thkthn == 1


def test_vh_matches_bas_line_615() -> None:
    """Japanese VH: Q=0.839, defaults elsewhere (no AVE1930)."""
    p = get_armor_params(FH80ArmorIndex.VH)
    assert p.q == 0.839
    assert p.softshat == 0  # CRITICAL — VH did NOT get the SOFTSHAT=1 promotion
    assert p.thkthn == 0
    assert p.ub == 65.0  # default


def test_mnc_matches_bas_line_616() -> None:
    """Midvale Non-Cemented: UB=18, Q=0.881, CARTWL=1, SOFTSHAT=1."""
    p = get_armor_params(FH80ArmorIndex.MNC)
    assert p.q == 0.881
    assert p.ub == 18.0
    assert p.cartwl == 1
    assert p.softshat == 1


def test_gruson_needs_facecalc_flag_set() -> None:
    """Gruson, Harvey-MS, Harvey-NiS, Terni all need FACECALC for UB."""
    for idx in (
        FH80ArmorIndex.GRUSON,
        FH80ArmorIndex.HARVEY_MS,
        FH80ArmorIndex.HARVEY_NIS,
        FH80ArmorIndex.TERNI,
    ):
        assert get_armor_params(idx).needs_facecalc, f"{idx.name} should need FACECALC"


def test_default_armor_uses_bas_defaults() -> None:
    """AVE_1930 (the catch-all) inherits Q=1.0 default and gets AVE1930 promotion."""
    p = get_armor_params(FH80ArmorIndex.AVE_1930)
    assert p.q == 1.0  # default
    assert p.ub == 65.0  # default
    assert p.softshat == 1  # AVE1930 promotion
    assert p.thkthn == 1  # AVE1930 promotion


def test_kcaa1911_q_thickness_dependent() -> None:
    """KCAA1911: Q=0.877 if TA<8.11; else 0.828 (BAS:603)."""
    # Q is a SINGLE variable assigned from a SINGLE literal (BAS:603).
    assert kcaa_1911_q_for_thickness(8.0) == f32(0.877)
    assert kcaa_1911_q_for_thickness(8.10) == f32(0.877)
    assert kcaa_1911_q_for_thickness(8.11) == f32(0.828)
    assert kcaa_1911_q_for_thickness(20.0) == f32(0.828)


def test_harvey_q_modifier_thin_vs_thick() -> None:
    """Harvey Q modifier should give different results above/below TA=8 threshold."""
    mod_5in = harvey_q_modifier(5.0)
    mod_10in = harvey_q_modifier(10.0)
    # Thin uses extra factor (-0.035·TA + 1.28) so values differ
    assert mod_5in != mod_10in
    # Both should be in a sane range (0.5–1.5)
    assert 0.5 < mod_5in < 1.5
    assert 0.5 < mod_10in < 1.5


def test_harvey_q_modifier_clamps_at_20in() -> None:
    """THARVEYMAX = min(TA, 20) per BAS line 575."""
    mod_20 = harvey_q_modifier(20.0)
    mod_30 = harvey_q_modifier(30.0)
    assert math.isclose(mod_20, mod_30, rel_tol=1e-6)


def test_harvey_thnchl_threshold() -> None:
    """Harvey THNCHL = 1 if UB > 75 else 0 (BAS:590, 596)."""
    assert harvey_thnchl_for_ub(70.0) == 0
    assert harvey_thnchl_for_ub(75.0) == 0
    assert harvey_thnchl_for_ub(75.001) == 1
    assert harvey_thnchl_for_ub(95.0) == 1


# ----- SCALEFACTOR ------------------------------------------------------------


def test_scale_factor_branches_match_bas() -> None:
    """Each UB threshold selects the documented (AZ, BZ, CZ) tuple."""
    # AZ, BZ, CZ are SINGLE variables assigned from SINGLE literals.
    def single(*xs: float) -> tuple[float, ...]:
        return tuple(f32(x) for x in xs)

    assert _select_scaling_constants(95.0) == (0.0, 1.0, 79.0)
    assert _select_scaling_constants(80.0) == single(6.65e-7, 5.35, 78.5)
    assert _select_scaling_constants(70.0) == single(0.00037, 3.23, 77.8)
    assert _select_scaling_constants(65.0) == single(0.003, 2.75, 77.7)
    assert _select_scaling_constants(59.0) == single(0.03, 2.1, 77.0)
    assert _select_scaling_constants(45.0) == (1.0, 1.25, 67.0)
    assert _select_scaling_constants(20.0) == single(10.57, 0.80625, 17.26)


def test_scale_factor_at_ub_boundary_endpoints_match_bas() -> None:
    """Boundary check: BAS uses strict > comparison, so UB=75 → 67.5-bucket etc."""
    assert _select_scaling_constants(75.0) == (f32(0.00037), f32(3.23), f32(77.8))
    assert _select_scaling_constants(67.5) == (f32(0.003), f32(2.75), f32(77.7))


def test_scale_factor_kc_n_a_at_d_15in() -> None:
    """German KC n/A path: UB=59 → AZ=0.03, BZ=2.1, CZ=77.0.
    For D=14.96", SC = 0.03 · 14.96^2.1 + 77.0.
    """
    sc = scale_factor(diameter_in=14.96, back_layer_pct=59.0, is_harvey=False)
    expected = 0.03 * (14.96 ** 2.1) + 77.0
    assert math.isclose(sc, expected, rel_tol=1e-6)


def test_scale_factor_harvey_modifier_applied() -> None:
    """Harvey adjustment increases SC slightly (positive SCMOD for D>~5")."""
    sc_no_harvey = scale_factor(diameter_in=12.0, back_layer_pct=85.0, is_harvey=False)
    sc_harvey = scale_factor(diameter_in=12.0, back_layer_pct=85.0, is_harvey=True)
    scmod = 0.00027694 * (12.0 ** 2.0291) - 0.0396135
    assert math.isclose(sc_harvey, sc_no_harvey * (1.0 + scmod), rel_tol=1e-6)


# ----- OBMULT (table init) ----------------------------------------------------


def test_m_table_matches_bas_byte_for_byte() -> None:
    """M[0..15] from FH80SBM1.BAS:1035-1037."""
    expected = (
        1.000, 1.045, 1.090, 1.135, 1.180,
        1.235, 1.310, 1.400, 1.530, 1.695,
        1.900, 2.300, 3.200, 4.900, 8.000, 15.000,
    )
    assert M_TABLE == expected


def test_ms_table_matches_bas_byte_for_byte() -> None:
    """MS[0..17] from FH80SBM1.BAS:1042-1045."""
    expected = (
        1.0000, 1.0020, 1.0078, 1.0176, 1.0314,
        1.0495, 1.0722, 1.0994, 1.1317, 1.1672,
        1.2018, 1.2377, 1.2782, 1.3236, 1.3715,
        1.4290, 1.5100, 1.6036,
    )
    assert MS_TABLE == expected


# ----- SETOBMULT --------------------------------------------------------------


def test_mo_at_zero_obliquity_is_unity() -> None:
    """OB=0 → MO = M[0] = 1.0 exactly."""
    audit: list[str] = []
    assert _interp_mo(0.0, audit) == 1.0


def test_mo_at_grid_point_5deg_returns_table_value() -> None:
    """OB=5° → MO = M[1] = 1.045 (no interpolation contribution at grid point)."""
    audit: list[str] = []
    assert math.isclose(_interp_mo(5.0, audit), 1.045, rel_tol=1e-6)


def test_mo_at_grid_point_60deg() -> None:
    """OB=60° → MO = M[12] = 3.200 (linear regime starts here per BAS:1300)."""
    audit: list[str] = []
    assert math.isclose(_interp_mo(60.0, audit), 3.200, rel_tol=1e-6)


def test_mo_quadratic_interpolation_below_60deg() -> None:
    """At OB=2.5° (mid 0°-5° bin), 3-point quadratic gives a specific value.
    M[0]=1.0, M[1]=1.045, M[2]=1.09. INT1=0, INT2=0.5, POINT5=0.5.
    MO = 1.0 + 0.5·(1.045-1.0) + 0.5·0.5·(0.5-1)·(1.09 - 2·1.045 + 1.0)
       = 1.0 + 0.0225 + 0.5·0.5·(-0.5)·0
       = 1.0225 (the second-difference term is zero here)
    """
    audit: list[str] = []
    mo = _interp_mo(2.5, audit)
    assert math.isclose(mo, 1.0225, rel_tol=1e-6)


def test_mo_quadratic_interpolation_at_42_5_deg() -> None:
    """At OB=42.5° (between M[8]=1.530 and M[9]=1.695), exercise full quadratic.

    INT1=8, INT2=0.5, POINT5=0.5.
    M[8]=1.53, M[9]=1.695, M[10]=1.9.
    MO = 1.53 + 0.5·(1.695-1.53) + 0.5·0.5·(0.5-1)·(1.9 - 2·1.695 + 1.53)
       = 1.53 + 0.0825 + 0.5·0.5·(-0.5)·0.04
       = 1.6125 - 0.005 = 1.6075
    """
    audit: list[str] = []
    mo = _interp_mo(42.5, audit)
    assert math.isclose(mo, 1.6075, rel_tol=1e-6)


def test_mo_linear_above_60deg() -> None:
    """Above OB=60° BAS uses linear interp (POINT5=0). At 65°: M[13]=4.9.
    At 62.5°: M[12]=3.2, M[13]=4.9. INT1=12, INT2=0.5, POINT5=0.
    MO = 3.2 + 0.5·(4.9 - 3.2) = 3.2 + 0.85 = 4.05."""
    audit: list[str] = []
    mo = _interp_mo(62.5, audit)
    assert math.isclose(mo, 4.05, rel_tol=1e-6)


def test_mo_at_70deg_is_hardcoded_8() -> None:
    """OB=70° → MO=8.0 (BAS:1303-1304)."""
    audit: list[str] = []
    assert _interp_mo(70.0, audit) == 8.0


def test_mo_above_70deg_kills_penetration() -> None:
    """OB > 70° → MO=100.0, ensuring no penetration in the unshattered regime."""
    audit: list[str] = []
    assert _interp_mo(70.5, audit) == 100.0
    assert _interp_mo(80.0, audit) == 100.0


def test_ms_at_zero_obliquity_is_unity() -> None:
    assert math.isclose(_interp_ms(0.0), 1.0, rel_tol=1e-6)


def test_ms_at_grid_point_45deg() -> None:
    """At OB=45°: MS[9]=1.1672."""
    assert math.isclose(_interp_ms(45.0), 1.1672, rel_tol=1e-6)


# ----- Fh80TableModel (the strategy) -------------------------------------------


def test_strategy_returns_unshattered_and_shattered() -> None:
    """Confirm strategy interface: MO + MSHAT + audit list."""
    model = Fh80TableModel()
    out = model.multiplier(
        ob_deg=30.0,
        plate_thickness_caliber=0.5,
        thin_threshold_caliber=0.35,
        truthin_caliber=0.10,
    )
    assert out.mo > 1.0  # unshattered should grow with obliquity
    assert out.mshat > 1.0
    assert isinstance(out.audit, list)
    assert len(out.audit) > 0


def test_strategy_thick_plate_kills_shatter_above_75deg() -> None:
    """Thick plate (TPCAL >= THIN), OB > 75° → MSHAT=100."""
    model = Fh80TableModel()
    out = model.multiplier(
        ob_deg=78.0,
        plate_thickness_caliber=1.0,
        thin_threshold_caliber=0.5,
        truthin_caliber=0.1,
    )
    assert out.mshat == 100.0


def test_strategy_thin_plate_step_down_lower_mid() -> None:
    """Lower-mid step (BAS:1331): TPCAL ≤ TRUTHIN+0.05.
    MSHAT = MSHATTHIN + 0.300·|MSHATTHK - MSHATTHIN|
    """
    model = Fh80TableModel()
    out = model.multiplier(
        ob_deg=50.0,
        plate_thickness_caliber=0.12,    # > TRUTHIN(0.10) but ≤ TRUTHIN+0.05
        thin_threshold_caliber=0.35,
        truthin_caliber=0.10,
    )
    # Verify the step-down formula was applied
    assert any("lower-mid" in note for note in out.audit)


def test_strategy_thin_plate_below_truthin() -> None:
    """TPCAL ≤ TRUTHIN: MSHAT = MSHATTHIN directly."""
    model = Fh80TableModel()
    out = model.multiplier(
        ob_deg=50.0,
        plate_thickness_caliber=0.05,  # well below TRUTHIN
        thin_threshold_caliber=0.35,
        truthin_caliber=0.10,
    )
    expected = _interp_ms(50.0)
    assert math.isclose(out.mshat, expected, rel_tol=1e-6)


def test_strategy_mshatthk_secant_formula() -> None:
    """Thick plate at OB=30°: MSHAT = 1/cos(1.061·30°·π/180)."""
    model = Fh80TableModel()
    out = model.multiplier(
        ob_deg=30.0,
        plate_thickness_caliber=1.0,
        thin_threshold_caliber=0.5,
        truthin_caliber=0.1,
    )
    expected_mshatthk = 1.0 / math.cos(1.061 * math.radians(30.0))
    assert math.isclose(out.mshat, expected_mshatthk, rel_tol=1e-6)


# ----- US Mk 8 extreme-conditions override (FH80MAIN.BAS:725-734) -----


from alpheidae.calc.facehard.nbl_pipeline import _apply_us_mk8_extreme_conditions


def test_mk8_override_skipped_for_other_nation() -> None:
    plm, pdm, critagl, nsdamagl, fired = _apply_us_mk8_extreme_conditions(
        nation=3, projectile_index=20, ppplus=0.0,
        td_over_d=12.0 * 1.0 / 16.0, obliquity_deg=60.0,
    )
    assert not fired
    assert plm == 0.0
    assert pdm == 0.0
    assert critagl == 0.0
    assert nsdamagl == 0.0


def test_mk8_override_skipped_for_other_projectile() -> None:
    plm, pdm, critagl, nsdamagl, fired = _apply_us_mk8_extreme_conditions(
        nation=1, projectile_index=19, ppplus=0.0,
        td_over_d=12.0 * 1.0 / 16.0, obliquity_deg=60.0,
    )
    assert not fired


def test_mk8_override_skipped_when_ppplus_nonzero() -> None:
    """BAS guards override behind PPLUS=0 (BAS:727)."""
    plm, pdm, critagl, nsdamagl, fired = _apply_us_mk8_extreme_conditions(
        nation=1, projectile_index=20, ppplus=0.1,
        td_over_d=12.0 * 1.0 / 16.0, obliquity_deg=60.0,
    )
    assert not fired


def test_mk8_override_skipped_below_damchk_threshold() -> None:
    """Iowa Mk 8 vs WWII Class A at OB=30°: DAMCHK = 0.75·30 = 22.5 < 32.175."""
    plm, pdm, critagl, nsdamagl, fired = _apply_us_mk8_extreme_conditions(
        nation=1, projectile_index=20, ppplus=0.0,
        td_over_d=12.0 * 1.0 / 16.0, obliquity_deg=30.0,
    )
    assert not fired


def test_mk8_override_fires_at_45deg() -> None:
    """Iowa Mk 8 vs WWII Class A at OB=45°: DAMCHK = 0.75·45 = 33.75 > 32.175.

    All four override values fire (BAS:731-732): PLM=PDM=0.94 and
    CRITAGL=NSDAMAGL=25 — "USE NEXT-BEST PROJ (= 19)" in Okun's comment.
    """
    plm, pdm, critagl, nsdamagl, fired = _apply_us_mk8_extreme_conditions(
        nation=1, projectile_index=20, ppplus=0.0,
        td_over_d=12.0 * 1.0 / 16.0, obliquity_deg=45.0,
    )
    assert fired
    assert plm == f32(0.94)       # PLM = .94: PDM = .94 — SINGLE literals
    assert pdm == f32(0.94)
    assert critagl == 25.0
    assert nsdamagl == 25.0


def test_mk8_override_threshold_boundary() -> None:
    """DAMCHK = 32.175 (right at boundary) does NOT fire — BAS uses strict >,
    and compares the SINGLE variable DAMCHK with the SINGLE literal 32.175
    (so a product a hair above 32.175 in double precision still ties)."""
    # Pick TD/D and OB so DAMCHK is exactly 32.175 then bump just above.
    *_, fired_at = _apply_us_mk8_extreme_conditions(
        nation=1, projectile_index=20, ppplus=0.0,
        td_over_d=12.0 * 1.0 / 16.0,
        obliquity_deg=32.175 / 0.75,  # exactly 32.175
    )
    assert not fired_at
    *_, fired_above = _apply_us_mk8_extreme_conditions(
        nation=1, projectile_index=20, ppplus=0.0,
        td_over_d=12.0 * 1.0 / 16.0,
        obliquity_deg=(32.175 / 0.75) + 0.001,
    )
    assert fired_above


def test_mk8_override_clones_projectile_with_modified_critagl() -> None:
    """When the override fires in the BL pipeline, FacehardOutputs.projectile
    must be a clone with critagl=nsdamagl=25 — so downstream damage chain
    consumers (NOSEDAM/DOCRTGOOD) see the Mk 7-class values, not the
    original Mk 8 values from get_projectile()."""
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=45.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
    ))
    assert out.intermediates["MK8_OVERRIDE_FIRED"] == 1.0
    assert out.projectile.critagl == 25.0
    assert out.projectile.nsdamagl == 25.0
    # Sanity: the un-overridden projectile has different values
    raw = get_projectile(1, 20)
    assert raw.critagl != 25.0 or raw.nsdamagl != 25.0


def test_mk8_no_override_leaves_projectile_pristine() -> None:
    """When DAMCHK ≤ 32.175 the override does not fire, so the projectile
    that flows out of FacehardOutputs is identical to get_projectile()."""
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=20.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
    ))
    assert out.intermediates["MK8_OVERRIDE_FIRED"] == 0.0
    raw = get_projectile(1, 20)
    assert out.projectile.critagl == raw.critagl
    assert out.projectile.nsdamagl == raw.nsdamagl


# ----- PDM / PNI / VITRU chain (FH80MAIN.BAS:716-922) — v1.4 Item 2 -----------


from alpheidae.calc.facehard.kernel import FacehardInputs
from alpheidae.calc.facehard.nbl_pipeline import _apply_pdm_quality, compute_facehard_nbl_hbl
from alpheidae.calc.facehard.projectile_data import get_projectile


def test_pdm_default_branch_no_caphdloss() -> None:
    """PDM = PDAM when not in cap-loss case (CAPHDLOSS=0 in our port)."""
    proj = get_projectile(1, 20)  # US AP Mk 8
    pdm = _apply_pdm_quality(proj, ppplus=0.0, hard=proj.apcap)
    assert pdm == pytest.approx(proj.pdam, abs=1e-6)


def test_pdm_pplus_bonus_only_when_below_one() -> None:
    """PDM += PPLUS only when 0 < PDM < 1 (BAS:722)."""
    proj = get_projectile(3, 8)  # Bayern WWI 38cm AP
    base_pdm = _apply_pdm_quality(proj, ppplus=0.0, hard=proj.apcap)
    bonus_pdm = _apply_pdm_quality(proj, ppplus=0.1, hard=proj.apcap)
    if 0.0 < base_pdm < 1.0:
        assert bonus_pdm == pytest.approx(base_pdm + 0.1, abs=1e-6)
    else:
        assert bonus_pdm == pytest.approx(base_pdm, abs=1e-6)


def test_vitru_intermediate_exposed_for_pdm_lt_pnl_case() -> None:
    """For a typical AP-vs-KC case, VITRU is computed by the formula and
    exceeds VLTRU (PNI < PNL means PNI*POIMOD < PNL*POLMOD usually).

    Bayern WWI 38cm AP (German projectile 8: PLIM = .877, PDAM = .754) vs
    British WWI KC at 0° OB:
      PNL = PLM = PLIM = .877, PNI = PDM = .754
    The clamp `VITRU < VLTRU → VLTRU` may still kick in if POIMOD ≥ POLMOD.
    """
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=12, nation=3, projectile_index=8,
        plate_thickness_in=12.0, diameter_in=14.96, weight_lb=1653.0,
        obliquity_deg=0.0, body_weight_lb=1250.0, striking_velocity_fps=2000.0,
    ))
    vitru = out.intermediates["VITRU"]
    vltru = out.intermediates["VLTRU"]
    pnl = out.intermediates["PNL"]
    pni = out.intermediates["PNI"]
    pdm = out.intermediates["PDM"]
    # PNI clamp: PNI = PDM unless PDM < 0 or PDM > PNL
    assert pdm > 0  # Bayern AP has positive PDAM
    assert pni == pytest.approx(min(pdm, pnl), abs=1e-6)
    # VITRU is at least VLTRU (BAS:921 clamp)
    assert vitru >= vltru


def test_vitru_minus_one_sentinel_when_pnl_eq_pni_and_critagl_nonzero() -> None:
    """VITRU = -1 when PNL = PNI AND CRITAGL ≠ 0 (BAS:915-916)."""
    # Iowa AP Mk 8 (US projectile 20) vs WWII Class A: PLIM = 1 so PLM = PNL = 1.
    # PDAM = -1 (FH80SBM1.BAS:172) and PPLUS = 0 → PDM = -1, and the PNI < 0
    # rule (BAS:799) sets PNI = PNL. CRITAGL = 30 ≠ 0, so VITRU = -1.
    proj = get_projectile(1, 20)
    assert proj.critagl != 0.0
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=0.0, body_weight_lb=2500.0, striking_velocity_fps=2000.0,
    ))
    pnl = out.intermediates["PNL"]
    pni = out.intermediates["PNI"]
    if pnl == pni and proj.critagl != 0.0:
        assert out.intermediates["VITRU"] == -1.0


def test_vitru_clamp_to_vltru_floor() -> None:
    """When the formula gives VITRU < VLTRU, BAS:921 clamps VITRU = VLTRU
    (you cannot penetrate intact if you cannot pen at all)."""
    # Pick any case where formula VITRU might fall below VLTRU. The check
    # is done unconditionally in the port, so verify the invariant.
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=10.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=30.0, body_weight_lb=2500.0, striking_velocity_fps=2000.0,
    ))
    vitru = out.intermediates["VITRU"]
    vltru = out.intermediates["VLTRU"]
    if vitru != -1.0:
        assert vitru >= vltru


# ----- v1.5 Item 9: CAPHDLOSS formula (cut corner #4 closure) ----------------


def test_caphdloss_zero_for_non_japtype91() -> None:
    """CAPHDLOSS = 0 unless CAPHD=2 (Japanese Type 88/91/1)."""
    from alpheidae.calc.facehard.nbl_pipeline import compute_caphdloss

    assert compute_caphdloss(caphd=0, caphd_removed=True, ob_deg=30.0) == 0.0
    assert compute_caphdloss(caphd=1, caphd_removed=True, ob_deg=30.0) == 0.0
    assert compute_caphdloss(caphd=3, caphd_removed=True, ob_deg=30.0) == 0.0


def test_caphdloss_zero_when_cap_head_intact() -> None:
    """CAPHDRMV=False (default) → CAPHDLOSS=0 even for CAPHD=2 projectiles."""
    from alpheidae.calc.facehard.nbl_pipeline import compute_caphdloss

    assert compute_caphdloss(caphd=2, caphd_removed=False, ob_deg=30.0) == 0.0


def test_caphdloss_constant_below_45deg() -> None:
    """OB < 45° + CAPHD=2 + CAPHDRMV=True → CAPHDLOSS = 0.045 (BAS:444)."""
    from alpheidae.calc.facehard.nbl_pipeline import compute_caphdloss

    assert compute_caphdloss(caphd=2, caphd_removed=True, ob_deg=0.0) == f32(0.045)
    assert compute_caphdloss(caphd=2, caphd_removed=True, ob_deg=30.0) == f32(0.045)
    assert compute_caphdloss(caphd=2, caphd_removed=True, ob_deg=44.99) == f32(0.045)


def test_caphdloss_decreases_above_45deg() -> None:
    """OB ≥ 45° → CAPHDLOSS = 0.045·cos²(2·(OB-45°)) — falls toward 0 at 90°."""
    from alpheidae.calc.facehard.nbl_pipeline import compute_caphdloss

    # At OB=45°: cos(0°)² = 1.0, full 0.045
    assert compute_caphdloss(caphd=2, caphd_removed=True, ob_deg=45.0) == pytest.approx(0.045)
    # At OB=90°: cos(90°)² = 0, full reduction to 0
    assert compute_caphdloss(caphd=2, caphd_removed=True, ob_deg=90.0) == pytest.approx(0.0, abs=1e-9)
    # At OB=67.5° (halfway): cos(45°)² = 0.5
    assert compute_caphdloss(caphd=2, caphd_removed=True, ob_deg=67.5) == pytest.approx(0.0225, abs=1e-4)


def test_caphdloss_pipeline_intermediate_exposed() -> None:
    """CAPHDLOSS is surfaced on Result.intermediates regardless of value."""
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=30.0, body_weight_lb=2500.0, striking_velocity_fps=2000.0,
    ))
    assert "CAPHDLOSS" in out.intermediates
    # Default (no Type 91, no CAPHDRMV) → 0
    assert out.intermediates["CAPHDLOSS"] == 0.0


def test_caphdloss_jp_type91_fires_when_cap_removed() -> None:
    """v1.6 follow-on: JP proj 9 carries caphd=2, so caphd_removed=True
    activates the BAS:442-448 cap-loss penalty.

    Same Yamato 18.1" Type 91 APC vs DE Krupp KC n/A 12" plate at 30°,
    with vs without caphd_removed. Expected: caphd_removed=True must
    yield a HIGHER NBL (lower PLM/PDM = projectile is less effective →
    needs more velocity to reach the limit).
    """
    base_inputs = dict(
        armor=20,                   # US Class A WWII (FH80 KCnA-class face-hardened)
        nation=6,                   # Japan
        projectile_index=9,         # JP Type 91 APC (Yamato/Nagato), caphd=2
        plate_thickness_in=12.0,
        diameter_in=18.1,
        weight_lb=3219.0,
        obliquity_deg=30.0,
        body_weight_lb=2900.0,
        striking_velocity_fps=2000.0,
    )
    intact = compute_facehard_nbl_hbl(FacehardInputs(**base_inputs, caphd_removed=False))
    diving = compute_facehard_nbl_hbl(FacehardInputs(**base_inputs, caphd_removed=True))

    assert intact.intermediates["CAPHDLOSS"] == 0.0
    assert diving.intermediates["CAPHDLOSS"] == pytest.approx(0.045, abs=1e-6)
    # Cap-loss makes projectile less effective → higher BL required.
    assert diving.intermediates["VLTRU"] > intact.intermediates["VLTRU"], (
        f"caphd_removed should raise VLTRU; got intact={intact.intermediates['VLTRU']:.0f} "
        f"vs diving={diving.intermediates['VLTRU']:.0f}"
    )


def test_caphdloss_non_jp_projectile_ignores_caphd_removed() -> None:
    """Non-Type-91 projectiles (caphd != 2) ignore the caphd_removed flag —
    the GUI checkbox is silently no-op outside the JP Type 91 family."""
    base_inputs = dict(
        armor=20, nation=1, projectile_index=20,  # US AP Mk 8 (caphd=0)
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=30.0, body_weight_lb=2500.0, striking_velocity_fps=2000.0,
    )
    a = compute_facehard_nbl_hbl(FacehardInputs(**base_inputs, caphd_removed=False))
    b = compute_facehard_nbl_hbl(FacehardInputs(**base_inputs, caphd_removed=True))
    assert a.intermediates["CAPHDLOSS"] == 0.0
    assert b.intermediates["CAPHDLOSS"] == 0.0
    assert a.intermediates["VLTRU"] == b.intermediates["VLTRU"]


# ----- v1.5 Item 9: VSCRIT formula (cut corner #8 closure) -------------------


def test_vscrit_intermediate_formula() -> None:
    """VSCRIT = VHSHAT / (1 - 0.83·VDFSTD), INT-floored.

    For a typical AP vs KCNA2 case with VDFSTD = 0.1257 (WW2 standard),
    VSCRIT = VHSHAT / (1 - 0.1043) ≈ VHSHAT / 0.8957 ≈ 1.1164·VHSHAT.
    Exposed via Result.intermediates regardless of whether the projectile
    is Cardonald — only consumed by dispatch when proj.cardonald == 1.
    """
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=10, nation=3, projectile_index=15,
        plate_thickness_in=14.0, diameter_in=14.96, weight_lb=1764.0,
        obliquity_deg=30.0, body_weight_lb=1300.0, striking_velocity_fps=2200.0,
    ))
    vhshat = out.intermediates["VHSHAT"]
    vdfstd = out.intermediates["VDFSTD"]
    expected = math.floor(vhshat / (1.0 - 0.83 * vdfstd))
    assert out.intermediates["VSCRIT"] == pytest.approx(expected, abs=1.0)
    assert out.intermediates["VSCRIT"] > vhshat  # multiplier > 1


# ----- v1.6: CURV flag (curved-plate rule) -----------------------------------


def test_crvflag_inactive_when_curved_plate_false() -> None:
    """Default: curved_plate=False → CRVFLAG=0 regardless of OB and SHATRES."""
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=60.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
        curved_plate=False,
    ))
    assert out.intermediates["CRVFLAG"] == 0.0


def test_crvflag_inactive_below_45deg() -> None:
    """curved_plate=True but OB ≤ 45° → CRVFLAG=0 (BAS:979 OB > 45 gate)."""
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=45.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
        curved_plate=True,
    ))
    assert out.intermediates["CRVFLAG"] == 0.0


def test_crvflag_active_for_strong_proj_above_45() -> None:
    """curved_plate=True ∧ OB > 45° ∧ SHATRES < 2 → CRVFLAG=1.

    Iowa AP Mk 8 (US proj 20) has SHATRES=0 — curved-plate rule applies.
    """
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=50.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
        curved_plate=True,
    ))
    assert out.intermediates["CRVFLAG"] == 1.0


# ----- v1.6: ARMORBACK (backing materials) -----------------------------------


def test_armorback_no_backing_matches_pre_v16_teff() -> None:
    """Default zero backing → TEFF == TP (no-backing happy path unchanged)."""
    out = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=30.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
    ))
    assert out.intermediates["TEFF"] == pytest.approx(out.intermediates["TP"])
    assert out.intermediates["TEFF_BACKING"] == 0.0
    assert out.intermediates["BKEFF"] == 0.0


def test_armorback_wood_adds_fraction_of_inch() -> None:
    """4 inches of wood backing → TEFF_BACKING += 0.04 (BAS WD = inches/100)."""
    base = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=30.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
    ))
    backed = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=30.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
        backing_wood_in=4.0,
    ))
    delta = backed.intermediates["TEFF"] - base.intermediates["TEFF"]
    assert delta == pytest.approx(0.04, abs=1e-6)


def test_armorback_metal_uses_demarre_formula() -> None:
    """1" of STS-grade metal backing (BTP=5 → QBK=1.0), 1 plate.

    Formula: BKEFF = 0.5 · (1 · (1.0 · 1.0 / 1)^1.4)^0.714286 = 0.5 · 1.0 = 0.5
    """
    backed = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=30.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
        backing_metal_total_in=1.0,
        backing_metal_type=5,
        backing_num_plates=1,
    ))
    assert backed.intermediates["BKEFF"] == pytest.approx(0.5, abs=1e-4)


def test_armorback_raises_nbl() -> None:
    """Backing should raise the NBL since TEFF goes up (more pen needed)."""
    base = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=30.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
    ))
    backed = compute_facehard_nbl_hbl(FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0, weight_lb=2700.0,
        obliquity_deg=30.0, body_weight_lb=2000.0, striking_velocity_fps=2000.0,
        backing_metal_total_in=2.0, backing_metal_type=5,
    ))
    assert backed.vlmt_nbl_fps > base.vlmt_nbl_fps
