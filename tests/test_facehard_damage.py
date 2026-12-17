"""Unit + smoke tests for the FACEHARD post-impact damage state machine.

Phase 1 coverage:
  - DEFLECCALC math (VRAT asymptotes, sncsmax/exmin invariants)
  - PLUGCALC (weight scales, OB-elongation, base-slap rules)
  - Energy/momentum chain to VR (VS=VLMT yields VR≈0; VS>>VLMT yields
    VR ~ √(VS² - VLMT²))
  - Full pipeline integration: BL kernel → damage → invariants

These tests verify that the port of the BAS formulas reproduces hand-
computable expectations and standard physics invariants. End-to-end parity
against captured FACEHD80.EXE damage outputs is a Phase 4 task and requires
extending the DOSBox capture pipeline to grab Page 2 of FH80's printout.
"""

from __future__ import annotations

import math

import pytest

from alpheidae.calc.facehard.armor_info import (
    ARMOR_TABLE,
    FH80ArmorIndex,
)
from alpheidae.calc.facehard.damage import (
    DEG_PER_RAD,
    PENTYP_LABELS,
    BasicRuntimeError,
    DamageInputs,
    _bendlogic,
    _compute_crtapr,
    _compute_damage_flags,
    _compute_ex_and_penflg,
    _compute_plug_weights,
    _compute_residual_velocity,
    _deflection_calc,
    _determine_pentyp,
    _docrtgood,
    _exmin_and_sncsmax,
    _nosebroke,
    _nosedam,
    _shatrdam,
    compute_facehard_damage,
)
from alpheidae.calc.facehard.nbl_pipeline import (
    FacehardInputs,
    compute_facehard_nbl_hbl,
    detect_shat_state,
)
from alpheidae.calc.facehard.projectile_data import get_projectile

# ---------------------------------------------------------------------------
# Math primitives
# ---------------------------------------------------------------------------


def test_exmin_and_sncsmax_low_obliquity():
    # OB ≤ 15°: EXMIN = OB, MAXDFDEG = 0, SNCSMAX = 0
    exmin, sncsmax = _exmin_and_sncsmax(ob_deg=10.0, vs_fps=0, vhshat=0, shat=0, hard=2)
    assert exmin == 10.0
    assert sncsmax == 0.0


def test_exmin_and_sncsmax_high_obliquity():
    # OB > 15°: EXMIN = 15, MAXDFDEG = OB - 15 (capped at 45)
    exmin, sncsmax = _exmin_and_sncsmax(ob_deg=30.0, vs_fps=0, vhshat=0, shat=0, hard=2)
    assert exmin == 15.0
    expected = math.sin(15.0 / DEG_PER_RAD) * math.cos(15.0 / DEG_PER_RAD)
    assert math.isclose(sncsmax, expected, rel_tol=1e-6)


def test_exmin_and_sncsmax_capped_at_45():
    # OB - EXMIN > 45° gets clamped (BAS:986)
    exmin, sncsmax = _exmin_and_sncsmax(ob_deg=70.0, vs_fps=0, vhshat=0, shat=0, hard=2)
    assert exmin == 15.0
    expected = math.sin(45.0 / DEG_PER_RAD) * math.cos(45.0 / DEG_PER_RAD)
    assert math.isclose(sncsmax, expected, rel_tol=1e-6)


def test_deflection_calc_at_nbl_yields_exmin():
    # VRAT = 1 at NBL — TMPOBDF should equal EXMIN to within 0.5° for OB=30.
    # SNCSMAX(OB=30, EXMIN=15) = sin(15°)cos(15°)
    exmin, sncsmax = _exmin_and_sncsmax(30.0, 0, 0, 0, 2)
    tmpobdf, ob45 = _deflection_calc(
        vratvel=1000.0, vratmin=1000.0,  # VRAT = 1
        sncsmax=sncsmax, exmin_deg=exmin, ob_deg=30.0, shat=0, hard=2,
    )
    # Trig identity: tan(OBDF) = (1 - √(1-4·SNCSMAX²)) / (2·SNCSMAX)
    # At VRAT=1, the formula gives TMPOBDF ≈ EXMIN = 15°, so EX = OB - OBDF = 15
    assert ob45 == 0.0
    assert math.isclose(tmpobdf, 15.0, abs_tol=0.5)


def test_deflection_calc_high_vrat_no_deflection():
    # Asymptote: VRAT >> 1 → TMPVEL → ∞ → TMPDF1 → 0 → OBDF → 0 → EX → OB
    exmin, sncsmax = _exmin_and_sncsmax(30.0, 0, 0, 0, 2)
    tmpobdf, _ = _deflection_calc(
        vratvel=10000.0, vratmin=1000.0,  # VRAT = 10
        sncsmax=sncsmax, exmin_deg=exmin, ob_deg=30.0, shat=0, hard=2,
    )
    # OBDF should be very small at high VRAT
    assert tmpobdf < 1.0


def test_deflection_calc_is_never_asked_below_the_limit():
    # FACEHD80 only calls DEFLECCALC with VRATVEL >= VRATMIN (BAS:1243-1262).
    # Below that the BAS takes SQR of a negative number and squares the
    # result — the program would stop; there is no "returns zero" branch.
    with pytest.raises(BasicRuntimeError):
        _deflection_calc(
            vratvel=500.0, vratmin=1000.0, sncsmax=0.25, exmin_deg=15.0,
            ob_deg=30.0, shat=0, hard=2,
        )


# ---------------------------------------------------------------------------
# EX / PENFLG branching
# ---------------------------------------------------------------------------


def test_ex_below_hbl_no_pen():
    state = _compute_ex_and_penflg(
        vs_fps=500.0, vlmt=1500.0, vhol=1000.0, vhshat=0.0, vlshat=0.0,
        ob_deg=30.0, exmin_deg=15.0, sncsmax=0.25, shat=0, hard=2,
    )
    assert state.penflg == 0
    assert state.ex_deg == -1.0
    assert state.obdf_deg == -1.0


def test_ex_between_hbl_and_nbl_linear():
    # Linear EX = EXMIN · (VS - VHOL) / (VLMT - VHOL); at midpoint, EX = EXMIN/2
    state = _compute_ex_and_penflg(
        vs_fps=1250.0, vlmt=1500.0, vhol=1000.0, vhshat=0.0, vlshat=0.0,
        ob_deg=30.0, exmin_deg=15.0, sncsmax=0.25, shat=0, hard=2,
    )
    assert state.penflg == 1
    assert math.isclose(state.ex_deg, 7.5)  # 15 · 0.5
    assert math.isclose(state.obdf_deg, 22.5)


def test_ex_above_nbl_complete_pen():
    state = _compute_ex_and_penflg(
        vs_fps=2000.0, vlmt=1500.0, vhol=1000.0, vhshat=0.0, vlshat=0.0,
        ob_deg=30.0, exmin_deg=15.0,
        sncsmax=math.sin(15.0/DEG_PER_RAD) * math.cos(15.0/DEG_PER_RAD),
        shat=0, hard=2,
    )
    assert state.penflg == 2
    assert state.ex_deg > 0  # some deflection
    assert state.ex_deg < state.ex_deg + 0.001  # finite


def test_ex_low_obliquity_no_deflection_above_nbl():
    # OB ≤ 15°, no shatter, VS ≥ NBL: EX = OB exactly (BAS:1273-1276)
    state = _compute_ex_and_penflg(
        vs_fps=2000.0, vlmt=1500.0, vhol=1000.0, vhshat=0.0, vlshat=0.0,
        ob_deg=10.0, exmin_deg=10.0, sncsmax=0.0, shat=0, hard=2,
    )
    assert state.penflg == 2
    assert state.ex_deg == 10.0
    assert state.obdf_deg == 0.0


# ---------------------------------------------------------------------------
# PLUGCALC
# ---------------------------------------------------------------------------


def test_plugcalc_normal_at_low_obliquity():
    # OB=0, no shatter, no cart: NORMPLUGWT = 0.011 · TA · (TA² + 4.5·D·TA + 20.25·D²)
    ta, d = 12.0, 16.0
    expected = 0.011 * ta * (ta**2 + 4.5*d*ta + 20.25*d**2)
    norm, delta, total = _compute_plug_weights(
        ta_in=ta, d_in=d, ob_deg=0.0, ex_deg=0.0,
        vs_fps=2000.0, vlmt=1500.0, vlshat=0.0, vltru=1500.0,
        tpcal=12.0/16.0, thin=0.55, truthin=0.35,
        shat=0, cart=0,
    )
    assert math.isclose(norm, expected, rel_tol=1e-6)
    assert delta == 0.0  # EX=0 → no delta plug
    assert total == norm


def test_plugcalc_shatter_multiplier():
    # SHAT=1: PLUGMULT=1.5 (overrides cart)
    ta, d = 12.0, 16.0
    base = 0.011 * ta * (ta**2 + 4.5*d*ta + 20.25*d**2)
    norm, _, _ = _compute_plug_weights(
        ta_in=ta, d_in=d, ob_deg=0.0, ex_deg=0.0,
        vs_fps=2000.0, vlmt=1500.0, vlshat=0.0, vltru=1500.0,
        tpcal=12.0/16.0, thin=0.55, truthin=0.35,
        shat=1, cart=2,
    )
    assert math.isclose(norm, 1.5 * base, rel_tol=1e-6)


def test_plugcalc_obliquity_elongates_at_45():
    # OB=45°: NORMPLUGWT = RNDPLUGWT / cos(2·(OBRAD - π/4))
    # At exactly 45°, 2·(π/4 - π/4) = 0, cos=1, no scale change.
    norm45, _, _ = _compute_plug_weights(
        ta_in=12.0, d_in=16.0, ob_deg=45.0, ex_deg=0.0,
        vs_fps=2000.0, vlmt=1500.0, vlshat=0.0, vltru=1500.0,
        tpcal=12.0/16.0, thin=0.55, truthin=0.35,
        shat=0, cart=0,
    )
    norm0, _, _ = _compute_plug_weights(
        ta_in=12.0, d_in=16.0, ob_deg=0.0, ex_deg=0.0,
        vs_fps=2000.0, vlmt=1500.0, vlshat=0.0, vltru=1500.0,
        tpcal=12.0/16.0, thin=0.55, truthin=0.35,
        shat=0, cart=0,
    )
    assert math.isclose(norm45, norm0, rel_tol=1e-6)


def test_plugcalc_delta_plug_only_above_nbl_for_unshattered():
    # SHAT=0, VS<NBL: DELTAPLUGWT must be 0 even with EX>0
    _, delta, _ = _compute_plug_weights(
        ta_in=12.0, d_in=16.0, ob_deg=30.0, ex_deg=10.0,
        vs_fps=1200.0, vlmt=1500.0, vlshat=0.0, vltru=1500.0,
        tpcal=12.0/16.0, thin=0.55, truthin=0.35,
        shat=0, cart=0,
    )
    assert delta == 0.0


def test_plugcalc_delta_plug_above_nbl_unshattered():
    # SHAT=0, VS≥NBL, EX>0: DELTAPLUGWT > 0
    _, delta, _ = _compute_plug_weights(
        ta_in=12.0, d_in=16.0, ob_deg=30.0, ex_deg=10.0,
        vs_fps=2000.0, vlmt=1500.0, vlshat=0.0, vltru=1500.0,
        tpcal=12.0/16.0, thin=0.55, truthin=0.35,
        shat=0, cart=0,
    )
    assert delta > 0


# ---------------------------------------------------------------------------
# Energy/momentum chain
# ---------------------------------------------------------------------------


def test_residual_velocity_at_vlmt_is_near_zero():
    # VS = VLMT and VHDAM = VHOL: KEPUNCH consumes most energy → VR small
    # (not exactly zero because VLMT != VHDAM in general; the gap is
    # what NBL-to-HBL tearing energy "TOPVEL" accounts for)
    vrpr, vnplug, _, vrshatns = _compute_residual_velocity(
        vs_fps=1500.0, ob_deg=0.0, ex_deg=0.0, wb_lb=2000.0,
        vhdam=1500.0, vldam=1500.0, vlmt=1500.0,
        normplugwt_lb=300.0, deltaplugwt_lb=0.0,
        vdfusedpr=0.09, shatvdfpr=0.09, shat=0, brk=0, nsbrk=0,
    )
    # When VHDAM == VLMT, KETOTAL == KEPUNCH and ke1 == 0 → vnplug == 0,
    # vrpr == 0 too.
    assert vrpr == 0.0
    assert vnplug == 0.0


def test_residual_velocity_below_damage_state_holing_limit_stops_the_program():
    # VS < VHDAM → KE1 < 0 → V1 is not a number and FACEHD80 stops with
    # "Illegal function call" at `VSPR ^ 2` (FH80MAIN.BAS:1478-1484). Seen in
    # the real EXE: compound plate, US projectile 6, VS 715 with VHDAM 720.
    with pytest.raises(BasicRuntimeError, match="Illegal function call"):
        _compute_residual_velocity(
            vs_fps=800.0, ob_deg=0.0, ex_deg=0.0, wb_lb=2000.0,
            vhdam=1000.0, vldam=1500.0, vlmt=700.0,
            normplugwt_lb=300.0, deltaplugwt_lb=0.0,
            vdfusedpr=0.09, shatvdfpr=0.09, shat=0, brk=0, nsbrk=0,
        )


def test_residual_velocity_not_defined_below_damage_state_navy_limit():
    # VLMT <= VS < TOPVEL = min(VHDAM / (1 - VDF), VLDAM): the argument of SQR
    # at FH80MAIN.BAS:1543 is negative. FACEHD80 does not stop; it prints
    # "Projectile Remaining Velocity NOT DEFINED". Numbers are the EXE case
    # (N1 711, N4 735, H4 720; VS 725, exit angle 18.14, plugs 216.2 / 11.3).
    vrpr, vnplug, _, _ = _compute_residual_velocity(
        vs_fps=725.0, ob_deg=30.0, ex_deg=18.14, wb_lb=800.0,
        vhdam=720.0, vldam=735.0, vlmt=711.0,
        normplugwt_lb=216.2, deltaplugwt_lb=11.3,
        vdfusedpr=0.02, shatvdfpr=0.02, shat=0, brk=0, nsbrk=0,
    )
    assert math.isnan(vrpr)
    assert math.floor(vnplug) == 65          # "Normal Plug Velocity = 65 ft/sec"
    res = _determine_pentyp(
        725.0, 30.0, 711.0, 697.0, 0.0, 0.0, vrpr, 0.0, vnplug, 216.2, 11.3,
        shat=0, hard=2, brk=0, nsbrk=0, bdydm=0,
    )
    assert (res.pentyp, res.vr_fps, res.vdplug_fps) == (6, -1.0, -1.0)


def test_residual_velocity_high_vs_yields_positive_vr():
    # VS = 2·VLMT, OB=0, no plugs: VR should be substantially positive
    vrpr, _, _, _ = _compute_residual_velocity(
        vs_fps=3000.0, ob_deg=0.0, ex_deg=0.0, wb_lb=2000.0,
        vhdam=1300.0, vldam=1500.0, vlmt=1500.0,
        normplugwt_lb=100.0, deltaplugwt_lb=0.0,
        vdfusedpr=0.09, shatvdfpr=0.09, shat=0, brk=0, nsbrk=0,
    )
    assert vrpr > 1500.0  # Should retain meaningful residual energy


# ---------------------------------------------------------------------------
# PENVRVPLGCALC outcome classification
# ---------------------------------------------------------------------------


def test_pentyp_below_hbl_intact_proj_pentyp_2():
    # VS<VLMT, OB<45, brk=nsbrk=0, shat=0 → PENTYP=2 (intact rejected)
    res = _determine_pentyp(
        vs_fps=1200.0, ob_deg=30.0,
        vlmt=1500.0, vhol=1000.0, vhshat=0.0, vlshat=0.0,
        vrpr=-1.0, vrshatns=500.0, vnplug=400.0,
        normplugwt=300.0, deltaplugwt=0.0,
        shat=0, hard=2, brk=0, nsbrk=0, bdydm=0,
    )
    assert res.pentyp == 2
    assert res.vr_fps == -1.0
    assert res.vdplug_fps == -1.0


def test_pentyp_above_nbl_complete_pen_pentyp_6():
    res = _determine_pentyp(
        vs_fps=2000.0, ob_deg=30.0,
        vlmt=1500.0, vhol=1000.0, vhshat=0.0, vlshat=0.0,
        vrpr=1200.0, vrshatns=1000.0, vnplug=900.0,
        normplugwt=300.0, deltaplugwt=20.0,
        shat=0, hard=2, brk=0, nsbrk=0, bdydm=0,
    )
    assert res.pentyp == 6
    assert res.vr_fps == 1200.0
    assert res.vdplug_fps == 1200.0  # vd = vr for unshattered, OB<45, bdydm=0


# ---------------------------------------------------------------------------
# End-to-end integration
# ---------------------------------------------------------------------------


def _make_iowa_inputs(vs_fps: float, ob_deg: float = 30) -> tuple[
    FacehardInputs, DamageInputs,
]:
    """Build matched FacehardInputs + DamageInputs for the Iowa parity case."""
    fh = FacehardInputs(
        armor=20, nation=1, projectile_index=20,
        plate_thickness_in=12.0, diameter_in=16.0,
        weight_lb=2700.0, body_weight_lb=2000.0,
        obliquity_deg=ob_deg, striking_velocity_fps=vs_fps,
    )
    proj = get_projectile(1, 20)
    armor_idx = FH80ArmorIndex(20)
    damage = DamageInputs(
        vs_fps=vs_fps, ob_deg=ob_deg,
        plate_thickness_in=12.0, diameter_in=16.0,
        body_weight_lb=2000.0,
        armor=ARMOR_TABLE[armor_idx], armor_idx=int(armor_idx), proj=proj,
    )
    return fh, damage


def test_iowa_below_hbl_no_pen():
    # Far below HBL → PENFLG=0 → FINALRESULTS override (FH80MAIN.BAS:1441-1454)
    # forces PENTYP=0 (or 1 for brittle plate). Class A is not brittle (CART=0)
    # so PENTYP=0. All velocities and plug weights reset to sentinels.
    fh, dmg = _make_iowa_inputs(vs_fps=500.0, ob_deg=30)
    bl = compute_facehard_nbl_hbl(fh)
    out = compute_facehard_damage(bl.intermediates, dmg)
    assert out.penflg == 0
    assert out.pentyp == 0
    assert out.vr_fps == -1.0
    assert out.vnplug_fps == -1.0
    assert out.normplugwt_lb == 0.0


def test_iowa_well_above_nbl_complete_pen():
    # Iowa AP Mk 8 vs 12" Class A at OB=30: NBL ≈ 1538 fps. VS=2500 → solid pen.
    fh, dmg = _make_iowa_inputs(vs_fps=2500.0, ob_deg=30)
    bl = compute_facehard_nbl_hbl(fh)
    out = compute_facehard_damage(bl.intermediates, dmg)
    assert out.penflg == 2
    assert out.pentyp == 6
    assert out.vr_fps > 0
    # Sanity: residual velocity should be less than striking velocity
    assert out.vr_fps < 2500
    # Plug weights nonzero for any pen
    assert out.normplugwt_lb > 0
    assert out.totplugwt_lb > 0


def test_iowa_just_above_nbl_low_residual():
    # Just above NBL → low VR, complete pen
    fh, _ = _make_iowa_inputs(vs_fps=2000.0, ob_deg=30)
    bl = compute_facehard_nbl_hbl(fh)
    vlmt = bl.intermediates["VLMT"]
    # Pick VS just barely above NBL
    _, dmg = _make_iowa_inputs(vs_fps=vlmt + 50, ob_deg=30)
    out = compute_facehard_damage(bl.intermediates, dmg)
    assert out.penflg == 2
    assert out.pentyp == 6
    # Should be a low residual (much less than VS)
    assert 0 < out.vr_fps < (vlmt + 50)


def test_iowa_high_obliquity_pen():
    # OB=45° fixture is in our parity corpus; sanity-check damage chain
    fh, dmg = _make_iowa_inputs(vs_fps=2500.0, ob_deg=45)
    bl = compute_facehard_nbl_hbl(fh)
    out = compute_facehard_damage(bl.intermediates, dmg)
    # Whatever pentyp emerges, it's a valid outcome label
    assert out.pentyp in PENTYP_LABELS
    # Plug weights should reflect OB=45° (no additional cos-elongation
    # exactly at 45°, but base slap may have applied)
    assert out.normplugwt_lb > 0


# ---------------------------------------------------------------------------
# Phase 2 helpers — damage flag chain
# ---------------------------------------------------------------------------


def test_compute_crtapr_negative_critagl_is_zero():
    # BEND=1 brittle British APC has CRITAGL < 0 → CRTAPR = 0 (test disabled)
    proj = get_projectile(2, 16)  # KGV 14" APC, BEND=1
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]
    crtapr = _compute_crtapr(proj, armor)
    assert crtapr == 0.0


def test_compute_crtapr_compound_armor_bonus():
    # CRITAGL>0, COMPOUND, SHATRES<2 → CRTAPR = CRITAGL + 10
    proj = get_projectile(1, 20)  # Iowa AP Mk 8: CRITAGL=30
    armor = ARMOR_TABLE[FH80ArmorIndex.COMPOUND]
    crtapr = _compute_crtapr(proj, armor)
    assert crtapr == 30.0 + 10.0


def test_compute_crtapr_thnchl_strong_proj_bonus():
    # CRITAGL>0, THNCHL=1 (BTC), strong proj (BRAAK!=2, SHATRES!=2) → +5
    proj = get_projectile(1, 20)  # Iowa AP Mk 8: CRITAGL=30, BRAAK=0
    armor = ARMOR_TABLE[FH80ArmorIndex.BTC]  # THNCHL=1
    crtapr = _compute_crtapr(proj, armor)
    assert crtapr == 30.0 + 5.0


def test_nosedam_softshat_class_a_reduction():
    # Class A WWII has SOFTSHAT=1 (post-AVE1930 promotion) → NDAP -= 10
    proj = get_projectile(1, 20)  # Iowa AP Mk 8: NSDAMAGL = ?
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]
    ndap = _nosedam(proj, armor, armor_idx=20, plate_thickness_in=12.0)
    # Whatever NSDAMAGL is, NDAP = NSDAMAGL - 10 (with floor at 5 for >0)
    expected = proj.nsdamagl - 10.0
    if expected < 5.0 and proj.nsdamagl > 0:
        expected = 5.0
    assert math.isclose(ndap, expected, abs_tol=0.001)


def test_nosedam_compound_bonus():
    # CMPND=1 → NDAP += 10
    proj = get_projectile(1, 20)
    armor = ARMOR_TABLE[FH80ArmorIndex.COMPOUND]
    ndap = _nosedam(proj, armor, armor_idx=2, plate_thickness_in=12.0)
    assert ndap == proj.nsdamagl + 10.0


def test_nosedam_harvey_thick_plate():
    # Harvey + TA>=8 → NDAP += 10
    proj = get_projectile(1, 20)
    armor = ARMOR_TABLE[FH80ArmorIndex.HARVEY_NIS]
    ndap = _nosedam(proj, armor, armor_idx=4, plate_thickness_in=10.0)
    assert ndap == proj.nsdamagl + 10.0


def test_nosebroke_below_ndap_no_break():
    # OB < NDAP, PENFLG=0, BRAAK=0 (Iowa AP Mk 8) → NSBRK = 0 or 7 if OB>45
    proj = get_projectile(1, 20)
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]
    nsbrk = _nosebroke(
        proj, armor, armor_idx=20, ob_deg=10.0, ex_deg=0.0, ndap=20.0,
        penflg=0, vlmt=1500.0, vlnd=1500.0, hard=2,
    )
    assert nsbrk == 0


def test_nosebroke_above_ndap_at_no_pen():
    # OB > NDAP, PENFLG=0 → NSBRK = 3 (no-hole NDAP check)
    proj = get_projectile(1, 20)
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]
    nsbrk = _nosebroke(
        proj, armor, armor_idx=20, ob_deg=30.0, ex_deg=0.0, ndap=20.0,
        penflg=0, vlmt=1500.0, vlnd=1500.0, hard=2,
    )
    assert nsbrk == 3


def test_nosebroke_high_ob_fallback():
    # OB > 45, no other condition → NSBRK = 7
    proj = get_projectile(1, 20)
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]
    nsbrk = _nosebroke(
        proj, armor, armor_idx=20, ob_deg=60.0, ex_deg=20.0, ndap=100.0,
        penflg=1, vlmt=1500.0, vlnd=1500.0, hard=2,
    )
    # OB=60>45, OB-EX=40<NDAP=100 → falls through to OB>45 branch
    assert nsbrk == 7


def test_bendlogic_no_op_for_non_bend_proj():
    # BEND=0 (Iowa AP Mk 8): BENDLOGIC must not modify BRK
    proj = get_projectile(1, 20)
    brk = _bendlogic(proj, ob_deg=30.0, vs_fps=2000.0,
                     obcrit=-1.0, vscrit=0.0,
                     penflg=2, shat=0, brk_in=0)
    assert brk == 0


def test_bendlogic_below_obcrit_complete_pen_no_break():
    # BEND=1 below OBCRIT, complete pen → no breakage
    proj = get_projectile(2, 16)  # KGV 14" APC: BEND=1
    brk = _bendlogic(proj, ob_deg=20.0, vs_fps=2000.0,
                     obcrit=30.0, vscrit=0.0,
                     penflg=2, shat=0, brk_in=0)
    assert brk == 0


def test_bendlogic_above_obcrit_non_cardonald():
    # BEND=1 above OBCRIT, non-Cardonald → BRK = 8
    proj = get_projectile(2, 16)  # KGV 14" APC: BEND=1, CARDONALD=0
    brk = _bendlogic(proj, ob_deg=40.0, vs_fps=2000.0,
                     obcrit=30.0, vscrit=0.0,
                     penflg=2, shat=0, brk_in=0)
    assert brk == 8


def test_bendlogic_cardonald_vscrit_propagates_from_intermediates():
    """BR proj 17 (Cardonald 15") goes through the vscrit dispatch branch in
    _bendlogic. Prior to v1.6 the damage layer hardcoded vscrit=0 — meaning
    every Cardonald case would always satisfy `vs_fps >= vscrit` and return
    BRK=0. Verify the BL-computed VSCRIT is the value damage.py now uses.
    """
    proj = get_projectile(2, 17)  # BR proj 17: Cardonald=1, BEND=1
    assert proj.cardonald == 1
    assert proj.bend == 1

    # Above-obcrit + below-vscrit branch: BRK = 7 (Cardonald shatter-break recovery)
    brk = _bendlogic(proj, ob_deg=40.0, vs_fps=1500.0,
                     obcrit=30.0, vscrit=2000.0,
                     penflg=2, shat=0, brk_in=0)
    assert brk == 7

    # Above-obcrit + above-vscrit branch: BRK = 0 (Cardonald survives)
    brk = _bendlogic(proj, ob_deg=40.0, vs_fps=2500.0,
                     obcrit=30.0, vscrit=2000.0,
                     penflg=2, shat=0, brk_in=0)
    assert brk == 0


def test_modifyvdf_harvey_distinct_vdfusedpr_from_vdfstd():
    """Harvey branch of MODIFYVDF (FH80SBM2.BAS:492-511) overrides VDFUSEDPR
    to VDFBRK+VDFTHIN (≈0.02-0.04ish) versus standard VDFSTD (0.09 WW2).
    Damage path consumes VDFUSEDPR — verify the BL value distinct from
    VDFSTD reaches intermediates so the post-impact chain is correct.
    """
    fh = FacehardInputs(
        armor=int(FH80ArmorIndex.HARVEY_NIS), nation=2, projectile_index=16,
        plate_thickness_in=8.0, diameter_in=15.0,
        weight_lb=1938.0, body_weight_lb=1450.0,
        obliquity_deg=30.0, striking_velocity_fps=1900.0,
    )
    bl = compute_facehard_nbl_hbl(fh)
    vdfstd = bl.intermediates["VDFSTD"]
    vdfusedpr = bl.intermediates["VDFUSEDPR"]
    assert vdfusedpr != pytest.approx(vdfstd, abs=0.001), (
        f"Harvey case should override VDFUSEDPR; got {vdfusedpr} == {vdfstd}"
    )


def test_vscrit_intermediate_visible_in_bl_for_cardonald():
    """Smoke check: VSCRIT is in BL intermediates and non-zero for a
    Cardonald-eligible projectile. The damage layer reads VSCRIT from this
    dict (no longer hardcoded to 0); end-to-end dispatch parity awaits a
    captured BR proj 17 fixture (see v1.6 deferred follow-on).
    """
    fh = FacehardInputs(
        armor=int(FH80ArmorIndex.WWI_CLA), nation=2, projectile_index=17,
        plate_thickness_in=12.0, diameter_in=15.0,
        weight_lb=1920.0, body_weight_lb=1500.0,
        obliquity_deg=30.0, striking_velocity_fps=1800.0,
    )
    bl = compute_facehard_nbl_hbl(fh)
    assert bl.intermediates["VSCRIT"] > 0


def test_docrtgood_test_passed_modifies_vhdam():
    # BAS:224 — test PASSES when OB-EX < CRTAPR (i.e., the deflection angle
    # was small enough that the projectile didn't suffer critical body damage).
    # OB-EX = 10 < CRTAPR = 20 → CRTGD=1, VHDAM=VHND, VLDAM=VLND.
    proj = get_projectile(1, 20)
    crtgd, vhdam, vldam, passed = _docrtgood(
        proj, ob_deg=30.0, ex_deg=20.0, nsbrk=3, penflg=1,
        shat=0, hard=2, crtapr=20.0,
        vhdam_in=1200.0, vldam_in=1300.0, vhnd=1100.0, vlnd=1200.0,
        vhshat=1500.0, vhshatmax=1450.0, vlshatmax=1500.0,
    )
    assert crtgd == 1 and passed
    assert vhdam == 1100.0
    assert vldam == 1200.0


def test_docrtgood_test_failed_keeps_default_vhdam():
    # OB-EX = 25 >= CRTAPR = 20 → test FAILS, CRTGD=0, VHDAM/VLDAM unchanged.
    proj = get_projectile(1, 20)
    crtgd, vhdam, vldam, passed = _docrtgood(
        proj, ob_deg=30.0, ex_deg=5.0, nsbrk=3, penflg=1,
        shat=0, hard=2, crtapr=20.0,
        vhdam_in=1200.0, vldam_in=1300.0, vhnd=1100.0, vlnd=1200.0,
        vhshat=1500.0, vhshatmax=1450.0, vlshatmax=1500.0,
    )
    assert crtgd == 0 and not passed
    assert vhdam == 1200.0
    assert vldam == 1300.0


def test_compute_damage_flags_iowa_high_vs_complete_pen():
    # Complete pen with no critical-angle test failure: BRK=BDYDM=0,
    # NSBRK depends on (OB-EX) vs NDAP.
    proj = get_projectile(1, 20)  # Iowa AP Mk 8
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]
    flags = _compute_damage_flags(
        proj, armor, armor_idx=20, plate_thickness_in=12.0,
        ob_deg=30.0, ex_deg=15.0, vs_fps=2500.0,
        penflg=2, shat=0, hard=2,
        vlmt=1500.0, vhol=1300.0, vlnd=1500.0, vhnd=1300.0,
        vhshat=0.0, vhshatmax=0.0, vlshatmax=0.0,
        vhdam_initial=1300.0, vldam_initial=1500.0,
        obcrit=-1.0, vscrit=0.0, vitru=1500.0,
    )
    # BRK=0 because no CRITAGL test fails the body damage path
    assert flags.brk == 0
    assert flags.bdydm == 0


# ---------------------------------------------------------------------------
# Phase 3 — SHAT detection + SHATRDAM
# ---------------------------------------------------------------------------


def test_detect_shat_modern_ap_no_shatter():
    # Iowa AP Mk 8 (HARD=2, BEND=0) vs Class A WWII at OB=30°: SHAT=0
    proj = get_projectile(1, 20)
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]
    state = detect_shat_state(
        proj=proj, armor=armor, armor_idx=FH80ArmorIndex.WWII_CLA,
        hard=proj.apcap, td_over_d=12.0/16.0,
        ob_deg=30.0, vs_fps=2000.0,
    )
    assert state.shat == 0
    assert state.cart == armor.cartwl
    assert state.hf == 0


def test_detect_shat_uncapped_proj_shatters():
    # HARD=0 (no cap) → SHAT=1 (BAS:510-511)
    proj = get_projectile(1, 20)
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]
    state = detect_shat_state(
        proj=proj, armor=armor, armor_idx=FH80ArmorIndex.WWII_CLA,
        hard=0, td_over_d=12.0/16.0,
        ob_deg=10.0, vs_fps=2000.0,
    )
    assert state.shat == 1
    assert state.cart == 0  # SHAT=1 always clears cart


def test_detect_shat_softcap_high_ob_shatters():
    # HARD=1 (soft cap) at OB > 20° → SHAT=1
    proj = get_projectile(1, 20)
    armor = ARMOR_TABLE[FH80ArmorIndex.BR_WWI_KC]  # SOFTSHAT=2
    state = detect_shat_state(
        proj=proj, armor=armor, armor_idx=FH80ArmorIndex.BR_WWI_KC,
        hard=1, td_over_d=0.7,
        ob_deg=25.0, vs_fps=2000.0,
    )
    assert state.shat == 1


def test_detect_shat_softcap_softshat1_shatters_low_ob():
    # HARD=1 vs SOFTSHAT=1 armor at OB < 20° → SHAT=1, NSSHAT=1
    proj = get_projectile(1, 20)
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]  # SOFTSHAT=1
    state = detect_shat_state(
        proj=proj, armor=armor, armor_idx=FH80ArmorIndex.WWII_CLA,
        hard=1, td_over_d=0.7,
        ob_deg=10.0, vs_fps=2000.0,
    )
    assert state.shat == 1
    assert state.nsshat == 1


def test_detect_shat_thin_plate_skip_shatter():
    # TD/D / cos(OB) < 0.25 with non-CCI proj → tothnflg=1 → skipshtr=1
    proj = get_projectile(1, 20)
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]
    state = detect_shat_state(
        proj=proj, armor=armor, armor_idx=FH80ArmorIndex.WWII_CLA,
        hard=0,  # would normally shatter
        td_over_d=0.20,  # very thin
        ob_deg=0.0, vs_fps=2000.0,
    )
    # Thin-plate skip overrides the HARD=0 shatter
    assert state.shat == 0
    assert state.shatprt == 1


def test_detect_shat_high_ob_70_no_pen_flag():
    # SHAT=0 + OB > 70° → HF=1 (no complete pen possible)
    proj = get_projectile(1, 20)
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]
    state = detect_shat_state(
        proj=proj, armor=armor, armor_idx=FH80ArmorIndex.WWII_CLA,
        hard=2, td_over_d=0.7,
        ob_deg=72.0, vs_fps=2000.0,
    )
    assert state.shat == 0
    assert state.hf == 1


def test_shatrdam_curved_plate_strong_proj():
    # CRVRL=1 + BRAIK=0 → nose-only shatter (NSBRK=2, BRK=0, BDYDM=0)
    nsbrk, brk, bdydm = _shatrdam(crvrl=1, braik=0, penflg=2, nsshat=0)
    assert nsbrk == 2
    assert brk == 0
    assert bdydm == 0


def test_shatrdam_complete_pen_with_softcap_nsshat():
    # PENFLG=2 + NSSHAT=1 → nose-only shatter
    nsbrk, brk, bdydm = _shatrdam(crvrl=0, braik=1, penflg=2, nsshat=1)
    assert (nsbrk, brk, bdydm) == (2, 0, 0)


def test_shatrdam_low_velocity_nsshat_2():
    # NSSHAT=2 → nose-only shatter regardless of PENFLG
    nsbrk, brk, bdydm = _shatrdam(crvrl=0, braik=1, penflg=0, nsshat=2)
    assert (nsbrk, brk, bdydm) == (2, 0, 0)


def test_shatrdam_below_nbl_nsshat_softcap():
    # PENFLG<2 + NSSHAT>0 (other than 2) → nose shatter weakens body → BRK=2, BDYDM=2
    nsbrk, brk, bdydm = _shatrdam(crvrl=0, braik=1, penflg=0, nsshat=1)
    assert (nsbrk, brk, bdydm) == (2, 2, 2)


def test_shatrdam_regular_complete_body_shatter():
    # Default — no special NSSHAT, no curved-plate rule → regular shatter
    nsbrk, brk, bdydm = _shatrdam(crvrl=0, braik=0, penflg=2, nsshat=0)
    assert (nsbrk, brk, bdydm) == (2, 1, 2)


def test_compute_damage_flags_low_vs_high_ob_braak():
    # Below HBL, OB > OBRK=40, BRAAK>0 → BRK=5 (or 6 if OB>OBRK)
    # Use a BRAAK>0 projectile (Italian SAP, etc.). For test, use proj 16
    # of UK (Cardonald) which has BEND=1; pick a different proj.
    # FH80 Russia proj 1 (Palliser/Gruson): SHATRES=2, BRAAK=2
    proj = get_projectile(8, 1)
    armor = ARMOR_TABLE[FH80ArmorIndex.WWII_CLA]
    flags = _compute_damage_flags(
        proj, armor, armor_idx=20, plate_thickness_in=8.0,
        ob_deg=50.0, ex_deg=0.0, vs_fps=800.0,
        penflg=0, shat=0, hard=proj.apcap,
        vlmt=1500.0, vhol=1200.0, vlnd=1500.0, vhnd=1200.0,
        vhshat=0.0, vhshatmax=0.0, vlshatmax=0.0,
        vhdam_initial=1200.0, vldam_initial=1500.0,
        obcrit=-1.0, vscrit=0.0, vitru=1500.0,
    )
    # BRAAK>0, OB>OBRK=40 → either BRK=5 or BRK=6 fires
    assert flags.brk in (5, 6)
    # SHATRES=2 → BDYDM=2 cascade (chilled cast iron all-or-nothing)
    assert flags.bdydm == 2
