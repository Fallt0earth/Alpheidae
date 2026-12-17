"""GUI smoke tests: every tab and dialog runs end to end, offscreen.

What each tab DISPLAYS is checked in depth by tests/test_gui_calc.py,
test_gui_damage.py, test_gui_chart_bearing.py and test_gui_main_window.py,
and the Add Gun / Add Armor dialogs by tests/test_user_data_dialogs.py; this
module keeps the short "does the whole path run" checks. `tests.gui_harness`
sets the offscreen platform and keeps every test here away from the real
per-user data directory.
"""

from __future__ import annotations

import pytest

from alpheidae.geometry.compound_angle import DetailedAngleInputs
from alpheidae.gui.bearing_view import BearingSweepRequest
from alpheidae.gui.chart_view import PlotRequest
from alpheidae.gui.damage_view import DamageView
from alpheidae.gui.main_window import MainWindow
from tests import gui_harness as gh
from tests.gui_harness import isolated_user_data  # noqa: F401  (autouse fixture)

pytestmark = pytest.mark.gui


@pytest.fixture(scope="module")
def qapp():
    return gh.app()


@pytest.fixture(scope="module")
def registry():
    return gh.curated_registry()


def test_mainwindow_constructs_and_runs_a_calculation(qapp, registry) -> None:
    """End-to-end: open MainWindow, click Calculate, verify NBL appears."""
    window = MainWindow(registry)
    cv = window.calc_view

    gh.select(cv.armor_combo, "US_ClassA_WWII")
    gh.select(cv.gun_combo, "US_16in_50_Mk7")
    cv.kernel_combo.setCurrentText("FACEHARD")

    # Trigger the calculation
    cv.calculate()

    # Result NBL should be a non-empty fps string
    text = cv.result_nbl.text()
    assert text != "—", f"NBL not populated; got: {text!r}"
    assert "fps" in text, f"NBL text missing 'fps': {text!r}"

    # Audit trail should mention the kernel
    audit = cv.audit_text.toPlainText()
    assert "FACEHARD" in audit or "facehard" in audit, "audit trail missing kernel name"


def test_kd_estimator_falls_back_for_gun_without_range_table(qapp, registry) -> None:
    """v1.7 Item 1: with the KD-estimator box ticked, calc tab can resolve
    V_strike + AoF for a gun and shell that have no range table."""
    window = MainWindow(gh.without_range_tables(registry))
    cv = window.calc_view
    gh.select(cv.gun_combo, "BR_16in_45_Mk1")
    gh.select(cv.armor_combo, "US_STS_ClassB_WWII")
    cv.range_spin.setValue(25000.0)

    # Without the KD box ticked, label should say no range table
    cv.kd_estimate_check.setChecked(False)
    cv._refresh_range_table_lookup()
    assert "no range table" in cv.vstrike_label.text().lower()
    assert "override" in cv.aof_label.text().lower()

    # Tick the KD estimator and verify the labels populate
    cv.kd_estimate_check.setChecked(True)
    cv._refresh_range_table_lookup()
    assert "fps" in cv.vstrike_label.text(), (
        f"KD estimator did not populate V_strike: {cv.vstrike_label.text()!r}"
    )
    assert "KD8 estimate" in cv.vstrike_label.text()
    assert "°" in cv.aof_label.text()
    assert "KD8 estimate" in cv.aof_label.text()

    # Run a calculation through the full path; audit should cite KD8
    cv.kernel_combo.setCurrentText("USN Empirical")
    cv.calculate()
    audit = cv.audit_text.toPlainText()
    assert "KD-table ESTIMATE" in audit and "KD8" in audit, (
        f"calculation audit missing KD-table mention; got:\n{audit[:500]}"
    )
    assert cv.result_nbl.text().endswith(" fps")


def test_mainwindow_unsourced_armor_shows_banner(qapp, registry) -> None:
    """Russian unsourced armor + M79APCLC must show the bounded banner."""
    window = MainWindow(registry)
    cv = window.calc_view
    gh.select(cv.armor_combo, "RU_legacy_homog_unsourced")
    cv.kernel_combo.setCurrentText("M79APCLC")
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=10.0)
    cv.calculate()

    # In offscreen mode without window.show() the visibility chain isn't active,
    # so check isHidden (explicit hidden state) rather than isVisible.
    assert not cv.banner.isHidden(), "Unsourced-PQF banner should not be hidden"
    assert "undocumented" in cv.banner.text().lower()


def test_chart_view_plots_pen_vs_range(qapp, registry) -> None:
    """Trigger the chart view's plot method and verify it doesn't raise."""
    window = MainWindow(registry)
    window.chart_view.plot(PlotRequest.for_records(
        registry,
        gun_id="US_16in_50_Mk7", shell_id="US_AP_Mk8",
        armor_id="US_ClassA_WWII", plate_thickness_in=12.0,
        kernel_name="FACEHARD",
    ))
    # The figure should have at least one axes after plotting
    assert len(window.chart_view.figure.axes) >= 1


def test_chart_view_kd_estimator_fallback_for_gun_without_range_table(qapp, registry) -> None:
    """v1.7 follow-on: pen-vs-range chart can drive itself off the KD8
    estimator when no range table covers the gun."""
    bare = gh.without_range_tables(registry)
    window = MainWindow(bare)
    cv = window.calc_view

    gun_id = "BR_16in_45_Mk1"
    gun = bare.guns[gun_id]
    shell_id = gun.shells[0].id
    mv_fps = gun.shells[0].new_gun_mv_fps or gun.shells[0].avg_gun_mv_fps

    def request(*, use_kd_estimator: bool) -> PlotRequest:
        return PlotRequest.for_records(
            bare, gun_id=gun_id, shell_id=shell_id,
            armor_id="US_STS_ClassB_WWII", plate_thickness_in=8.0,
            kernel_name="USN Empirical",
            mv_fps=mv_fps, use_kd_estimator=use_kd_estimator,
        )

    # Without the KD flag, chart refuses with a guidance message
    window.chart_view.plot(request(use_kd_estimator=False))
    assert "No range table" in window.chart_view.title_label.text()
    assert "KD-table" in window.chart_view.title_label.text()
    assert window.chart_view.figure.axes == []

    # With the KD flag + a real MV, the chart populates
    window.chart_view.plot(request(use_kd_estimator=True))
    assert len(window.chart_view.figure.axes) >= 1
    title = window.chart_view.title_label.text()
    assert "KD8 estimator" in title

    # And the calc-tab signal carries the KD flag through to the chart
    gh.select(cv.gun_combo, gun_id)
    gh.select(cv.armor_combo, "US_STS_ClassB_WWII")
    cv.kernel_combo.setCurrentText("USN Empirical")
    cv.kd_estimate_check.setChecked(True)
    cv._on_plot_clicked()
    assert len(window.chart_view.figure.axes) >= 1
    assert "KD8 estimator" in window.chart_view.title_label.text()


def test_bearing_sweep_view_runs_via_calc_tab(qapp, registry) -> None:
    """v1.6 historian-feedback wind-rose chart: clicking 'Sweep all bearings →'
    on the calc tab populates the bearing-sweep tab's table + polar chart."""
    window = MainWindow(registry)
    cv = window.calc_view

    # Set up a deterministic shot — Iowa AP Mk 8 vs STS 8" via De Marre
    # (avoids FACEHARD's heavier compute path while still exercising the signal).
    gh.select(cv.gun_combo, "US_16in_50_Mk7")
    gh.select(cv.armor_combo, "US_STS_ClassB_WWII")
    cv.kernel_combo.setCurrentText("De Marre")
    cv.thickness_spin.setValue(8.0)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)

    # Click the sweep button (signal-driven path)
    cv._on_sweep_clicked()

    # Bearing tab now active and populated
    bv = window.bearing_view
    assert window._tabs.currentWidget() is bv
    # Default resolution = 1.0° → 360 rows
    assert bv.table.rowCount() == 360
    # Chart figure has at least one polar axes
    assert len(bv.figure.axes) >= 1
    # Status label updated
    assert "kernel = De Marre" in bv.status_label.text()


def test_bearing_sweep_view_csv_export(qapp, registry, tmp_path) -> None:
    """CSV export writes a header block + one row per bearing."""
    window = MainWindow(registry)
    bv = window.bearing_view
    request = BearingSweepRequest.for_records(
        registry,
        gun_id="US_16in_50_Mk7",
        shell_id="US_AP_Mk8",
        armor_id="US_STS_ClassB_WWII",
        plate_thickness_in=8.0,
        kernel_name="De Marre",
        striking_velocity_fps=1740.0,
        base_angle_inputs=DetailedAngleInputs(
            angle_of_fall_deg=14.92, target_angle_deg=90.0,
        ),
    )
    bv.run_sweep(request)
    # Use the lower-level _write_csv to avoid the QFileDialog
    out_path = tmp_path / "sweep.csv"
    bv._write_csv(out_path)
    assert out_path.exists()
    content = out_path.read_text(encoding="utf-8-sig")
    # Header block contains scenario inputs
    assert "# Gun" in content
    assert "US_AP_Mk8" in content
    assert "De Marre" in content
    # Column header + 360 data rows
    assert content.count("\n") >= 360


def test_bearing_sweep_chart_renders_input_summary_legend(qapp, registry) -> None:
    """Historian-feedback round 2: the polar chart carries a second legend
    summarizing the scenario inputs (gun/shell/range/AoF/plate/armor type).

    Drives both modes (range-table lookup and manual override) since the
    summary's range row is conditional on `range_yd is not None`.
    """
    window = MainWindow(registry)
    bv = window.bearing_view

    # Mode 1: range-table lookup → range_yd populated, "Range:" row shows yd
    bv.run_sweep(BearingSweepRequest.for_records(
        registry,
        gun_id="US_16in_50_Mk7",
        shell_id="US_AP_Mk8",
        armor_id="US_ClassA_WWII",
        plate_thickness_in=12.0,
        kernel_name="USN Empirical",
        striking_velocity_fps=1740.0,
        base_angle_inputs=DetailedAngleInputs(
            angle_of_fall_deg=14.92, target_angle_deg=90.0,
        ),
        range_yd=20000.0,
    ))
    summary = next(
        t.get_text() for t in bv.figure.texts if t.get_text().startswith("Inputs"))
    assert "20,000 yd" in summary
    assert "Mark 7" in summary
    assert "US_AP_Mk8" in summary
    assert "US_ClassA_WWII" in summary
    assert "(FH)" in summary  # face-hardened shorthand

    # Mode 2: manual override → range_yd=None, summary shows "(manual override)"
    bv.run_sweep(BearingSweepRequest.for_records(
        registry,
        gun_id="US_16in_50_Mk7",
        shell_id="US_AP_Mk8",
        armor_id="US_STS_ClassB_WWII",
        plate_thickness_in=8.0,
        kernel_name="M79APCLC",
        striking_velocity_fps=2000.0,
        base_angle_inputs=DetailedAngleInputs(
            angle_of_fall_deg=10.0, target_angle_deg=90.0,
        ),
        range_yd=None,
    ))
    summary_override = next(
        t.get_text() for t in bv.figure.texts if t.get_text().startswith("Inputs")
    )
    assert "manual override" in summary_override
    assert "(homog.)" in summary_override


def test_bearing_sweep_csv_export_via_calc_tab_signal_path(
    qapp, registry, tmp_path
) -> None:
    """Regression: Qt's QVariant round-trip for str-Enum subclasses
    (TargetClass) downgrades to plain str, so naively calling .value on
    target_class breaks the CSV export. Drive the full signal path
    (calc tab → bearing tab → _write_csv) to make sure the boundary
    normalization holds."""
    window = MainWindow(registry)
    cv = window.calc_view
    bv = window.bearing_view

    gh.select(cv.gun_combo, "US_16in_50_Mk7")
    gh.select(cv.armor_combo, "US_STS_ClassB_WWII")
    cv.kernel_combo.setCurrentText("De Marre")
    cv.thickness_spin.setValue(8.0)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    # Default target_class_combo selection is 'belt' — drives the
    # Qt round-trip we care about.
    cv._on_sweep_clicked()

    # Sweep ran — table populated
    assert bv.table.rowCount() == 360
    # CSV export must NOT raise on the str-Enum round-trip
    out_path = tmp_path / "sweep_via_calc.csv"
    bv._write_csv(out_path)
    content = out_path.read_text(encoding="utf-8-sig")
    assert "# Target plate class,belt" in content


def test_damage_view_populates_on_facehard_calculation(qapp, registry) -> None:
    """A FACEHARD shot with a body weight fires the damage chain: the Damage
    tab shows FACEHD80's screens, PENTYP and the limits table."""
    window = MainWindow(registry)
    cv = window.calc_view
    dv = window.damage_view

    gh.select(cv.gun_combo, "US_16in_50_Mk7")
    gh.select(cv.armor_combo, "US_ClassA_WWII")
    cv.kernel_combo.setCurrentText("FACEHARD")
    cv.thickness_spin.setValue(12.0)
    cv.body_weight_spin.setValue(2000.0)
    # Override V_strike + AoF to drive a deterministic shot independent of
    # range tables — a high-VS Iowa shot that should be a complete pen.
    gh.manual_shot(cv, v_fps=2200.0, aof_deg=15.0)
    cv.calculate()

    # FACEHARD pane is the active stack page after a FACEHARD calc.
    assert dv.stack.currentIndex() == DamageView._STACK_FACEHARD
    assert dv.pentyp_value.text().startswith("PENTYP = ")
    assert "USUAL RESULTS" in dv.fh80_report_text.toPlainText()
    assert dv.limits_table.rowCount() == 8


def test_damage_view_shows_empty_state_for_kernel_without_post_impact(
    qapp, registry,
) -> None:
    """Switching to a non-post-impact kernel (De Marre) clears the damage
    tab back to its empty pane."""
    window = MainWindow(registry)
    cv = window.calc_view
    dv = window.damage_view

    gh.select(cv.armor_combo, "US_STS_ClassB_WWII")
    cv.kernel_combo.setCurrentText("De Marre")
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=10.0)
    cv.calculate()

    # The damage tab should be on its empty pane.
    assert dv.stack.currentIndex() == DamageView._STACK_EMPTY
    assert "De Marre" in dv.empty_banner.text()


def test_caphd_removed_checkbox_is_the_cap_head_question(qapp, registry) -> None:
    """The checkbox once labelled "AP cap removed (diving shell — JP Type 91
    only)" is FACEHD80's question "Have the Windscreen and Cap Head been
    removed?", put only for the Japanese cap-head classes (Japan 8-10). For
    any other class it is disabled and has no effect on the result."""
    window = MainWindow(registry)
    cv = window.calc_view

    assert gh.one_line(cv.caphd_removed_check.text()) == "Have the Windscreen and Cap Head been removed?"
    assert cv.caphd_removed_check.isChecked() is False

    gh.select(cv.gun_combo, "US_16in_50_Mk7")
    gh.select(cv.armor_combo, "US_ClassA_WWII")
    cv.kernel_combo.setCurrentText("FACEHARD")
    cv.thickness_spin.setValue(12.0)
    cv.body_weight_spin.setValue(2000.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=15.0)
    cv.calculate()
    nbl_intact_text = cv.result_nbl.text()
    assert nbl_intact_text.endswith(" fps")

    # A US class has no cap head: the question is not put.
    assert not cv.caphd_removed_check.isEnabled()
    cv.caphd_removed_check.setChecked(True)
    cv.calculate()
    assert cv.result_nbl.text() == nbl_intact_text

    # A Japanese cap-head class gets the question.
    capped = gh.with_shell(registry, "US_16in_50_Mk7", "US_AP_Mk8",
                           fh80_nation_index=6, fh80_projectile_index=9,
                           body_weight_lb=2000.0)
    window = MainWindow(capped)
    gh.select(window.calc_view.gun_combo, "US_16in_50_Mk7")
    assert window.calc_view.caphd_removed_check.isEnabled()


def test_curved_plate_checkbox_routes_through_to_kernel(qapp, registry) -> None:
    """v1.6: the curved-plate question on the Calculation tab plumbs through
    ShotInputs.curved_plate → FacehardInputs.curved_plate without crashing.
    CRVFLAG semantics covered by unit tests in test_facehard_spike.py.
    """
    window = MainWindow(registry)
    cv = window.calc_view
    assert cv.curved_plate_check.isChecked() is False

    gh.select(cv.gun_combo, "US_16in_50_Mk7")
    gh.select(cv.armor_combo, "US_ClassA_WWII")
    cv.kernel_combo.setCurrentText("FACEHARD")
    cv.thickness_spin.setValue(12.0)
    cv.body_weight_spin.setValue(2000.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=50.0)
    cv.calculate()
    assert "CRVFLAG = 0" in cv.audit_text.toPlainText()

    cv.curved_plate_check.setChecked(True)
    cv.calculate()
    audit = cv.audit_text.toPlainText()
    assert "Strongly curved plate: yes" in audit
    assert "CRVFLAG = 1" in audit


def test_armor_backing_changes_nbl(qapp, registry) -> None:
    """v1.6: enabling the ARMORBACK group with metal backing raises the
    computed NBL because TEFF goes up.
    """
    window = MainWindow(registry)
    cv = window.calc_view
    assert cv.backing_group.isChecked() is False

    gh.select(cv.gun_combo, "US_16in_50_Mk7")
    gh.select(cv.armor_combo, "US_ClassA_WWII")
    cv.kernel_combo.setCurrentText("FACEHARD")
    cv.thickness_spin.setValue(12.0)
    cv.body_weight_spin.setValue(2000.0)
    gh.manual_shot(cv, v_fps=2000.0, aof_deg=20.0)
    cv.calculate()
    nbl_no_backing = cv.result_nbl.text()

    cv.backing_group.setChecked(True)
    cv.backing_metal_spin.setValue(2.0)
    cv.calculate()
    nbl_with_backing = cv.result_nbl.text()
    assert nbl_no_backing != nbl_with_backing


def test_manage_user_entries_dialog_lists_and_refreshes(qapp, registry, tmp_path, monkeypatch) -> None:
    """v1.6 Item 10 follow-on: dialog lists user-saved YAMLs from disk and
    refreshes after deletion. Uses a tmp dir as the user data root.
    """
    # Redirect user_data_root to a tmp dir with a fake gun and armor YAML
    fake_root = tmp_path / "user_data"
    (fake_root / "guns").mkdir(parents=True)
    (fake_root / "armors").mkdir(parents=True)
    gun_yaml = fake_root / "guns" / "test_gun.yaml"
    gun_yaml.write_text("id: test_gun\n", encoding="utf-8")
    armor_yaml = fake_root / "armors" / "test_armor.yaml"
    armor_yaml.write_text("id: test_armor\n", encoding="utf-8")

    import alpheidae.gui.manage_user_entries_dialog as md
    monkeypatch.setattr(md, "user_data_root", lambda: fake_root)

    dialog = md.ManageUserEntriesDialog(parent=None)
    assert dialog._guns_list.count() == 1
    assert dialog._armors_list.count() == 1
    assert dialog._guns_list.item(0).text() == "test_gun"
    assert dialog._armors_list.item(0).text() == "test_armor"

    # Direct delete (skip QMessageBox confirm by removing the file out-of-band
    # then refreshing — this exercises the list refresh, not the confirm
    # dialog itself which would block in offscreen mode).
    gun_yaml.unlink()
    dialog._refresh_lists()
    assert dialog._guns_list.count() == 0
    assert dialog._armors_list.count() == 1


def test_damage_view_renders_m79_post_impact(qapp, registry) -> None:
    """v1.6 Item 7 follow-on: running M79APCLC populates the M79 pane on
    the damage tab (regime, EX/DF, VR, energy density), in the program's own
    units and wording."""
    window = MainWindow(registry)
    cv = window.calc_view
    dv = window.damage_view

    gh.select(cv.gun_combo, "US_16in_50_Mk7")
    gh.select(cv.armor_combo, "US_STS_ClassB_WWII")
    cv.kernel_combo.setCurrentText("M79APCLC")
    cv.thickness_spin.setValue(8.0)
    # Drive a high-VS shot that should produce a complete penetration so
    # VR / EX populate as numbers rather than "UNDEFINED".
    gh.manual_shot(cv, v_fps=2400.0, aof_deg=10.0)
    cv.calculate()

    # M79 pane is the active stack page.
    assert dv.stack.currentIndex() == DamageView._STACK_M79
    # Header: regime sentence populated (not the empty dash).
    assert dv.m79_bfpen_value.text() != "—"
    # Reference velocities populated, in M79apclc's own unit wording.
    assert dv.m79_nbl_value.text().endswith(" feet/second")
    # VR populated as a velocity since VS > NBL.
    assert dv.m79_vr_value.text().endswith(" feet/second")
    # Energy density rendered.
    assert "ft-lbs/in^3" in dv.m79_energy_value.text()
