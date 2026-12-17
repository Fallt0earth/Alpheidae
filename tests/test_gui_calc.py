"""What the Calculation tab DISPLAYS.

Every test drives the real widgets of a `MainWindow` (offscreen) and reads
labels, banners and the audit text. Expected numbers are not written down
here: each test assembles the same shot independently
(`gui_harness.shot_as_entered`), runs it through the calc layer, and
requires the tab to show exactly that — so these tests check the view's
plumbing and wording, and stay true when a kernel's numbers or a record's
values are corrected. A property a test needs of a record ("no body
weight", "no range table") is made explicit by deriving a registry that has
it (`gui_harness.with_shell`, `without_range_tables`, ...).
"""

from __future__ import annotations

import dataclasses
import html
import math
import re

import pytest

from alpheidae.ballistics.kd import KdOutOfRange, estimate_at_range
from alpheidae.ballistics.range_table import BallisticLookup, lookup
from alpheidae.calc.de_marre import DeMarreKernel
from alpheidae.calc.facehard import projectile_menu
from alpheidae.calc.facehard.kernel import FacehardKernel
from alpheidae.calc.facehard.nbl_pipeline import caphd_for, resolve_nose_coverings
from alpheidae.calc.facehard.projectile_data import get_projectile
from alpheidae.calc.facehard.qb import f32
from alpheidae.calc.krupp_allpurpose import (
    KRUPP_C_TABLE,
    KruppAllPurposeKernel,
    KruppCKey,
    PlateState,
)
from alpheidae.calc.m79apclc import M79APCLCKernel
from alpheidae.calc.result import BoundedResult, Result
from alpheidae.calc.uncertainty import compute_shot
from alpheidae.calc.usn_empirical import UsnEmpiricalKernel
from alpheidae.data.models import PqfNeighbor, PqfNeighborRelationship
from alpheidae.geometry.compound_angle import (
    DetailedAngleInputs,
    TargetClass,
    expert_obliquity,
    reduce_to_net_obliquity,
)
from alpheidae.gui import calc_view as calc_view_module
from alpheidae.gui.bearing_view import _limit_cell
from alpheidae.gui.damage_view import DamageView
from alpheidae.gui.view_common import fmt_bound, fmt_bracket, fmt_fh80_velocity, fmt_fps
from tests import gui_harness as gh
from tests.gui_harness import isolated_user_data  # noqa: F401  (autouse fixture)

pytestmark = pytest.mark.gui

# Curated records the tests select. What they need to be true of them is
# either read from the registry or set by deriving a registry.
IOWA, MK8 = "US_16in_50_Mk7", "US_AP_Mk8"
CLASS_A, STS = "US_ClassA_WWII", "US_STS_ClassB_WWII"
KC_NA = "DE_KCnA_1934"
UNSOURCED = "RU_legacy_homog_unsourced"

# An explicit body weight for the 2,700-lb shell, inside FACEHD80's gate.
WB = 2000.0

NOT_A_NUMBER = re.compile(r"\bnan\b", re.IGNORECASE)

# The dash the views put between the two ends of a bracket or a bound.
EN_DASH = "\N{EN DASH}"


def _setup(cv, *, gun=IOWA, armor=CLASS_A, kernel="FACEHARD", thickness=12.0) -> None:
    gh.select(cv.gun_combo, gun)
    gh.select(cv.armor_combo, armor)
    cv.kernel_combo.setCurrentText(kernel)
    cv.thickness_spin.setValue(thickness)


def _whole(value: float) -> int:
    """BASIC's INT(x + .5), as FACEHD80 and M79APCLC print a velocity: a half
    goes up. Stated here independently of the views' helper."""
    return math.floor(value + 0.5)


def _fps(value: float) -> str:
    return f"{_whole(value)} fps"


def _iowa_table(reg):
    """The range table the tab must use for the Iowa shell at its new-gun MV."""
    tables = reg.range_tables_for(IOWA, MK8, reg.shell(IOWA, MK8).new_gun_mv_fps)
    assert tables, "precondition: a range table for the 16-in Mk 8 at its new-gun MV"
    return tables[0]


# ---------------------------------------------------------------------------
# The result shown is the calc layer's result for the shot entered
# ---------------------------------------------------------------------------


def test_facehard_result_shown_is_the_calc_layers_for_the_shot_entered() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    cv.range_spin.setValue(20000.0)
    cv.calculate()

    table = _iowa_table(reg)
    hit = lookup(table, 20000.0)
    assert isinstance(hit, BallisticLookup)
    expected = compute_shot(
        FacehardKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=hit.vstrike_fps,
                           aof_deg=hit.aof_deg, thickness_in=12.0),
        reg,
    )
    assert isinstance(expected, Result) and not expected.is_refused
    assert expected.penetrates_nbl      # this well-known shot goes through

    pane = gh.result_pane(cv)
    source = f"range table {table.id}, {hit.interpolation}"
    assert pane["nbl"] == _fps(expected.naval_limit_fps)
    assert pane["hbl"] == _fps(expected.holing_limit_fps)
    assert pane["nbl_bracket"] == (
        f"{_fps(expected.bracket.nbl_low_fps)} {EN_DASH} {_fps(expected.bracket.nbl_high_fps)}"
        f"   ({', '.join(expected.bracket.perturbations)})"
    )
    assert pane["hbl_bracket"] == (
        f"{_fps(expected.bracket.hbl_low_fps)} {EN_DASH} {_fps(expected.bracket.hbl_high_fps)}")
    assert pane["pct"] == (
        f"{expected.pct_nbl_of_strike:.1f}% of NBL  /  "
        f"{expected.pct_hbl_of_strike:.1f}% of HBL")
    assert pane["vstrike"] == f"{_whole(hit.vstrike_fps)} fps  ({source})"
    assert pane["verdict"] == "YES (full body penetration, NBL)"
    assert pane["banner"] == ""


def test_angle_of_fall_shown_is_the_angle_of_fall_used() -> None:
    """Finding 7: one source of truth. The preview, the "used" label, the
    audit and the obliquity the kernel got all carry the same angle."""
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    table = _iowa_table(reg)
    # A range between two rows of the table, so the value is interpolated.
    between = (table.rows[3].range_yd + table.rows[4].range_yd) / 2
    cv.range_spin.setValue(between)

    hit = lookup(table, between)
    assert isinstance(hit, BallisticLookup)
    aof = f"{hit.aof_deg:.2f}°"

    # Before Calculate: what would be used is already on screen.
    assert cv.aof_label.text().startswith(aof)
    assert cv.aof_used_label.text().startswith(aof)

    cv.calculate()
    audit = cv.audit_text.toPlainText()
    inputs = gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=hit.vstrike_fps,
                                aof_deg=hit.aof_deg, thickness_in=12.0)
    assert cv.aof_used_label.text().startswith(aof)
    assert f"angle of fall {aof}" in audit
    assert f"net obliquity = {inputs.obliquity_deg:.2f}° from the normal" in audit
    expected = compute_shot(FacehardKernel(), inputs, reg)
    assert cv.result_nbl.text() == _fps(expected.naval_limit_fps)


def test_manual_angle_of_fall_and_velocity_edits_refresh_and_are_used() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    gh.manual_shot(cv, v_fps=1800.0, aof_deg=22.25)
    assert cv.aof_used_label.text().startswith("22.25°")
    assert "manual override" in cv.aof_used_label.text()

    cv.aof_manual.setValue(31.5)                    # no Calculate click
    assert cv.aof_used_label.text().startswith("31.50°")

    cv.belt_inc.setValue(19.0)
    cv.calculate()
    inputs = gh.shot_as_entered(
        reg, IOWA, MK8, CLASS_A, v_fps=1800.0, aof_deg=31.5, thickness_in=12.0,
        angles={"belt_inclination_deg": 19.0},
    )
    expected = compute_shot(FacehardKernel(), inputs, reg)
    audit = cv.audit_text.toPlainText()
    assert cv.result_nbl.text() == _fps(expected.naval_limit_fps)
    assert cv.result_vstrike.text() == "1800 fps  (manual override)"
    assert "Manual override: V_strike = 1800 fps, angle of fall = 31.50°" in audit
    assert "plate inclination +19.00°" in audit
    assert f"net obliquity = {inputs.obliquity_deg:.2f}°" in audit
    assert "not used: striking velocity and angle of fall were entered by hand" in audit


def test_manual_muzzle_velocity_edit_refreshes_the_kd_estimate() -> None:
    reg = gh.without_range_tables(gh.curated_registry())
    gun, shell = reg.guns[IOWA], reg.shell(IOWA, MK8)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv)
    cv.range_spin.setValue(20000.0)
    cv.kd_estimate_check.setChecked(True)

    def shown_for(mv: float) -> tuple[str, str]:
        est = estimate_at_range(caliber_mm=gun.caliber_mm, mass_kg=shell.weight_kg,
                                mv_fps=mv, range_yd=20000.0, nation=gun.nation)
        return (f"{_whole(est.vstrike_fps)} fps  ({est.drag_table} estimate)",
                f"{est.aof_deg:.2f}°  ({est.drag_table} estimate)")

    assert (cv.vstrike_label.text(), cv.aof_label.text()) == shown_for(shell.new_gun_mv_fps)

    cv.mv_radio_manual.click()
    cv.mv_manual.setValue(2300.0)                   # no Calculate click
    assert shown_for(2300.0) != shown_for(shell.new_gun_mv_fps)
    assert (cv.vstrike_label.text(), cv.aof_label.text()) == shown_for(2300.0)
    assert cv.aof_used_label.text().startswith(shown_for(2300.0)[1].split()[0])

    cv.calculate()
    assert "ESTIMATE" in gh.result_pane(cv)["warning"]
    assert "MV 2300 fps (manual)" in cv.audit_text.toPlainText()


def test_non_integer_striking_velocity_is_computed_and_the_rounding_reported() -> None:
    """Finding 1: the view does not round; the kernel does and says so."""
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    gh.manual_shot(cv, v_fps=1739.4, aof_deg=15.0)
    cv.calculate()
    expected = compute_shot(
        FacehardKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=1739.4, aof_deg=15.0,
                           thickness_in=12.0),
        reg,
    )
    assert not expected.is_refused
    assert cv.result_nbl.text() == _fps(expected.naval_limit_fps)
    assert "FACEHARD takes whole numbers only" in cv.audit_text.toPlainText()


# ---------------------------------------------------------------------------
# Whole-number velocities are printed the way the original programs print them
# ---------------------------------------------------------------------------


def test_a_velocity_ending_in_a_half_is_shown_rounded_up_as_the_programs_print() -> None:
    """FACEHD80 and M79APCLC print INT(x + .5); Python's `:.0f` would round
    an exact half to the even neighbor (2274.5 -> "2274")."""
    nan = float("nan")
    assert fmt_fps(2274.5) == "2275 fps"
    assert fmt_fps(2273.5) == "2274 fps"
    assert fmt_fps(2274.49) == "2274 fps"
    assert fmt_fh80_velocity(1084.5) == "1085 ft/sec"
    assert fmt_bracket(2274.5, 2276.5) == f"2275 fps {EN_DASH} 2277 fps"
    assert fmt_bound(nan, 2274.5) == "≤ 2275 fps (upper bound only)"
    assert fmt_bound(2272.5, 2274.5) == f"2273 {EN_DASH} 2275 fps"
    assert _limit_cell(2274.5, facehard=False, decimals=0) == "2275"
    # A CSV cell keeps the decimals it is asked for.
    assert _limit_cell(2274.5, facehard=False, decimals=1) == "2274.5"


def test_a_striking_velocity_ending_in_a_half_is_displayed_rounded_up() -> None:
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=1740.5, aof_deg=10.0)
    cv.calculate()
    assert cv.result_vstrike.text() == "1741 fps  (manual override)"
    gh.manual_shot(cv, v_fps=1741.5, aof_deg=10.0)
    cv.calculate()
    assert cv.result_vstrike.text() == "1742 fps  (manual override)"


def test_m79apclc_shows_the_limit_its_program_prints_and_its_own_warning() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="M79APCLC", thickness=8.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=10.0)
    cv.calculate()
    expected = compute_shot(
        M79APCLCKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, STS, v_fps=2000.0, aof_deg=10.0, thickness_in=8.0),
        reg,
    )
    assert isinstance(expected, Result) and not expected.is_refused
    pane = gh.result_pane(cv)
    # The number M79apclc.exe prints (single precision, INT(x + .5)).
    assert pane["nbl"] == f"{int(expected.intermediates['NBL_printed'])} fps"
    assert pane["hbl"] == "not modelled by this formula"

    # The program's statement about what it is for (a capped naval shell is
    # outside it) is shown in full next to the number, and wraps.
    message = expected.applicability.message
    if message:
        assert message in pane["warning"]
        assert cv.warn_banner.wordWrap()
        assert pane["banner"] == ""             # a warning, not a refusal
        assert f"Applicability (warn): {message}" in pane["audit"]


def test_several_notes_in_the_warning_banner_get_a_line_each() -> None:
    reg = _no_tables()
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="USN Empirical", thickness=8.0)
    cv.kd_estimate_check.setChecked(True)
    cv.range_spin.setValue(20000.0)
    cv.calculate()
    lines = gh.result_pane(cv)["warning"].splitlines()
    assert len(lines) >= 2
    assert all(line.startswith("• ") for line in lines)
    assert any("trajectory ESTIMATE" in line for line in lines)
    assert any("cross-comparison" in line for line in lines)


# ---------------------------------------------------------------------------
# Finding 2: nothing of an earlier shot stays on screen
# ---------------------------------------------------------------------------


def _answerable_by_table(cv) -> None:
    cv.range_spin.setValue(20000.0)


def _answerable_by_hand(cv) -> None:
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=15.0)


def _answerable_by_estimate(cv) -> None:
    cv.kd_estimate_check.setChecked(True)
    cv.range_spin.setValue(20000.0)


def _beyond_the_table(cv) -> None:
    cv.range_spin.setValue(59000.0)


def _no_armor(cv) -> None:
    cv.armor_combo.setCurrentIndex(-1)


def _mode_without_muzzle_velocity(cv) -> None:
    cv.mv_radio_super.click()


def _override_off(cv) -> None:
    cv.override_check.setChecked(False)


def _beyond_the_estimators_reach(cv) -> None:
    cv.range_spin.setValue(60000.0)  # beyond the 45-degree shot


def _curated():
    return gh.curated_registry()


def _no_tables():
    return gh.without_range_tables(gh.curated_registry())


def _no_supercharge():
    return gh.with_shell(gh.curated_registry(), IOWA, MK8, supercharge_mv_fps=None)


@pytest.mark.parametrize(
    ("registry", "first", "then", "reason"),
    [
        (_curated, _answerable_by_table, _beyond_the_table, "covers 59000 yd"),
        (_curated, _answerable_by_table, _no_armor, "no armor selected"),
        (_no_supercharge, _answerable_by_table, _mode_without_muzzle_velocity,
         "gives no supercharge muzzle velocity"),
        (_no_tables, _answerable_by_hand, _override_off,
         "no range table for this gun/shell"),
        (_no_tables, _answerable_by_estimate, _beyond_the_estimators_reach,
         "KD estimator refused"),
    ],
    ids=["beyond-table", "no-armor", "no-muzzle-velocity", "no-range-table", "kd-refuses"],
)
def test_every_early_return_clears_the_previous_result(registry, first, then, reason) -> None:
    window = gh.main_window(registry())
    cv, dv = window.calc_view, window.damage_view
    _setup(cv)
    first(cv)
    cv.calculate()
    before = gh.result_pane(cv)
    assert before["nbl"].endswith(" fps") and before["verdict"].startswith("YES")
    assert dv.stack.currentIndex() == DamageView._STACK_FACEHARD

    then(cv)
    cv.calculate()

    pane = gh.result_pane(cv)
    for field in ("nbl", "nbl_bracket", "hbl", "hbl_bracket", "vstrike", "pct"):
        assert pane[field] == "—", field
    assert pane["verdict"].startswith("NO RESULT — ")
    assert reason in pane["verdict"]
    assert pane["banner"].startswith("⚠ No result: ") and reason in pane["banner"]
    assert pane["warning"] == ""
    assert pane["citations"] == "(no calculation)"
    assert "NO RESULT:" in pane["audit"]
    assert "--- Selection ---" in pane["audit"]
    assert f"Gun:    {IOWA}" in pane["audit"] and f"Shell:  {MK8}" in pane["audit"]
    assert before["nbl"] not in gh.displayed_text(cv)
    # The Damage tab does not keep the earlier shot either.
    assert dv.stack.currentIndex() == DamageView._STACK_EMPTY
    assert reason in dv.empty_banner.text()


def test_an_exception_in_the_compute_path_clears_the_result(monkeypatch) -> None:
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    _setup(cv)
    cv.calculate()
    before = cv.result_nbl.text()
    assert before.endswith(" fps")

    def boom(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(calc_view_module, "compute_shot", boom)
    cv.calculate()                                  # must not raise

    pane = gh.result_pane(cv)
    assert pane["nbl"] == "—" and pane["hbl"] == "—" and pane["pct"] == "—"
    assert pane["verdict"] == "NO RESULT — the calculation failed (RuntimeError: boom)"
    assert "the calculation failed (RuntimeError: boom)" in pane["banner"]
    assert "program error" in pane["audit"]
    assert before not in gh.displayed_text(cv)
    assert dv.stack.currentIndex() == DamageView._STACK_EMPTY
    assert "RuntimeError: boom" in dv.empty_banner.text()


def test_a_failure_of_the_post_impact_output_does_not_leave_old_damage(monkeypatch) -> None:
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    _setup(cv)
    cv.calculate()
    assert dv.stack.currentIndex() == DamageView._STACK_FACEHARD

    def boom(self, inputs):
        raise RuntimeError("no damage today")

    monkeypatch.setattr(FacehardKernel, "compute_shot", boom)
    gh.manual_shot(cv, v_fps=1500.0, aof_deg=20.0)
    cv.calculate()

    # The limits of the new shot are shown; the Damage tab says why it is empty.
    assert cv.result_nbl.text().endswith(" fps")
    assert dv.stack.currentIndex() == DamageView._STACK_EMPTY
    assert "could not be produced (RuntimeError: no damage today)" in dv.empty_banner.text()


def test_sweep_and_plot_with_unresolved_ballistics_say_so() -> None:
    window = gh.main_window(_no_tables())
    cv = window.calc_view
    _setup(cv)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=15.0)
    cv.calculate()
    assert cv.result_nbl.text().endswith(" fps")
    cv.override_check.setChecked(False)

    cv._on_sweep_clicked()
    assert window._tabs.currentWidget() is cv       # no switch to an empty sweep
    assert "cannot sweep bearings" in cv.result_verdict.text()
    assert cv.result_nbl.text() == "—"

    cv._on_plot_clicked()
    chart = window.chart_view
    assert chart.figure.axes == []
    assert "No range table for" in chart.title_label.text()


# ---------------------------------------------------------------------------
# Finding 5: a formula without a holing limit
# ---------------------------------------------------------------------------


def test_a_formula_without_a_holing_limit_shows_not_modelled_never_nan() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=10.0)
    cv.calculate()

    expected = compute_shot(
        DeMarreKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, STS, v_fps=2000.0, aof_deg=10.0, thickness_in=8.0),
        reg,
    )
    assert isinstance(expected, Result) and not expected.models_holing_limit
    pane = gh.result_pane(cv)
    assert pane["nbl"] == _fps(expected.naval_limit_fps)
    assert pane["hbl"] == "not modelled by this formula"
    assert pane["hbl_bracket"] == "—"
    assert pane["pct"] == f"{expected.pct_nbl_of_strike:.1f}% of NBL"
    assert pane["verdict"] == "YES (full body penetration, NBL)"
    assert "Holing limit (HBL): not modelled by this formula" in pane["audit"]
    assert not NOT_A_NUMBER.search(gh.displayed_text(cv))


def test_below_the_nbl_without_a_holing_limit_is_no_not_partial() -> None:
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=500.0, aof_deg=10.0)
    cv.calculate()
    verdict = cv.result_verdict.text()
    assert verdict == "NO (below NBL; holing limit not modelled by this formula)"
    assert "PARTIAL" not in verdict


def test_facehard_between_holing_and_navy_limit_is_partial() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    probe = compute_shot(
        FacehardKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=1500.0, aof_deg=15.0,
                           thickness_in=12.0),
        reg,
    )
    between = float(math.floor((probe.holing_limit_fps + probe.naval_limit_fps) / 2))
    gh.manual_shot(cv, v_fps=between, aof_deg=15.0)
    cv.calculate()
    expected = compute_shot(
        FacehardKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=between, aof_deg=15.0,
                           thickness_in=12.0),
        reg,
    )
    assert expected.penetrates_hbl and not expected.penetrates_nbl, (
        "precondition: a striking velocity between the two limits")
    assert cv.result_verdict.text() == "PARTIAL (holes plate, HBL)"


# ---------------------------------------------------------------------------
# Finding 6: undocumented plate quality — bounds, one-sided bounds, no bound
# ---------------------------------------------------------------------------


def test_fmt_bound_words_each_shape_of_bound() -> None:
    nan = float("nan")
    assert fmt_bound(800.0, 900.0) == f"800 {EN_DASH} 900 fps"
    assert fmt_bound(nan, 900.0) == "≤ 900 fps (upper bound only)"
    assert fmt_bound(800.0, nan) == "≥ 800 fps (lower bound only)"
    assert fmt_bound(nan, nan) == "no bound could be computed"


def _with_anchors(reg, armor_id: str, **relationships: PqfNeighborRelationship):
    """A copy of the undocumented armor, anchored on the given neighbors."""
    unsourced = reg.armors[UNSOURCED]
    block = unsourced.pqf_m79apclc.model_copy(update={"pqf_neighbors": [
        PqfNeighbor(id=neighbor, relationship=relationship)
        for neighbor, relationship in relationships.items()
    ]})
    armor = unsourced.model_copy(update={"id": armor_id, "pqf_m79apclc": block})
    return dataclasses.replace(reg, armors={**reg.armors, armor.id: armor})


def _bounded(reg, armor_id: str) -> BoundedResult:
    result = compute_shot(
        M79APCLCKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, armor_id, v_fps=2000.0, aof_deg=10.0,
                           thickness_in=8.0),
        reg,
    )
    assert isinstance(result, BoundedResult)
    return result


def _show_bounded(reg, armor_id: str) -> dict[str, str]:
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv, armor=armor_id, kernel="M79APCLC", thickness=8.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=10.0)
    cv.calculate()
    pane = gh.result_pane(cv)
    assert not NOT_A_NUMBER.search(gh.displayed_text(cv))
    assert window.damage_view.stack.currentIndex() == DamageView._STACK_EMPTY
    assert "plate quality is undocumented" in window.damage_view.empty_banner.text()
    return pane


def test_an_upper_bound_alone_is_shown_as_one_sided() -> None:
    reg = _with_anchors(gh.curated_registry(), "ZZ_upper_only",
                        **{STS: PqfNeighborRelationship.UPPER})
    expected = _bounded(reg, "ZZ_upper_only")
    assert math.isnan(expected.nbl_low_fps) and math.isfinite(expected.nbl_high_fps)

    pane = _show_bounded(reg, "ZZ_upper_only")
    assert pane["nbl"] == "n/a (plate quality undocumented)"
    assert pane["nbl_bracket"] == f"≤ {_whole(expected.nbl_high_fps)} fps (upper bound only)"
    assert pane["hbl_bracket"] == "not modelled by this formula"
    assert pane["pct"] == "n/a"
    assert pane["verdict"] == "INDETERMINATE — plate quality undocumented; bounds only"
    # The banner is the calc layer's own account of which anchors exist.
    assert pane["banner"] == "⚠ " + expected.reason
    assert "spans" not in pane["banner"]


def test_a_lower_bound_alone_is_shown_as_one_sided() -> None:
    reg = _with_anchors(gh.curated_registry(), "ZZ_lower_only",
                        **{STS: PqfNeighborRelationship.LOWER})
    expected = _bounded(reg, "ZZ_lower_only")
    assert math.isfinite(expected.nbl_low_fps) and math.isnan(expected.nbl_high_fps)

    pane = _show_bounded(reg, "ZZ_lower_only")
    assert pane["nbl_bracket"] == f"≥ {_whole(expected.nbl_low_fps)} fps (lower bound only)"
    assert pane["banner"] == "⚠ " + expected.reason
    assert "spans" not in pane["banner"]


def test_a_two_sided_bound_is_shown_as_a_range() -> None:
    reg = gh.curated_registry()
    unsourced = reg.armors[UNSOURCED]
    other = next(
        (a for a in reg.armors.values()
         if a.id != STS and a.type is unsourced.type
         and a.pqf_m79apclc is not None and a.pqf_m79apclc.is_sourced),
        None,
    )
    if other is None:
        pytest.skip("no second documented homogeneous armor to anchor a lower bound")
    reg2 = _with_anchors(reg, "ZZ_two_anchors", **{
        STS: PqfNeighborRelationship.UPPER, other.id: PqfNeighborRelationship.LOWER})
    expected = _bounded(reg2, "ZZ_two_anchors")
    if not (math.isfinite(expected.nbl_low_fps) and math.isfinite(expected.nbl_high_fps)):
        pytest.skip("the calc layer gave no two-sided bound for these anchors")

    pane = _show_bounded(reg2, "ZZ_two_anchors")
    assert pane["nbl_bracket"] == (
        f"{_whole(expected.nbl_low_fps)} {EN_DASH} {_whole(expected.nbl_high_fps)} fps")
    assert pane["banner"] == "⚠ " + expected.reason
    assert pane["verdict"] == "INDETERMINATE — plate quality undocumented; bounds only"


def test_no_usable_anchor_is_shown_as_no_bound_not_as_a_range() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=UNSOURCED, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=10.0)
    cv.calculate()

    expected = compute_shot(
        DeMarreKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, UNSOURCED, v_fps=2000.0, aof_deg=10.0,
                           thickness_in=8.0),
        reg,
    )
    assert isinstance(expected, BoundedResult) and not expected.has_any_bound
    pane = gh.result_pane(cv)
    assert pane["nbl_bracket"] == "no bound could be computed"
    assert pane["hbl_bracket"] == "not modelled by this formula"
    assert pane["verdict"] == "REFUSED — no bound could be computed"
    assert pane["banner"] == "⚠ " + expected.reason
    assert not NOT_A_NUMBER.search(gh.displayed_text(cv))


def test_an_incomplete_bracket_is_shown_as_incomplete_with_the_reason() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=28.0)   # Ob + 2.5 leaves the envelope
    cv.calculate()

    expected = compute_shot(
        DeMarreKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, STS, v_fps=2000.0, aof_deg=28.0, thickness_in=8.0),
        reg,
    )
    assert isinstance(expected, Result) and not expected.is_refused
    reason = expected.bracket.incomplete_reason
    assert reason, "precondition: the calc layer reports this bracket as incomplete"

    pane = gh.result_pane(cv)
    assert pane["nbl_bracket"] == (
        f"{_fps(expected.bracket.nbl_low_fps)} {EN_DASH} {_fps(expected.bracket.nbl_high_fps)}"
        f"   ({', '.join(expected.bracket.perturbations)})  — INCOMPLETE: {reason}"
    )
    assert f"Uncertainty bracket INCOMPLETE — {reason}" in pane["warning"]


def test_a_warning_level_result_shows_its_warning_next_to_the_number() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="USN Empirical", thickness=8.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=10.0)
    cv.calculate()
    expected = compute_shot(
        UsnEmpiricalKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, STS, v_fps=2000.0, aof_deg=10.0, thickness_in=8.0),
        reg,
    )
    assert expected.applicability.message, "precondition: USN Empirical always warns"
    pane = gh.result_pane(cv)
    assert pane["nbl"] == _fps(expected.naval_limit_fps)
    assert expected.applicability.message in pane["warning"]
    assert pane["banner"] == ""


# ---------------------------------------------------------------------------
# Refusals are shown as refusals, with the kernel's reason
# ---------------------------------------------------------------------------


def test_above_facehards_obliquity_limit_the_refusal_is_displayed() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    _setup(cv)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=80.0)
    cv.calculate()

    inputs = gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=1740.0, aof_deg=80.0,
                                thickness_in=12.0)
    expected = compute_shot(FacehardKernel(), inputs, reg)
    assert isinstance(expected, Result) and expected.is_refused
    message = expected.applicability.message
    assert "obliquity must be 0 to 75 degrees" in message

    pane = gh.result_pane(cv)
    assert pane["banner"] == f"⚠ Kernel refused this calculation: {message}"
    assert pane["verdict"] == f"REFUSED — {message}"
    for field in ("nbl", "nbl_bracket", "hbl", "hbl_bracket", "pct"):
        assert pane[field] == "—", field
    # The audit still identifies the shot and its geometry.
    assert f"REFUSED: {message}" in pane["audit"]
    assert "net obliquity = 80.00° from the normal" in pane["audit"]
    assert f"Gun:    {IOWA}" in pane["audit"]
    assert not NOT_A_NUMBER.search(gh.displayed_text(cv))
    assert dv.stack.currentIndex() == DamageView._STACK_EMPTY
    assert dv.empty_banner.text() == f"FACEHARD refused this shot: {message}"


def test_a_facehard_limit_above_4000_is_shown_as_facehd80_prints_it() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=70.0)
    cv.calculate()
    expected = compute_shot(
        FacehardKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=1740.0, aof_deg=70.0,
                           thickness_in=12.0),
        reg,
    )
    assert isinstance(expected, Result) and expected.naval_limit_fps > 4000, (
        "precondition: at 70 degrees this limit is beyond FACEHD80's 4000 ft/sec")

    assert cv.result_nbl.text() == ">4000 ft/sec"
    assert cv.result_pct.text().startswith("NBL >4000 ft/sec: no percentage")
    hidden = str(_whole(expected.naval_limit_fps))
    for label in (cv.result_nbl, cv.result_nbl_bracket, cv.result_pct, cv.result_verdict):
        assert hidden not in label.text()
    audit = cv.audit_text.toPlainText()
    assert "Navy limit (NBL): >4000 ft/sec" in audit
    assert 'FACEHD80 prints a limit above 4000 ft/sec as ">4000 ft/sec"' in audit


def test_facehard_refuses_a_homogeneous_plate_and_says_so() -> None:
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="FACEHARD", thickness=8.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=10.0)
    cv.calculate()
    assert cv.result_verdict.text().startswith(
        "REFUSED — FACEHARD is for face-hardened plate only")
    assert gh.shown(cv.banner)


# ---------------------------------------------------------------------------
# Finding 8: the audit identifies the shot
# ---------------------------------------------------------------------------


def test_the_audit_opens_with_an_inputs_block_that_identifies_the_shot() -> None:
    reg = gh.curated_registry()
    shell = reg.shell(IOWA, MK8)
    nation, index = shell.fh80_nation_index, shell.fh80_projectile_index
    assert nation is not None and index is not None, (
        "precondition: the 16-in Mk 8 record names a FACEHARD class")
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    cv.body_weight_spin.setValue(WB)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.target_angle.setValue(70.0)
    cv.belt_inc.setValue(19.0)
    cv.target_heel.setValue(3.0)
    cv.target_pitch.setValue(-1.5)
    cv.flare_spin.setValue(-5.0)
    cv.yaw_spin.setValue(2.0)
    cv.calculate()

    audit = cv.audit_text.toPlainText()
    lines = audit.splitlines()
    assert lines[0].startswith("Alpheidae v")
    assert lines[2] == "--- Inputs ---"
    for expected in (
        f"Gun:    {IOWA} — {reg.guns[IOWA].name}",
        f"Shell:  {MK8}",
        f"weight as fired WT = {shell.weight_lb:g} lb",
        f"Armor:  {CLASS_A}",
        "Plate thickness T = 12 in",
        "Kernel: FACEHARD",
        "Striking velocity: 1740 fps — manual override",
        "Angle mode: detailed — target plate class belt",
        "angle of fall 14.92°",
        "target angle 70.00°",
        "plate inclination +19.00°",
        "target heel +3.00°",
        "target pitch -1.50°",
        "hull flare -5.00°",
        "yaw +2.00°",
        f"Body weight WB: {WB:g} lb  [entered on the Calculation tab]",
        "Nose coverings lost before impact: none",
        "Strongly curved plate: no",
        "Backing: none",
        f"FACEHARD projectile class: {projectile_menu.nation_name(nation)} {index} — ",
        f"FACEHARD armor class: {reg.armors[CLASS_A].fh80_armor_index} (",
    ):
        assert expected in audit, expected

    # Every component the reducer formed is listed with its value.
    breakdown = reduce_to_net_obliquity(DetailedAngleInputs(
        angle_of_fall_deg=14.92, target_angle_deg=70.0, belt_inclination_deg=19.0,
        target_heel_deg=3.0, target_pitch_deg=-1.5, hull_flare_deg=-5.0, yaw_deg=2.0,
    ))
    for label, value in (*breakdown.theta_v_components, *breakdown.theta_h_components):
        assert f"{label} = {value + 0.0:+.2f}°" in audit, label
    assert f"net obliquity = {breakdown.theta_net_deg:.2f}° from the normal" in audit


def test_the_audit_says_which_inputs_the_selected_kernel_does_not_use() -> None:
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="De Marre", thickness=8.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=10.0)
    cv.curved_plate_check.setChecked(True)          # FACEHARD-only answer
    cv.calculate()
    audit = cv.audit_text.toPlainText()
    assert "NOT used by De Marre: the FACEHARD projectile class, body weight" in audit
    assert "Strongly curved plate" not in audit
    assert "it has no plate-quality input" in audit


def test_expert_mode_audit_says_the_detailed_inputs_are_not_used() -> None:
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.expert_radio.setChecked(True)
    cv.theta_v_spin.setValue(20.0)
    cv.theta_h_spin.setValue(30.0)
    cv.calculate()
    audit = cv.audit_text.toPlainText()
    assert "Angle mode: expert" in audit
    assert "angle of fall and the detailed inputs are NOT used" in audit
    assert "θ_v = 20.00°, θ_h = 30.00°" in audit


# ---------------------------------------------------------------------------
# Finding 9: data provenance
# ---------------------------------------------------------------------------


def test_the_sources_of_the_data_records_are_displayed() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    cv.range_spin.setValue(20000.0)
    cv.calculate()

    gun, shell, armor = reg.guns[IOWA], reg.shell(IOWA, MK8), reg.armors[CLASS_A]
    table = _iowa_table(reg)
    citations = cv.citations_label.text()
    audit = cv.audit_text.toPlainText()
    assert "<b>Formula</b>" in citations and "<b>Data</b>" in citations
    assert "--- Data sources ---" in audit
    records = (
        (f"Range table {table.id}", table.sources),
        (f"Shell {MK8}", shell.sources),
        (f"Gun {IOWA}", gun.sources),
        (f"Armor {CLASS_A}", armor.sources),
        (f"Armor {CLASS_A}, FACEHARD plate quality", armor.pqf_facehard.sources),
    )
    for role, sources in records:
        assert html.escape(role) in citations, role
        assert sources, f"precondition: {role} carries a source in the curated data"
        for citation in sources:
            assert html.escape(citation.source) in citations
            assert citation.source in audit
    assert "[USER ENTRY]" not in audit and "[user entry]" not in citations
    # What the shell record says about itself travels with the audit.
    if shell.notes:
        assert f"Notes in the record of shell {MK8}:" in audit
        assert shell.notes.strip().splitlines()[0] in audit


def test_a_record_without_a_source_is_listed_as_unsourced() -> None:
    reg = gh.curated_registry()
    bare = reg.armors[CLASS_A].model_copy(update={"id": "ZZ_no_source", "sources": []})
    reg2 = dataclasses.replace(reg, armors={**reg.armors, bare.id: bare})
    window = gh.main_window(reg2)
    cv = window.calc_view
    _setup(cv, armor=bare.id)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.calculate()
    assert "Armor ZZ_no_source: (no source recorded)" in cv.audit_text.toPlainText()
    assert "(no source recorded)" in cv.citations_label.text()


def test_user_entries_are_marked_wherever_they_are_used() -> None:
    reg = gh.curated_registry()
    reg2 = dataclasses.replace(
        reg, user_gun_ids=frozenset({IOWA}), user_armor_ids=frozenset({CLASS_A}))
    window = gh.main_window(reg2)
    cv = window.calc_view
    _setup(cv)
    assert cv.gun_combo.currentText().endswith("(user)")
    assert cv.armor_combo.currentText().endswith("(user)")
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.calculate()
    audit = cv.audit_text.toPlainText()
    assert f"Gun {IOWA}  [USER ENTRY]:" in audit
    assert f"Armor {CLASS_A}  [USER ENTRY]:" in audit
    assert "<b>[user entry]</b>" in cv.citations_label.text()


# ---------------------------------------------------------------------------
# Muzzle-velocity-matched range tables
# ---------------------------------------------------------------------------


def test_a_range_table_for_another_muzzle_velocity_is_named_and_not_used() -> None:
    curated = gh.curated_registry()
    shell = curated.shell(IOWA, MK8)
    new_gun_mv = shell.new_gun_mv_fps
    other_mv = new_gun_mv - 150.0
    # The only table is for another muzzle velocity than the shell's new-gun MV.
    reg = gh.with_only_range_table(
        curated, _iowa_table(curated).id, id="zz_other_mv", mv_fps=other_mv)
    table = reg.range_tables["zz_other_mv"]
    row = table.rows[2]

    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="USN Empirical", thickness=8.0)
    cv.range_spin.setValue(row.range_yd)

    named = f"zz_other_mv is for MV {_whole(other_mv)} fps"
    assert f"no range table for MV {_whole(new_gun_mv)} fps (new gun)" in cv.vstrike_label.text()
    assert named in cv.vstrike_label.text()
    # ... with what to choose to use it: no MV mode of the record matches.
    assert f'enter {_whole(other_mv)} fps as the "manual" MV to use it' in (
        cv.vstrike_label.text())
    cv.calculate()
    assert cv.result_verdict.text().startswith("NO RESULT")
    assert named in cv.result_verdict.text()
    assert (f"Range table 'zz_other_mv' is for MV {_whole(other_mv)} fps, not the MV selected "
            f"(new gun: {_whole(new_gun_mv)} fps) — not used.") in cv.audit_text.toPlainText()

    # Entering the table's own muzzle velocity selects it.
    cv.mv_radio_manual.click()
    cv.mv_manual.setValue(other_mv)
    shown = f"{_whole(row.vstrike_fps)} fps  (range table zz_other_mv, exact)"
    assert cv.vstrike_label.text() == shown
    cv.calculate()
    assert cv.result_vstrike.text() == shown
    assert f"computed for MV {_whole(other_mv)} fps" in cv.audit_text.toPlainText()


def test_a_table_for_the_average_gun_mv_says_which_mv_mode_selects_it() -> None:
    curated = gh.curated_registry()
    new_gun_mv = curated.shell(IOWA, MK8).new_gun_mv_fps
    worn = new_gun_mv - 75.0
    reg = gh.with_only_range_table(
        gh.with_shell(curated, IOWA, MK8, avg_gun_mv_fps=worn),
        _iowa_table(curated).id, id="zz_avg_gun", mv_fps=worn)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv, armor=STS, kernel="USN Empirical", thickness=8.0)
    cv.range_spin.setValue(reg.range_tables["zz_avg_gun"].rows[2].range_yd)
    assert (f'zz_avg_gun is for MV {_whole(worn)} fps — select MV "avg gun" to use it'
            in cv.vstrike_label.text())

    cv.mv_radio_avg.click()
    assert "(range table zz_avg_gun, exact)" in cv.vstrike_label.text()
    cv.calculate()
    assert cv.result_nbl.text().endswith(" fps")
    assert f"Muzzle velocity selected: avg gun: {_whole(worn)} fps" in (
        cv.audit_text.toPlainText())


def test_with_several_tables_the_one_for_the_selected_mv_is_used_and_the_rest_named() -> None:
    curated = gh.curated_registry()
    base = _iowa_table(curated)
    slower = base.model_copy(update={"id": "zz_slower", "mv_fps": base.mv_fps - 100.0})
    reg = dataclasses.replace(
        curated, range_tables={base.id: base, slower.id: slower})
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv)
    cv.range_spin.setValue(base.rows[2].range_yd)
    cv.calculate()
    audit = cv.audit_text.toPlainText()
    assert f"(range table {base.id}, exact)" in cv.result_vstrike.text()
    assert (f"Range table 'zz_slower' is for MV {_whole(slower.mv_fps)} fps, not the MV "
            "selected") in audit


# ---------------------------------------------------------------------------
# Finding 15: the Krupp row
# ---------------------------------------------------------------------------


def test_the_krupp_row_is_selectable_and_named() -> None:
    reg = gh.curated_registry()
    # A gun / shell / face-hardened plate for which G.Kdos. 100 gives both the
    # INTACT and the BROKEN coefficient, taken from the kernel's own table.
    case = next(
        ((gun, shell, key.armor_id)
         for key in KRUPP_C_TABLE if key.plate_state is PlateState.INTACT
         and KruppCKey(key.shell_id, key.armor_id, PlateState.BROKEN) in KRUPP_C_TABLE
         and key.armor_id in reg.armors
         for gun in reg.guns.values() for shell in gun.shells if shell.id == key.shell_id),
        None,
    )
    assert case is not None, "precondition: a registry shell with both Krupp rows"
    gun, shell, armor_id = case

    window = gh.main_window()
    cv = window.calc_view
    gh.select(cv.gun_combo, gun.id)
    gh.select(cv.shell_combo, shell.id)
    gh.select(cv.armor_combo, armor_id)
    cv.kernel_combo.setCurrentText("Krupp All-Purpose")
    cv.thickness_spin.setValue(12.6)
    assert cv.krupp_row_combo.isEnabled()
    gh.manual_shot(cv, v_fps=1800.0, aof_deg=0.0)

    shown_nbl = {}
    for index, state in enumerate((PlateState.INTACT, PlateState.BROKEN)):
        cv.krupp_row_combo.setCurrentIndex(index)
        cv.calculate()
        expected = compute_shot(
            KruppAllPurposeKernel(state),
            gh.shot_as_entered(reg, gun.id, shell.id, armor_id, v_fps=1800.0, aof_deg=0.0,
                               thickness_in=12.6),
            reg,
        )
        assert isinstance(expected, Result) and not expected.is_refused
        audit = cv.audit_text.toPlainText()
        assert cv.result_nbl.text() == _fps(expected.naval_limit_fps)
        assert f"Krupp row asked for: KC n/A — projectile {state.name}" in audit
        assert (f"Krupp row used by the kernel: plate_state = "
                f"{expected.intermediates['plate_state']}, "
                f"C = {expected.intermediates['C_krupp']}") in audit
        assert f"Kernel: Krupp All-Purpose (KC n/A — projectile {state.name})" in audit
        shown_nbl[state] = cv.result_nbl.text()
    assert shown_nbl[PlateState.INTACT] != shown_nbl[PlateState.BROKEN]

    cv.kernel_combo.setCurrentText("De Marre")
    assert not cv.krupp_row_combo.isEnabled()


def test_krupp_without_a_documented_coefficient_is_refused_with_the_reason() -> None:
    reg = gh.curated_registry()
    assert not any(key.shell_id == MK8 for key in KRUPP_C_TABLE), (
        "precondition: G.Kdos. 100 lists no row for the US 16-in Mk 8")
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv, armor=KC_NA, kernel="Krupp All-Purpose", thickness=12.6)
    gh.manual_shot(cv, v_fps=1800.0, aof_deg=0.0)
    cv.calculate()
    expected = compute_shot(
        KruppAllPurposeKernel(PlateState.INTACT),
        gh.shot_as_entered(reg, IOWA, MK8, KC_NA, v_fps=1800.0, aof_deg=0.0,
                           thickness_in=12.6),
        reg,
    )
    assert expected.is_refused
    assert cv.result_verdict.text() == f"REFUSED — {expected.applicability.message}"
    assert cv.result_nbl.text() == "—"


# ---------------------------------------------------------------------------
# FACEHARD's own questions
# ---------------------------------------------------------------------------


def test_facehard_questions_are_disabled_for_other_kernels() -> None:
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    assert cv.facehard_box.isEnabled()
    for name in ("M79APCLC", "De Marre", "Krupp All-Purpose", "USN Empirical"):
        cv.kernel_combo.setCurrentText(name)
        assert not cv.facehard_box.isEnabled(), name
    cv.kernel_combo.setCurrentText("FACEHARD")
    assert cv.facehard_box.isEnabled()


def test_the_projectile_class_defaults_to_the_record_and_shows_okuns_text() -> None:
    reg = gh.curated_registry()
    shell = reg.shell(IOWA, MK8)
    nation, index = shell.fh80_nation_index, shell.fh80_projectile_index
    assert nation is not None and index is not None
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    assert cv.fh_class_combo.currentData() == nation * 100 + index
    assert cv.fh_class_combo.count() == projectile_menu.PROJECTILE_COUNTS[nation]
    label = projectile_menu.menu_label(nation, index)
    assert cv.fh_class_combo.currentText() == f"{index}. {label}"
    assert label in cv.fh_class_text.text()
    assert "shell record" in cv.fh_class_text.text()
    # The record's own notes on the class are shown under the selector.
    if shell.notes:
        assert gh.shown(cv.fh_class_notes)
        assert cv.fh_class_notes.toPlainText() == (
            "Shell record notes: " + shell.notes.strip())
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.calculate()
    assert (f"FACEHARD projectile class: {projectile_menu.nation_name(nation)} {index} — "
            f"{label} [shell record;") in cv.audit_text.toPlainText()


def test_an_unmapped_shell_is_refused_until_a_class_is_chosen() -> None:
    curated = gh.curated_registry()
    nation = curated.shell(IOWA, MK8).fh80_nation_index
    assert nation is not None
    notes = "Candidate classes: see Okun's menu."
    reg = gh.with_shell(curated, IOWA, MK8, fh80_projectile_index=None, notes=notes)

    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv, thickness=3.0)
    cv.body_weight_spin.setValue(WB)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=10.0)

    assert cv.fh_class_combo.currentText() == "(not mapped — choose)"
    assert cv.fh_class_combo.count() == projectile_menu.PROJECTILE_COUNTS[nation] + 1
    assert "refuses it until one is chosen" in cv.fh_class_text.text()
    assert cv.fh_class_notes.toPlainText() == "Shell record notes: " + notes
    cv.calculate()
    assert cv.result_verdict.text().startswith("REFUSED — ")
    assert "choose the FACEHARD class by hand" in cv.result_verdict.text()
    assert "FACEHARD projectile class: not mapped (none chosen)" in cv.audit_text.toPlainText()

    index = next(i for i, _label in projectile_menu.menu_entries(nation)
                 if get_projectile(nation, i).apcap == 2)      # a hard-capped class
    gh.select(cv.fh_class_combo, nation * 100 + index)
    assert "chosen here" in cv.fh_class_text.text()
    cv.calculate()
    expected = compute_shot(
        FacehardKernel(nation_index=nation, projectile_index=index),
        gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=2000.0, aof_deg=10.0,
                           thickness_in=3.0, body_weight_lb=WB),
        reg,
    )
    assert isinstance(expected, Result) and not expected.is_refused
    assert cv.result_nbl.text() == _fps(expected.naval_limit_fps)
    assert (f"{projectile_menu.nation_name(nation)} {index} — "
            f"{projectile_menu.menu_label(nation, index)} [chosen on the Calculation tab; "
            "the shell record names none;") in cv.audit_text.toPlainText()


def test_a_shell_without_a_nation_is_offered_every_nations_menu() -> None:
    reg = gh.with_shell(gh.curated_registry(), IOWA, MK8,
                        fh80_nation_index=None, fh80_projectile_index=None)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv)
    assert cv.fh_class_combo.currentText() == "(not mapped — choose)"
    assert cv.fh_class_combo.count() == sum(projectile_menu.PROJECTILE_COUNTS.values()) + 1
    assert cv.fh_class_combo.findData(609) >= 0         # Japan 9 is on offer


def test_choosing_another_class_than_the_records_is_used_and_recorded() -> None:
    reg = gh.curated_registry()
    shell = reg.shell(IOWA, MK8)
    nation, record_index = shell.fh80_nation_index, shell.fh80_projectile_index
    other = next(i for i, _label in projectile_menu.menu_entries(nation)
                 if i != record_index and get_projectile(nation, i).apcap == 2)
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    cv.body_weight_spin.setValue(WB)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    gh.select(cv.fh_class_combo, nation * 100 + other)
    cv.calculate()
    expected = compute_shot(
        FacehardKernel(nation_index=nation, projectile_index=other),
        gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=1740.0, aof_deg=14.92,
                           thickness_in=12.0, body_weight_lb=WB),
        reg,
    )
    assert isinstance(expected, Result) and not expected.is_refused
    assert cv.result_nbl.text() == _fps(expected.naval_limit_fps)
    audit = cv.audit_text.toPlainText()
    name = projectile_menu.nation_name(nation)
    assert f"{name} {other} — " in audit
    assert (f"chosen on the Calculation tab; the shell record names {name} {record_index} — "
            in audit)


def test_body_weight_field_prefill_unknown_and_facehd80s_gate() -> None:
    curated = gh.curated_registry()
    reg = gh.with_shell(curated, IOWA, MK8, body_weight_lb=2355.6)
    shell = reg.shell(IOWA, MK8)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv)
    # Prefilled from the record; the record's value is what is computed with.
    assert cv.body_weight_spin.value() == pytest.approx(2355.6)
    assert not gh.shown(cv.body_weight_hint)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.calculate()
    assert "Body weight WB: 2355.6 lb  [shell record]" in cv.audit_text.toPlainText()

    # Below WT/2: FACEHD80's own gate, shown at the field and by the kernel.
    too_light = shell.weight_lb / 2 - 100.0
    cv.body_weight_spin.setValue(too_light)
    assert gh.shown(cv.body_weight_hint)
    assert "WT/2 <= WB <= WT" in cv.body_weight_hint.text()
    assert "FACEHARD will refuse the body weight entered" in cv.body_weight_hint.text()
    cv.calculate()
    expected = compute_shot(
        FacehardKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=1740.0, aof_deg=14.92,
                           thickness_in=12.0, body_weight_lb=too_light),
        reg,
    )
    assert expected.is_refused
    assert cv.result_verdict.text() == f"REFUSED — {expected.applicability.message}"
    assert "[entered on the Calculation tab]" in cv.audit_text.toPlainText()

    # "unknown" is a legal entry, and the field then says what WB is.
    cv.body_weight_spin.setValue(0.0)
    assert cv.body_weight_spin.text() == "unknown"
    hint = cv.body_weight_hint.text()
    assert gh.shown(cv.body_weight_hint)
    assert "Body weight set to unknown" in hint
    assert "WITHOUT AP cap, hood and windscreen (FH80SBM2.BAS:359-366)" in hint
    assert f"WT = {shell.weight_lb:g} lb" in hint
    cv.calculate()
    assert "Body weight WB: unknown (not given)" in cv.audit_text.toPlainText()


def test_a_shell_record_without_body_weight_says_so_at_the_field_and_the_result() -> None:
    """Most shell records carry no sourced body weight: the field, the result
    pane and the Damage tab must each say what is missing and what WB is."""
    reg = gh.with_shell(gh.curated_registry(), IOWA, MK8, body_weight_lb=None)
    window = gh.main_window(reg)
    cv, dv = window.calc_view, window.damage_view
    _setup(cv)
    assert cv.body_weight_spin.text() == "unknown"
    assert gh.shown(cv.body_weight_hint)
    assert "The shell record gives no body weight" in cv.body_weight_hint.text()
    assert "post-impact results (Damage State tab) are unavailable" in (
        cv.body_weight_hint.text())

    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.calculate()
    shot = FacehardKernel().compute_shot(gh.shot_as_entered(
        reg, IOWA, MK8, CLASS_A, v_fps=1740.0, aof_deg=14.92, thickness_in=12.0))
    assert shot.limits is not None and shot.damage is None and shot.damage_unavailable

    # The limits are computed and shown ...
    pane = gh.result_pane(cv)
    assert pane["nbl"] == _fps(shot.result.naval_limit_fps)
    # ... and the result pane says the Damage tab is empty, why, and the remedy.
    assert "Damage State tab: post-impact results unavailable — " in pane["warning"]
    assert shot.damage_unavailable in pane["warning"]
    assert 'Enter the projectile body weight (WB) under "FACEHARD inputs"' in pane["warning"]
    assert "Body weight WB: unknown (not given)  [unknown — the shell record gives none]" in (
        pane["audit"])

    assert dv.stack.currentIndex() == DamageView._STACK_FACEHARD
    assert gh.shown(dv.damage_unavailable_banner)
    banner = dv.damage_unavailable_banner.text()
    assert banner.startswith("Post-impact results unavailable: " + shot.damage_unavailable)
    assert "WITHOUT AP cap, hood and windscreen (FH80SBM2.BAS:359-366)" in banner
    assert "WT/2 <= WB <= WT" in banner

    # Entering a body weight fills the Damage tab.
    cv.body_weight_spin.setValue(WB)
    assert not gh.shown(cv.body_weight_hint)
    cv.calculate()
    assert not gh.shown(dv.damage_unavailable_banner)
    assert dv.pentyp_value.text().startswith("PENTYP = ")
    assert "post-impact results unavailable" not in gh.result_pane(cv)["warning"]


def test_a_reload_keeps_what_the_user_entered_for_facehard() -> None:
    curated = gh.curated_registry()
    shell = curated.shell(IOWA, MK8)
    nation, record_index = shell.fh80_nation_index, shell.fh80_projectile_index
    other = next(i for i, _label in projectile_menu.menu_entries(nation)
                 if i != record_index and get_projectile(nation, i).apcap == 2)
    reg = gh.with_shell(curated, IOWA, MK8, body_weight_lb=None)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv, armor=CLASS_A, thickness=9.5)
    cv.body_weight_spin.setValue(WB)                     # typed in by the user
    gh.select(cv.fh_class_combo, nation * 100 + other)   # chosen by the user
    cv.windscreen_removed_check.setChecked(True)
    cv.windscreen_weight_spin.setValue(30.0)

    cv.replace_registry(reg)        # Data ▸ Reload, or after Add Gun / Add Armor
    assert cv.gun_combo.currentData() == IOWA and cv.armor_combo.currentData() == CLASS_A
    assert cv.body_weight_spin.value() == WB
    assert cv.fh_class_combo.currentData() == nation * 100 + other
    assert cv.windscreen_removed_check.isChecked()
    assert cv.windscreen_weight_spin.value() == 30.0
    assert cv.windscreen_weight_spin.isEnabled()

    # A field the user had NOT touched follows the reloaded record.
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv)
    assert cv.body_weight_spin.text() == "unknown"
    cv.replace_registry(gh.with_shell(curated, IOWA, MK8, body_weight_lb=2100.0))
    assert cv.body_weight_spin.value() == 2100.0
    assert cv.fh_class_combo.currentData() == nation * 100 + record_index


def test_only_the_nose_questions_facehd80_would_ask_are_enabled() -> None:
    curated = gh.curated_registry()

    def asked_for(reg, **answers) -> tuple[str, ...]:
        shell = reg.shell(IOWA, MK8)
        cls = (shell.fh80_nation_index, shell.fh80_projectile_index)
        return resolve_nose_coverings(
            get_projectile(*cls).apcap, caphd_for(*cls),
            f32(shell.weight_lb), f32(shell.body_weight_lb), **answers,
        ).asked

    def enabled(cv) -> dict[str, bool]:
        return {
            "cap_removed": cv.cap_removed_check.isEnabled(),
            "caphd_removed": cv.caphd_removed_check.isEnabled(),
            "windscreen_removed": cv.windscreen_removed_check.isEnabled(),
        }

    # A hard-capped US class without cap head.
    us_hard = next(i for i, _l in projectile_menu.menu_entries(1)
                   if get_projectile(1, i).apcap == 2)
    reg = gh.with_shell(curated, IOWA, MK8, fh80_nation_index=1,
                        fh80_projectile_index=us_hard, body_weight_lb=WB)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv)
    asked = asked_for(reg)
    assert enabled(cv) == {q: q in asked for q in enabled(cv)}
    assert enabled(cv)["cap_removed"] and not enabled(cv)["caphd_removed"]
    assert gh.one_line(cv.cap_removed_check.text()) == (
        "Has the AP Cap (and all other nose coverings) been removed?")
    assert not cv.windscreen_weight_spin.isEnabled()
    cv.windscreen_removed_check.setChecked(True)
    assert cv.windscreen_weight_spin.isEnabled()
    # "Cap removed" answered yes: FACEHD80 asks nothing further.
    cv.cap_removed_check.setChecked(True)
    assert asked_for(reg, cap_removed=True) == ("cap_removed",)
    assert not cv.windscreen_removed_check.isEnabled()
    assert not cv.windscreen_weight_spin.isEnabled()

    # Japanese Type 91 with cap head (Japan 9, CAPHD = 2): the cap-head
    # question, with its weight.
    assert caphd_for(6, 9) == 2
    reg = gh.with_shell(curated, IOWA, MK8, fh80_nation_index=6,
                        fh80_projectile_index=9, body_weight_lb=WB)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv)
    asked = asked_for(reg)
    assert "caphd_removed" in asked
    assert enabled(cv) == {q: q in asked for q in enabled(cv)}
    assert gh.one_line(cv.caphd_removed_check.text()) == "Have the Windscreen and Cap Head been removed?"
    assert not cv.caphd_weight_spin.isEnabled()
    cv.caphd_removed_check.setChecked(True)
    assert cv.caphd_weight_spin.isEnabled()

    # A hooded class: the first question is FACEHD80's hood wording.
    hooded = next(i for i, _l in projectile_menu.menu_entries(1)
                  if get_projectile(1, i).apcap == -1)
    reg = gh.with_shell(curated, IOWA, MK8, fh80_nation_index=1,
                        fh80_projectile_index=hooded, body_weight_lb=WB)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv)
    assert gh.one_line(cv.cap_removed_check.text()) == "Have both Hood, if any, and Windscreen been removed?"

    # No body weight: FACEHD80 cannot put the questions; nothing is enabled.
    reg = gh.with_shell(curated, IOWA, MK8, body_weight_lb=None)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv)
    assert enabled(cv) == {"cap_removed": False, "caphd_removed": False,
                           "windscreen_removed": False}
    assert gh.shown(cv.nose_hint) and "Body weight unknown" in cv.nose_hint.text()


def test_nose_covering_answers_reach_the_kernel_and_the_audit() -> None:
    reg = gh.curated_registry()
    shell = reg.shell(IOWA, MK8)
    cls = (shell.fh80_nation_index, shell.fh80_projectile_index)
    assert "windscreen_removed" in resolve_nose_coverings(
        get_projectile(*cls).apcap, caphd_for(*cls), f32(shell.weight_lb), f32(WB),
    ).asked, "precondition: FACEHD80 asks about the windscreen for this class"
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    cv.body_weight_spin.setValue(WB)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)

    def expect(**answers) -> Result:
        result = compute_shot(
            FacehardKernel(),
            gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=1740.0, aof_deg=14.92,
                               thickness_in=12.0, body_weight_lb=WB, **answers),
            reg,
        )
        assert isinstance(result, Result) and not result.is_refused
        return result

    cv.windscreen_removed_check.setChecked(True)
    cv.windscreen_weight_spin.setValue(30.0)
    cv.calculate()
    expected = expect(windscreen_removed=True, windscreen_weight_lb=30.0)
    audit = cv.audit_text.toPlainText()
    assert cv.result_nbl.text() == _fps(expected.naval_limit_fps)
    assert "Nose coverings lost before impact: windscreen only removed (weight 30 lb)" in audit
    assert f"WT_IMPACT = {expected.intermediates['WT_IMPACT']:.6g}" in audit

    cv.cap_removed_check.setChecked(True)
    cv.calculate()
    expected = expect(cap_removed=True)     # the windscreen question is no longer put
    audit = cv.audit_text.toPlainText()
    assert cv.result_nbl.text() == _fps(expected.naval_limit_fps)
    assert ("Nose coverings lost before impact: AP cap / hood and all nose coverings removed"
            in audit)
    assert "windscreen only removed" not in audit


def test_the_cap_head_answer_reaches_the_kernel_for_japanese_type_91() -> None:
    reg = gh.with_shell(gh.curated_registry(), IOWA, MK8, fh80_nation_index=6,
                        fh80_projectile_index=9, body_weight_lb=WB)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv)
    gh.manual_shot(cv, v_fps=1600.0, aof_deg=20.0)
    cv.calculate()
    intact = cv.result_nbl.text()

    cv.caphd_removed_check.setChecked(True)
    cv.caphd_weight_spin.setValue(100.0)
    cv.calculate()
    expected = compute_shot(
        FacehardKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=1600.0, aof_deg=20.0,
                           thickness_in=12.0, caphd_removed=True,
                           caphd_windscreen_weight_lb=100.0),
        reg,
    )
    assert isinstance(expected, Result) and not expected.is_refused
    assert cv.result_nbl.text() == _fps(expected.naval_limit_fps)
    assert cv.result_nbl.text() != intact
    assert ("windscreen and cap head removed (combined weight 100 lb)"
            in cv.audit_text.toPlainText())


def _soft_capped_us_class() -> int:
    """A US class with a soft AP cap (HARD = 1), from Okun's own table."""
    return next(i for i, _l in projectile_menu.menu_entries(1)
                if get_projectile(1, i).apcap == 1)


def test_the_15_to_20_degree_soft_cap_answer_is_offered_only_when_asked() -> None:
    soft = _soft_capped_us_class()
    reg = gh.with_shell(gh.curated_registry(), IOWA, MK8, fh80_nation_index=1,
                        fh80_projectile_index=soft, body_weight_lb=WB)

    def expect(thickness: float, works: bool) -> Result | None:
        result = compute_shot(
            FacehardKernel(),
            gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=1400.0, aof_deg=17.0,
                               thickness_in=thickness, softcap_works_in_zomr=works),
            reg,
        )
        return result if isinstance(result, Result) and not result.is_refused else None

    # A plate for which the answer changes the limit FACEHD80 reports.
    thickness = next(
        (t for t in (6.0, 9.0, 12.0, 4.0)
         if (yes := expect(t, True)) is not None and (no := expect(t, False)) is not None
         and yes.intermediates.get("ZOMR_ASKED") == 1
         and round(yes.naval_limit_fps) != round(no.naval_limit_fps)),
        None,
    )
    assert thickness is not None, (
        "precondition: a shot in the 15-20 degree zone where the answer matters")
    yes, no = expect(thickness, True), expect(thickness, False)

    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv, thickness=thickness)
    gh.manual_shot(cv, v_fps=1400.0, aof_deg=17.0)
    assert not cv.softcap_works_check.isEnabled()   # nothing calculated yet

    cv.calculate()
    assert cv.softcap_works_check.isEnabled() and cv.softcap_works_check.isChecked()
    assert gh.one_line(cv.softcap_works_check.text()) == (
        "Do you wish the projectile's SOFT AP cap or HOOD to work?")
    assert "INSIDE SOFT AP CAP & HOOD 15-20 DEGREE SHATTER ZONE OF MIXED RESULTS." in (
        cv.zomr_note.text())
    assert cv.result_nbl.text() == _fps(yes.naval_limit_fps)

    assert ("zone of mixed results: yes (FACEHD80 asks this for this shot)"
            in cv.audit_text.toPlainText())

    cv.softcap_works_check.click()          # the user answers "no": recalculated
    assert not cv.softcap_works_check.isChecked()
    assert cv.result_nbl.text() == _fps(no.naval_limit_fps)
    assert ("zone of mixed results: no (FACEHD80 asks this for this shot)"
            in cv.audit_text.toPlainText())

    # Outside the zone the question is not put, and the answer goes back to yes.
    cv.aof_manual.setValue(30.0)
    cv.calculate()
    assert not cv.softcap_works_check.isEnabled()
    assert cv.softcap_works_check.isChecked()
    assert "zone of mixed results: not asked for this shot" in cv.audit_text.toPlainText()


def test_a_soft_capped_class_without_body_weight_is_refused_with_the_reason() -> None:
    soft = _soft_capped_us_class()
    reg = gh.with_shell(gh.curated_registry(), IOWA, MK8, fh80_nation_index=1,
                        fh80_projectile_index=soft, body_weight_lb=None)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv, thickness=6.0)
    gh.manual_shot(cv, v_fps=1400.0, aof_deg=10.0)
    cv.calculate()
    expected = compute_shot(
        FacehardKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=1400.0, aof_deg=10.0,
                           thickness_in=6.0),
        reg,
    )
    assert expected.is_refused and "body weight" in expected.applicability.message
    assert cv.result_verdict.text() == f"REFUSED — {expected.applicability.message}"
    assert gh.shown(cv.body_weight_hint)


def test_backing_and_curved_plate_answers_reach_the_kernel() -> None:
    reg = gh.curated_registry()
    window = gh.main_window()
    cv = window.calc_view
    _setup(cv)
    cv.body_weight_spin.setValue(WB)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=20.0)
    cv.calculate()
    without = cv.result_nbl.text()

    cv.curved_plate_check.setChecked(True)
    cv.backing_group.setChecked(True)
    cv.backing_metal_spin.setValue(2.0)
    cv.backing_metal_type_combo.setCurrentIndex(1)      # type 2
    cv.backing_num_plates_spin.setValue(2)
    cv.calculate()
    expected = compute_shot(
        FacehardKernel(),
        gh.shot_as_entered(reg, IOWA, MK8, CLASS_A, v_fps=2000.0, aof_deg=20.0,
                           thickness_in=12.0, body_weight_lb=WB, curved_plate=True,
                           backing_metal_total_in=2.0, backing_metal_type=2,
                           backing_num_plates=2),
        reg,
    )
    assert isinstance(expected, Result) and not expected.is_refused
    audit = cv.audit_text.toPlainText()
    assert cv.result_nbl.text() == _fps(expected.naval_limit_fps)
    assert cv.result_nbl.text() != without
    assert "Strongly curved plate: yes" in audit
    assert "Backing: metal 2 in (2 plates; Mild (Medium) Steel thru WWI (Q = 0.7))" in audit
    assert f"TEFF = {expected.intermediates['TEFF']:.6g}" in audit


# ---------------------------------------------------------------------------
# Finding 19: tooltips say what the reducer does
# ---------------------------------------------------------------------------


def test_angle_tooltips_state_the_reducers_conventions() -> None:
    window = gh.main_window()
    cv = window.calc_view

    flare = cv.flare_spin.toolTip()
    assert "faces toward the BOW" in flare
    assert "θ_h = (90° - target angle) - hull flare" in flare
    # ... and that formula is what the reducer does, on and off the beam.
    for target_angle, hull_flare in ((90.0, 10.0), (60.0, 10.0), (60.0, -10.0), (120.0, 10.0)):
        breakdown = reduce_to_net_obliquity(DetailedAngleInputs(
            angle_of_fall_deg=0.0, target_angle_deg=target_angle, hull_flare_deg=hull_flare))
        assert breakdown.theta_h_deg == pytest.approx(abs((90.0 - target_angle) - hull_flare))

    def net(**inputs) -> float:
        return reduce_to_net_obliquity(DetailedAngleInputs(**inputs)).theta_net_deg

    deck, across = TargetClass.DECK, TargetClass.TRANSVERSE_BULKHEAD

    # Plate inclination: + adds to the angle of fall at broadside; - subtracts;
    # a deck ignores it.
    tip = cv.belt_inc.toolTip()
    assert "+ = top edge toward the firer" in tip and "top edge OUTBOARD" in tip
    assert "ADDS to the angle of fall at broadside" in tip
    assert "not used for a deck" in tip
    assert net(angle_of_fall_deg=15.0, belt_inclination_deg=19.0) == pytest.approx(34.0)
    assert net(angle_of_fall_deg=15.0, belt_inclination_deg=-10.0) == pytest.approx(5.0)
    assert net(angle_of_fall_deg=20.0, belt_inclination_deg=19.0, target_class=deck) == (
        pytest.approx(net(angle_of_fall_deg=20.0, target_class=deck)))

    # Deck inclination: + turns the deck toward a firer on the beam.
    assert "turns the deck toward a firer on the beam" in cv.deck_inc.toolTip()
    assert net(angle_of_fall_deg=20.0, deck_inclination_deg=3.0, target_class=deck) == (
        pytest.approx(67.0))

    # Heel: + toward the firer; like inclination for a side plate, turns a
    # deck toward the firer, leaves a transverse bulkhead alone.
    tip = cv.target_heel.toolTip()
    assert "heels TOWARD the firer" in tip
    assert "acts exactly like plate inclination" in tip
    assert "a transverse bulkhead is not affected" in tip
    assert net(angle_of_fall_deg=15.0, target_heel_deg=5.0) == pytest.approx(
        net(angle_of_fall_deg=15.0, belt_inclination_deg=5.0))
    assert net(angle_of_fall_deg=20.0, target_heel_deg=5.0, target_class=deck) == (
        pytest.approx(65.0))
    assert net(angle_of_fall_deg=10.0, target_angle_deg=30.0, target_heel_deg=5.0,
               target_class=across) == pytest.approx(
        net(angle_of_fall_deg=10.0, target_angle_deg=30.0, target_class=across))

    # Pitch: + bow up; nothing for a vertical side plate; a deck is tilted
    # away from a firer ahead and toward one astern.
    tip = cv.target_pitch.toolTip()
    assert "+ = bow up" in tip and "No effect on a vertical side plate" in tip
    assert "away from a firer ahead and toward a firer astern" in tip
    assert net(angle_of_fall_deg=15.0, target_pitch_deg=5.0) == pytest.approx(15.0)
    level = net(angle_of_fall_deg=20.0, target_class=deck)
    assert net(angle_of_fall_deg=20.0, target_pitch_deg=5.0, target_angle_deg=0.0,
               target_class=deck) > level
    assert net(angle_of_fall_deg=20.0, target_pitch_deg=5.0, target_angle_deg=180.0,
               target_class=deck) < level
    assert net(angle_of_fall_deg=10.0, target_angle_deg=30.0, target_pitch_deg=5.0,
               target_class=across) < net(
        angle_of_fall_deg=10.0, target_angle_deg=30.0, target_class=across)

    # Yaw: half its magnitude, + toward the target's bow.
    tip = cv.yaw_spin.toolTip()
    assert "HALF its magnitude" in tip and "+ = toward the target's bow" in tip
    assert net(angle_of_fall_deg=0.0, target_angle_deg=60.0, yaw_deg=4.0) == (
        pytest.approx(32.0))
    assert net(angle_of_fall_deg=0.0, target_angle_deg=120.0, yaw_deg=4.0) == (
        pytest.approx(28.0))
    warned = reduce_to_net_obliquity(DetailedAngleInputs(
        angle_of_fall_deg=0.0, target_angle_deg=60.0, yaw_deg=12.0))
    assert "beyond that the audit carries a warning" in tip
    assert any("WARNING" in note for note in warned.audit_notes)

    assert "90° = perfect broadside" in cv.target_angle.toolTip()
    assert "below the horizontal" in cv.aof_used_label.toolTip()

    # A transverse bulkhead faces the bow for a firer forward of the beam.
    assert net(angle_of_fall_deg=0.0, target_angle_deg=0.0, target_class=across) == (
        pytest.approx(0.0))
    assert net(angle_of_fall_deg=0.0, target_angle_deg=180.0, target_class=across) == (
        pytest.approx(0.0))
    assert net(angle_of_fall_deg=0.0, target_angle_deg=30.0, hull_flare_deg=10.0,
               target_class=across) == pytest.approx(30.0)      # flare not used

    # Expert mode combines the two angles by Okun's cosine product.
    assert "cos θ_net = cos θ_v · cos θ_h" in cv.theta_v_spin.toolTip()
    assert expert_obliquity(20.0, 30.0).theta_net_deg == pytest.approx(math.degrees(
        math.acos(math.cos(math.radians(20.0)) * math.cos(math.radians(30.0)))))

    classes = [cv.target_class_combo.itemData(i) for i in range(cv.target_class_combo.count())]
    assert classes == [tc.value for tc in TargetClass]
    assert "transverse_bulkhead" in classes
    assert "transverse_bulkhead is a plate across the ship" in cv.target_class_combo.toolTip()


def test_the_kd_estimate_is_labelled_an_estimate_everywhere() -> None:
    reg = _no_tables()
    gun, shell = reg.guns[IOWA], reg.shell(IOWA, MK8)
    window = gh.main_window(reg)
    cv = window.calc_view
    _setup(cv)
    cv.range_spin.setValue(25000.0)
    assert cv.vstrike_label.text() == "(no range table for this gun/shell)"

    cv.kd_estimate_check.setChecked(True)
    cv.calculate()
    est = estimate_at_range(caliber_mm=gun.caliber_mm, mass_kg=shell.weight_kg,
                            mv_fps=shell.new_gun_mv_fps, range_yd=25000.0, nation=gun.nation)
    pane = gh.result_pane(cv)
    assert pane["vstrike"] == f"{_whole(est.vstrike_fps)} fps  ({est.drag_table} estimate)"
    assert "trajectory ESTIMATE (form factor not fitted), not range-table values" in (
        pane["warning"])
    assert f"KD-table ESTIMATE: drag table {est.drag_table}, form factor 1.00" in pane["audit"]
    assert f"atmosphere {est.atmosphere.value}" in pane["audit"]
    assert cv.aof_used_label.text() == f"{est.aof_deg:.2f}°  — {est.drag_table} estimate"

    # Out of the estimator's reach: refused, with its reason.
    cv.range_spin.setValue(60000.0)
    with pytest.raises(KdOutOfRange) as refusal:
        estimate_at_range(caliber_mm=gun.caliber_mm, mass_kg=shell.weight_kg,
                          mv_fps=shell.new_gun_mv_fps, range_yd=60000.0, nation=gun.nation)
    assert cv.vstrike_label.text() == f"(KD estimator refused: {refusal.value})"
    assert cv.aof_used_label.text() == "— (unresolved; see above)"
