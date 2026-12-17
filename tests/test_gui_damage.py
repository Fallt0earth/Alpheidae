"""What the Damage State tab DISPLAYS.

The tab shows the post-impact output of the kernel last run on the
Calculation tab: FACEHD80's own two results screens and the same values as
fields, M79APCLC's printed numbers, or — in words — why there is nothing to
show. Expected values come from the calc layer for the same shot
(`gui_harness.shot_as_entered`), never from numbers written down here.
"""

from __future__ import annotations

import math

import pytest

from alpheidae.calc.facehard.damage import PENTYP_LINES
from alpheidae.calc.facehard.kernel import FacehardKernel
from alpheidae.calc.facehard.report import limits_page, report_lines
from alpheidae.calc.m79apclc import M79APCLCKernel
from alpheidae.calc.result import Applicability
from alpheidae.calc.uncertainty import compute_shot
from alpheidae.gui.damage_view import FH80_LIMIT_ROWS, DamageView
from tests import gui_harness as gh
from tests.gui_harness import isolated_user_data  # noqa: F401  (autouse fixture)

pytestmark = pytest.mark.gui

IOWA, MK8 = "US_16in_50_Mk7", "US_AP_Mk8"
CLASS_A, STS = "US_ClassA_WWII", "US_STS_ClassB_WWII"
UNSOURCED = "RU_legacy_homog_unsourced"
WB = 2000.0     # an explicit body weight for the 2,700-lb shell


def _facehard_shot(cv, *, v_fps: float, aof_deg: float, thickness: float = 12.0,
                   armor: str = CLASS_A):
    """Enter a FACEHARD shot with an explicit body weight, calculate it, and
    return the calc layer's own FacehardShot for the same entries."""
    gh.select(cv.gun_combo, IOWA)
    gh.select(cv.armor_combo, armor)
    cv.kernel_combo.setCurrentText("FACEHARD")
    cv.thickness_spin.setValue(thickness)
    cv.body_weight_spin.setValue(WB)
    gh.manual_shot(cv, v_fps=v_fps, aof_deg=aof_deg)
    cv.calculate()
    shot = FacehardKernel().compute_shot(gh.shot_as_entered(
        gh.curated_registry(), IOWA, MK8, armor, v_fps=v_fps, aof_deg=aof_deg,
        thickness_in=thickness, body_weight_lb=WB))
    assert shot.limits is not None and shot.damage is not None, shot.damage_unavailable
    return shot


def _flag(shot, name: str) -> str:
    return str(int(shot.damage.intermediates[name]))


# ---------------------------------------------------------------------------
# FACEHARD
# ---------------------------------------------------------------------------


def test_facehd80s_own_screens_are_shown_verbatim() -> None:
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    shot = _facehard_shot(cv, v_fps=1740.0, aof_deg=14.92)

    assert dv.stack.currentIndex() == DamageView._STACK_FACEHARD
    assert not gh.shown(dv.damage_unavailable_banner)
    assert gh.shown(dv.screens_box)
    screens = dv.fh80_report_text.toPlainText()
    assert screens == "\n".join(report_lines(shot.limits, shot.damage))
    assert "USUAL RESULTS" in screens
    assert "CALCULATED HOLING, NAVY, AND EFFECTIVE BALLISTIC LIMITS" in screens
    assert "ft/sec" in screens


def test_the_limits_table_is_facehd80s_limits_screen_row_for_row() -> None:
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    shot = _facehard_shot(cv, v_fps=1740.0, aof_deg=14.92)

    page = limits_page(shot.limits, shot.damage)
    # Line 0 is the heading, line 1 the legend; the eight rows with their
    # explanation lines follow, then the effective-limit line and notes.
    assert dv.limits_legend.text() == page[1].strip()
    assert dv.limits_legend.text() == (
        "BL USED FOR PENETRATION MARKED BY '-!-'/BL USED FOR POST-IMPACT LOGIC BY '-#-'")

    rebuilt: list[str] = []
    for r in range(dv.limits_table.rowCount()):
        text, *explanations = dv.limits_table.item(r, 0).text().split("\n")
        velocity = dv.limits_table.item(r, 1).text()
        marker = dv.limits_table.item(r, 2).text()
        rebuilt.append(f"{text} {velocity} {marker}")
        rebuilt.extend(explanations)
    assert rebuilt == page[2:2 + len(rebuilt)]
    assert dv.limits_table.rowCount() == 8

    # Markers are the final ones (after the post-impact logic), row by row.
    keys = [key for key, _var, _text, _explain in FH80_LIMIT_ROWS]
    assert gh.table_column(dv.limits_table, 2) == [shot.damage.limit_markers[k] for k in keys]
    assert any(gh.table_column(dv.limits_table, 2)), "some row carries a marker"
    assert not gh.shown(dv.limits_marker_note)

    # The effective-limit line and its notes, verbatim.
    assert dv.ebl_label.text() == "\n".join([shot.damage.ebl_line, *shot.damage.ebl_notes])
    assert dv.ebl_label.text().startswith("'Effective' Ballistic Limit =")
    tail = page[2 + len(rebuilt):]
    assert "\n".join(tail).replace("\n", " ").split() == dv.ebl_label.text().split()


def test_penetration_type_velocities_and_flags_are_the_damage_chains() -> None:
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    shot = _facehard_shot(cv, v_fps=1740.0, aof_deg=14.92)
    damage = shot.damage
    assert damage.penflg == 2 and damage.vr_fps >= 25, (
        "precondition: a complete penetration with a remaining velocity")

    assert dv.pentyp_value.text() == f"PENTYP = {damage.pentyp}"
    assert dv.pentyp_label.text() == "\n".join(s.strip() for s in PENTYP_LINES[damage.pentyp])
    assert dv.penflg_value.text().startswith("2 — complete penetration")
    assert dv.ex_value.text() == f"{damage.ex_deg:.2f}°"
    assert dv.obdf_value.text() == f"{damage.obdf_deg:.2f}°"
    assert dv.normplug_value.text() == f"{damage.normplugwt_lb:.1f}"
    assert dv.deltaplug_value.text() == f"{damage.deltaplugwt_lb:.1f}"
    assert dv.vnplug_value.text() == f"{math.floor(damage.vnplug_fps + 0.5)} ft/sec"
    assert dv.vdplug_value.text() == f"{math.floor(damage.vdplug_fps + 0.5)} ft/sec"
    assert dv.vr_value.text() == f"{math.floor(damage.vr_fps + 0.5)} ft/sec"
    # The two remaining velocities are labelled by FACEHD80's variable names;
    # which piece each belongs to is in the screens above.
    assert "Proj Remaining Velocity" in dv.remvel_note.text()
    assert dv.nsbrk_value.text() == _flag(shot, "NSBRK")
    assert dv.brk_value.text() == (
        f"{_flag(shot, 'BRK')}   (DAMAGECALC value: {_flag(shot, 'BRK_DAMAGECALC')})")
    assert dv.bdydm_value.text() == (
        f"{_flag(shot, 'BDYDM')}   (DAMAGECALC value: {_flag(shot, 'BDYDM_DAMAGECALC')})")


def test_final_break_flags_are_shown_beside_the_damagecalc_values_when_they_differ() -> None:
    """FACEHD80 sets BRK = 10 / BDYDM = 1 for its printed description when the
    plate is not holed and the projectile would break anyway
    (FH80MAIN.BAS:1569-1571): both values are displayed."""
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    shot = _facehard_shot(cv, v_fps=600.0, aof_deg=50.0, thickness=6.0)
    im = shot.damage.intermediates
    if im["BRK"] == im["BRK_DAMAGECALC"]:
        pytest.skip("for this shot FACEHD80's rule does not change BRK")
    assert dv.brk_value.text() == (
        f"{int(im['BRK'])}   (DAMAGECALC value: {int(im['BRK_DAMAGECALC'])})")
    assert f"{int(im['BRK'])} " in dv.brk_value.text()
    assert dv.fh80_report_text.toPlainText() == "\n".join(
        report_lines(shot.limits, shot.damage))


def test_a_shot_below_the_holing_limit_shows_not_defined_not_minus_one() -> None:
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    shot = _facehard_shot(cv, v_fps=600.0, aof_deg=14.92)
    damage = shot.damage
    assert damage.penflg == 0 and damage.vr_fps < 0 and damage.vdplug_fps < 0, (
        "precondition: the plate is not holed at 600 ft/sec")

    assert dv.penflg_value.text().startswith("0 — plate not holed")
    assert dv.vr_value.text() == "NOT DEFINED"
    assert dv.vdplug_value.text() == "NOT DEFINED"
    assert dv.remvel_note.text() == "Projectile Remaining Velocity NOT DEFINED"
    assert dv.ex_value.text() == "NOT DEFINED"
    if damage.normplugwt_lb <= 0.05:
        assert dv.normplug_value.text() == "No plugs ejected from plate."
        assert dv.vnplug_value.text() == "—"
    for label in (dv.vr_value, dv.vdplug_value, dv.ex_value, dv.obdf_value):
        assert "-1" not in label.text()
    screens = dv.fh80_report_text.toPlainText()
    assert screens == "\n".join(report_lines(shot.limits, shot.damage))
    assert "Projectile Remaining Velocity NOT DEFINED" in screens


def test_without_body_weight_the_limits_are_shown_and_the_rest_is_unavailable() -> None:
    reg = gh.with_shell(gh.curated_registry(), IOWA, MK8, body_weight_lb=None)
    window = gh.main_window(reg)
    cv, dv = window.calc_view, window.damage_view
    gh.select(cv.gun_combo, IOWA)
    gh.select(cv.armor_combo, CLASS_A)
    cv.kernel_combo.setCurrentText("FACEHARD")
    cv.thickness_spin.setValue(12.0)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.calculate()

    shot = FacehardKernel().compute_shot(gh.shot_as_entered(
        reg, IOWA, MK8, CLASS_A, v_fps=1740.0, aof_deg=14.92, thickness_in=12.0))
    assert shot.limits is not None and shot.damage is None
    reason = shot.damage_unavailable
    assert reason, "precondition: the kernel says why the damage outputs are unavailable"

    assert dv.stack.currentIndex() == DamageView._STACK_FACEHARD
    assert gh.shown(dv.damage_unavailable_banner)
    banner = dv.damage_unavailable_banner.text()
    assert banner.startswith(f"Post-impact results unavailable: {reason}")
    assert 'enter the projectile body weight (WB) under "FACEHARD inputs"' in banner
    assert "WITHOUT AP cap, hood and windscreen (FH80SBM2.BAS:359-366)" in banner
    assert "WT/2 <= WB <= WT" in banner and "WT = 2700 lb" in banner

    # No number is made up for what could not be computed.
    assert dv.pentyp_value.text() == "PENTYP: not available"
    for label in (dv.penflg_value, dv.ex_value, dv.obdf_value, dv.normplug_value,
                  dv.vnplug_value, dv.vdplug_value, dv.vr_value, dv.brk_value,
                  dv.bdydm_value):
        assert label.text() == "not available"
    assert not gh.shown(dv.screens_box)      # nothing to show: out of the way
    assert dv.fh80_report_text.toPlainText().startswith(
        "FACEHD80's results screens are not shown: ")
    assert dv.ebl_label.text().startswith("'Effective' Ballistic Limit: not available")

    # The eight limits do not need the body weight and are shown, with the
    # dispatch's markers and a note that the post-impact logic did not run.
    velocities = gh.table_column(dv.limits_table, 1)
    for (_key, var, _text, _explain), shown in zip(FH80_LIMIT_ROWS, velocities, strict=True):
        value = shot.limits.intermediates[var]
        assert shown == (
            ">4000 ft/sec" if value > 4000 else f"{math.floor(value + 0.5)} ft/sec")
    keys = [key for key, _var, _text, _explain in FH80_LIMIT_ROWS]
    assert gh.table_column(dv.limits_table, 2) == [shot.limits.markers[k] for k in keys]
    assert gh.shown(dv.limits_marker_note)
    assert "did not run for this shot" in dv.limits_marker_note.text()


def test_a_refused_facehard_shot_empties_the_tab_with_the_reason() -> None:
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    _facehard_shot(cv, v_fps=1740.0, aof_deg=14.92)
    assert dv.stack.currentIndex() == DamageView._STACK_FACEHARD

    cv.aof_manual.setValue(85.0)        # beyond FACEHARD's obliquity limit
    cv.calculate()
    assert dv.stack.currentIndex() == DamageView._STACK_EMPTY
    assert dv.empty_banner.text().startswith("FACEHARD refused this shot: ")
    assert "obliquity" in dv.empty_banner.text()


# ---------------------------------------------------------------------------
# M79APCLC
# ---------------------------------------------------------------------------


def _m79_shot(cv, *, v_fps: float, aof_deg: float, thickness: float = 8.0):
    gh.select(cv.gun_combo, IOWA)
    gh.select(cv.armor_combo, STS)
    cv.kernel_combo.setCurrentText("M79APCLC")
    cv.thickness_spin.setValue(thickness)
    gh.manual_shot(cv, v_fps=v_fps, aof_deg=aof_deg)
    cv.calculate()
    inputs = gh.shot_as_entered(gh.curated_registry(), IOWA, MK8, STS, v_fps=v_fps,
                                aof_deg=aof_deg, thickness_in=thickness)
    kernel = M79APCLCKernel()
    return kernel.run(inputs), kernel.table_row(inputs)


def test_m79apclc_numbers_are_the_ones_the_program_prints() -> None:
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    run, row = _m79_shot(cv, v_fps=2400.0, aof_deg=10.0)
    post = run.post
    assert post.penetrated, "precondition: 2400 ft/sec goes through 8 in of STS"

    assert dv.stack.currentIndex() == DamageView._STACK_M79
    assert dv.m79_bfpen_value.text() == post.regime_text
    assert dv.m79_outcome_value.text() == post.outcome_text
    assert dv.m79_nbl_value.text() == f"{post.nbl_printed_fps} feet/second"
    assert dv.m79_vs_value.text() == f"{post.vs_printed_fps} feet/second"
    assert dv.m79_ob_value.text() == f"{post.ob_printed_deg:g} degrees"
    assert dv.m79_ex_value.text() == f"{post.ex_printed_deg:g} degrees"
    assert dv.m79_df_value.text() == f"{post.df_printed_deg:g} degrees"
    assert dv.m79_vr_value.text() == f"{post.vr_printed_fps} feet/second"
    assert dv.m79_energy_value.text() == (
        f"{post.energy_density_printed} ft-lbs/in^3 (Actual Energy Density)")
    assert dv.m79_energy_normal_value.text() == (
        f"{post.energy_normal_printed} ft-lbs/in^3 (Normal Energy Density)")
    assert dv.m79_ratio_value.text() == (
        f"{post.nbl_nf_ratio_printed:g} --- {post.vs_nbl_ratio_printed:g}")
    if post.nbl_nf_printed_fps is None:
        assert dv.m79_nbl_nf_value.text() == "NAVY B.L. (Always Nose-First)"
    else:
        assert dv.m79_nbl_nf_value.text() == f"{post.nbl_nf_printed_fps} feet/second"
    if row is not None and not row.nf_columns_printed:
        assert dv.m79_energy_nf_value.text() == "=NBL / =ENRGY / =ECSOB^2"
    # The Calculation tab shows the same limit, and no holing limit.
    assert cv.result_nbl.text() == f"{post.nbl_printed_fps} fps"
    assert cv.result_hbl.text() == "not modelled by this formula"


def test_the_kernels_warning_is_shown_on_the_damage_tab_too() -> None:
    """M79APCLC warns for every shell with a cap, windscreen or filler, in
    some 700 characters: the Damage tab carries the statement, wrapped."""
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    _m79_shot(cv, v_fps=2400.0, aof_deg=10.0)
    expected = compute_shot(
        M79APCLCKernel(),
        gh.shot_as_entered(gh.curated_registry(), IOWA, MK8, STS, v_fps=2400.0,
                           aof_deg=10.0, thickness_in=8.0),
        gh.curated_registry(),
    )
    message = expected.applicability.message
    if expected.applicability.level is not Applicability.WARN or not message:
        pytest.skip("M79APCLC raises no warning for this shell")
    assert gh.shown(dv.m79_warning_banner)
    assert dv.m79_warning_banner.text() == message
    assert dv.m79_warning_banner.wordWrap()

    # A FACEHARD shot without a warning hides its banner.
    _facehard_shot(cv, v_fps=1740.0, aof_deg=14.92)
    assert not gh.shown(dv.warning_banner)


def test_m79apclc_below_the_limit_shows_undefined_as_the_program_does() -> None:
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    run, _row = _m79_shot(cv, v_fps=400.0, aof_deg=10.0)
    post = run.post
    assert not post.penetrated, "precondition: 400 ft/sec does not penetrate"

    assert dv.stack.currentIndex() == DamageView._STACK_M79
    assert dv.m79_outcome_value.text() == post.outcome_text
    assert dv.m79_ex_value.text() == "UNDEFINED"
    assert dv.m79_df_value.text() == "UNDEFINED"
    assert dv.m79_vr_value.text() == "UNDEFINED"
    for label in (dv.m79_ex_value, dv.m79_df_value, dv.m79_vr_value):
        assert "-1" not in label.text() and "nan" not in label.text().lower()


# ---------------------------------------------------------------------------
# Nothing to show — and why
# ---------------------------------------------------------------------------


def test_before_any_calculation_the_tab_says_what_to_do() -> None:
    window = gh.main_window()
    dv = window.damage_view
    assert dv.stack.currentIndex() == DamageView._STACK_EMPTY
    assert "Run a FACEHARD or M79APCLC calculation" in dv.empty_banner.text()


@pytest.mark.parametrize("kernel", ["De Marre", "Krupp All-Purpose", "USN Empirical"])
def test_a_kernel_without_post_impact_output_replaces_the_previous_shot(kernel) -> None:
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    _facehard_shot(cv, v_fps=1740.0, aof_deg=14.92)
    assert dv.stack.currentIndex() == DamageView._STACK_FACEHARD

    gh.select(cv.armor_combo, STS)
    cv.kernel_combo.setCurrentText(kernel)
    cv.thickness_spin.setValue(8.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=10.0)
    cv.calculate()
    assert dv.stack.currentIndex() == DamageView._STACK_EMPTY
    assert kernel in dv.empty_banner.text()
    if "REFUSED" not in cv.result_verdict.text():
        assert dv.empty_banner.text() == (
            f"{kernel} is a limit-velocity formula; it produces no post-impact results.")


def test_bounds_only_means_no_post_impact_results() -> None:
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    _m79_shot(cv, v_fps=2400.0, aof_deg=10.0)
    assert dv.stack.currentIndex() == DamageView._STACK_M79

    gh.select(cv.armor_combo, UNSOURCED)
    cv.calculate()
    assert dv.stack.currentIndex() == DamageView._STACK_EMPTY
    assert "plate quality is undocumented" in dv.empty_banner.text()
