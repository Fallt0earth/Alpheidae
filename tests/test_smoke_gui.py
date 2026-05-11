"""GUI smoke test: instantiate MainWindow, run a calculation programmatically."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

# Force offscreen Qt platform BEFORE PySide6 is imported anywhere
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from alpheidae.data.loader import load_all  # noqa: E402
from alpheidae.gui.damage_view import DamageView  # noqa: E402
from alpheidae.gui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication(["test"])
    yield app


@pytest.fixture(scope="module")
def registry():
    return load_all(Path(__file__).resolve().parents[1] / "data", user_root=False)


def test_mainwindow_constructs_and_runs_a_calculation(qapp, registry) -> None:
    """End-to-end: open MainWindow, click Calculate, verify NBL appears."""
    window = MainWindow(registry)
    cv = window.calc_view

    # Default selections: first gun (Iowa 16"/50), first shell, first armor.
    # Default range is 20000 yd, default thickness is 12 in. Pick US Class A.
    armor_idx = cv.armor_combo.findData("US_ClassA_WWII")
    if armor_idx >= 0:
        cv.armor_combo.setCurrentIndex(armor_idx)
    gun_idx = cv.gun_combo.findData("US_16in_50_Mk7")
    if gun_idx >= 0:
        cv.gun_combo.setCurrentIndex(gun_idx)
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
    V_strike + AoF for guns that have no published range table."""
    window = MainWindow(registry)
    cv = window.calc_view

    # BR 16"/45 Mk I (Nelson class) — no range table in the v1.7 corpus.
    gun_idx = cv.gun_combo.findData("BR_16in_45_Mk1")
    assert gun_idx >= 0, "BR_16in_45_Mk1 must be in the registry"
    cv.gun_combo.setCurrentIndex(gun_idx)
    cv.range_spin.setValue(25000.0)

    # Without the KD box ticked, label should say no range table
    cv.kd_estimate_check.setChecked(False)
    cv._refresh_range_table_lookup()
    assert "no range table" in cv.vstrike_label.text().lower() or \
           "use override" in cv.aof_label.text().lower()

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
    cv.kernel_combo.setCurrentText("De Marre")
    cv.calculate()
    audit = cv.audit_text.toPlainText()
    assert "KD-table" in audit or "KD8" in audit, (
        f"calculation audit missing KD-table mention; got:\n{audit[:500]}"
    )


def test_mainwindow_unsourced_armor_shows_banner(qapp, registry) -> None:
    """Russian unsourced armor + M79APCLC must show the bounded banner."""
    window = MainWindow(registry)
    cv = window.calc_view
    armor_idx = cv.armor_combo.findData("RU_legacy_homog_unsourced")
    assert armor_idx >= 0, "Russian unsourced armor missing from registry"
    cv.armor_combo.setCurrentIndex(armor_idx)
    cv.kernel_combo.setCurrentText("M79APCLC")
    cv.override_check.setChecked(True)
    cv.vstrike_manual.setValue(2000.0)
    cv.aof_manual.setValue(10.0)
    cv.calculate()

    # In offscreen mode without window.show() the visibility chain isn't active,
    # so check isHidden (explicit hidden state) rather than isVisible.
    assert not cv.banner.isHidden(), "Unsourced-PQF banner should not be hidden"
    assert "undocumented" in cv.banner.text().lower()


def test_chart_view_plots_pen_vs_range(qapp, registry) -> None:
    """Trigger the chart view's plot method and verify it doesn't raise."""
    window = MainWindow(registry)
    window.chart_view.plot(
        gun_id="US_16in_50_Mk7", shell_id="US_AP_Mk8",
        armor_id="US_ClassA_WWII", plate_thickness_in=12.0,
        kernel_name="FACEHARD",
    )
    # The figure should have at least one axes after plotting
    assert len(window.chart_view.figure.axes) >= 1


def test_chart_view_kd_estimator_fallback_for_gun_without_range_table(qapp, registry) -> None:
    """v1.7 follow-on: pen-vs-range chart can drive itself off the KD8
    estimator when no range table covers the gun."""
    window = MainWindow(registry)
    cv = window.calc_view

    # Pick a gun without a range table (BR Nelson 16"/45 Mk I)
    gun_id = "BR_16in_45_Mk1"
    gun = registry.guns[gun_id]
    shell_id = gun.shells[0].id
    mv_fps = gun.shells[0].new_gun_mv_fps or gun.shells[0].avg_gun_mv_fps

    # Without the KD flag, chart refuses with a guidance message
    window.chart_view.plot(
        gun_id=gun_id, shell_id=shell_id,
        armor_id="US_ClassA_WWII", plate_thickness_in=12.0,
        kernel_name="De Marre",
        mv_fps=mv_fps, use_kd_estimator=False,
    )
    assert "No range table" in window.chart_view.title_label.text()
    assert "KD-table" in window.chart_view.title_label.text()

    # With the KD flag + a real MV, the chart populates
    window.chart_view.plot(
        gun_id=gun_id, shell_id=shell_id,
        armor_id="US_ClassA_WWII", plate_thickness_in=12.0,
        kernel_name="De Marre",
        mv_fps=mv_fps, use_kd_estimator=True,
    )
    assert len(window.chart_view.figure.axes) >= 1
    title = window.chart_view.title_label.text()
    assert "KD8 estimator" in title

    # And the calc-tab signal carries the KD flag through to the chart
    cv.gun_combo.setCurrentIndex(cv.gun_combo.findData(gun_id))
    cv.kd_estimate_check.setChecked(True)
    cv._on_plot_clicked()
    # Plot ran without raising; same axes assertion
    assert len(window.chart_view.figure.axes) >= 1


def test_bearing_sweep_view_runs_via_calc_tab(qapp, registry) -> None:
    """v1.6 historian-feedback wind-rose chart: clicking 'Sweep all bearings →'
    on the calc tab populates the bearing-sweep tab's table + polar chart."""
    window = MainWindow(registry)
    cv = window.calc_view

    # Set up a deterministic shot — Iowa AP Mk 8 vs WWII Class A 12" via De Marre
    # (avoids FACEHARD's heavier compute path while still exercising the signal).
    cv.gun_combo.setCurrentIndex(cv.gun_combo.findData("US_16in_50_Mk7"))
    cv.armor_combo.setCurrentIndex(cv.armor_combo.findData("US_ClassA_WWII"))
    cv.kernel_combo.setCurrentText("De Marre")
    cv.thickness_spin.setValue(12.0)
    cv.override_check.setChecked(True)
    cv.vstrike_manual.setValue(1740.0)
    cv.aof_manual.setValue(14.92)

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
    from alpheidae.gui.bearing_view import BearingSweepRequest
    from alpheidae.geometry.compound_angle import DetailedAngleInputs

    window = MainWindow(registry)
    bv = window.bearing_view
    request = BearingSweepRequest(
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


def test_bearing_sweep_chart_renders_input_summary_legend(
    qapp, registry, tmp_path
) -> None:
    """Historian-feedback round 2: the polar chart carries a second legend
    summarizing the scenario inputs (gun/shell/range/AoF/plate/armor type).

    Drives both modes (range-table lookup and manual override) since the
    summary's range row is conditional on `range_yd is not None`.
    """
    from alpheidae.gui.bearing_view import BearingSweepRequest
    from alpheidae.geometry.compound_angle import DetailedAngleInputs

    window = MainWindow(registry)
    bv = window.bearing_view

    # Mode 1: range-table lookup → range_yd populated, "Range:" row shows yd
    req_with_range = BearingSweepRequest(
        gun_id="US_16in_50_Mk7",
        shell_id="US_AP_Mk8",
        armor_id="US_ClassA_WWII",
        plate_thickness_in=12.0,
        kernel_name="De Marre",
        striking_velocity_fps=1740.0,
        base_angle_inputs=DetailedAngleInputs(
            angle_of_fall_deg=14.92, target_angle_deg=90.0,
        ),
        range_yd=20000.0,
    )
    bv.run_sweep(req_with_range)
    # Pull all figure texts (suptitle + legends + free text annotations)
    texts_with_range = [t.get_text() for t in bv.figure.texts]
    summary = next(t for t in texts_with_range if t.startswith("Inputs"))
    assert "20,000 yd" in summary
    assert "Mark 7" in summary
    assert "US_AP_Mk8" in summary
    assert "US_ClassA_WWII" in summary
    assert "(FH)" in summary  # face-hardened shorthand

    # Mode 2: manual override → range_yd=None, summary shows "(manual override)"
    req_override = BearingSweepRequest(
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
    )
    bv.run_sweep(req_override)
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
    normalization in _on_sweep_clicked + the defensive guard in
    _write_csv both hold."""
    window = MainWindow(registry)
    cv = window.calc_view
    bv = window.bearing_view

    cv.gun_combo.setCurrentIndex(cv.gun_combo.findData("US_16in_50_Mk7"))
    cv.armor_combo.setCurrentIndex(cv.armor_combo.findData("US_STS_ClassB_WWII"))
    cv.kernel_combo.setCurrentText("De Marre")
    cv.thickness_spin.setValue(8.0)
    cv.override_check.setChecked(True)
    cv.vstrike_manual.setValue(1740.0)
    cv.aof_manual.setValue(14.92)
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
    """Iowa AP Mk 8 vs WWII Class A at 30° / VS=2200 fps fires the FACEHARD
    damage chain. The damage tab should display PENTYP, EX, plug weights,
    and a residual velocity (or '—' for under-NBL hits)."""
    window = MainWindow(registry)
    cv = window.calc_view
    dv = window.damage_view

    cv.gun_combo.setCurrentIndex(cv.gun_combo.findData("US_16in_50_Mk7"))
    cv.armor_combo.setCurrentIndex(cv.armor_combo.findData("US_ClassA_WWII"))
    cv.kernel_combo.setCurrentText("FACEHARD")
    cv.thickness_spin.setValue(12.0)
    # Override V_strike + AoF to drive a deterministic shot independent of
    # range tables — a high-VS Iowa shot that should be a complete pen.
    cv.override_check.setChecked(True)
    cv.vstrike_manual.setValue(2200.0)
    cv.aof_manual.setValue(15.0)
    cv.aof_detailed.setValue(15.0)
    cv.calculate()

    # Damage tab populated — PENTYP value is "PENTYP = N" not the empty dash.
    assert "PENTYP" in dv.pentyp_value.text()
    # FACEHARD pane is the active stack page after a FACEHARD calc.
    assert dv.stack.currentIndex() == DamageView._STACK_FACEHARD


def test_add_gun_dialog_validates_and_round_trips(qapp, registry, tmp_path,
                                                    monkeypatch) -> None:
    """Driving AddGunDialog programmatically: fill in fields, click Save,
    save to a tmp user-data root, reload, verify the gun appears in the
    CalcView gun_combo with the (user) suffix.

    Uses monkeypatch to redirect user_data_root() to tmp_path so the test
    leaves no filesystem trace outside the pytest tmp dir.
    """
    from alpheidae.data import user_data_io
    from alpheidae.gui.main_window import MainWindow
    from alpheidae.gui.user_data_dialogs import AddGunDialog

    # Redirect user-data writes to tmp_path
    monkeypatch.setattr(user_data_io, "user_data_root", lambda: tmp_path)

    window = MainWindow(registry)
    cv = window.calc_view

    # Drive the dialog
    dialog = AddGunDialog(set(window.registry.guns.keys()), window)
    dialog.id_edit.setText("ZZ_test_user_gun")
    dialog.name_edit.setText("Test User Gun")
    # Find ZZ in the combo
    zz_idx = dialog.nation_combo.findData("ZZ")
    dialog.nation_combo.setCurrentIndex(zz_idx)
    dialog.caliber_in_spin.setValue(8.0)
    dialog.calibers_spin.setValue(50.0)
    dialog.year_spin.setValue(1925)
    dialog.shell_id_edit.setText("ZZ_test_shell")
    dialog.shell_w_lb_spin.setValue(256.0)
    dialog.source_text_edit.setText("Test fixture for v1.5 Item 10b")
    # Trigger Save through the validation path
    dialog._on_save()
    gun = dialog.result_gun()
    assert gun is not None
    assert gun.id == "ZZ_test_user_gun"

    # Persist and reload
    user_data_io.save_user_gun(gun, root=tmp_path)
    new_registry = __import__("alpheidae.data.loader", fromlist=["load_all"]).load_all(
        Path(__file__).resolve().parents[1] / "data", user_root=tmp_path,
    )
    cv.replace_registry(new_registry)

    # Combo now has the user entry, flagged with "(user)"
    idx = cv.gun_combo.findData("ZZ_test_user_gun")
    assert idx >= 0
    assert "(user)" in cv.gun_combo.itemText(idx)


def test_add_gun_dialog_empty_source_uses_dummy(qapp, registry) -> None:
    """User feedback: don't hard-require a source. Empty source field must
    still allow Save and produce a dummy citation tagging the entry as
    user-unverified rather than silently fabricated."""
    from alpheidae.gui.user_data_dialogs import AddGunDialog

    dialog = AddGunDialog(set(registry.guns.keys()))
    dialog.id_edit.setText("ZZ_no_source_gun")
    dialog.name_edit.setText("Trust Test Gun")
    zz_idx = dialog.nation_combo.findData("ZZ")
    dialog.nation_combo.setCurrentIndex(zz_idx)
    dialog.caliber_in_spin.setValue(8.0)
    dialog.calibers_spin.setValue(50.0)
    dialog.shell_id_edit.setText("ZZ_no_source_shell")
    dialog.shell_w_lb_spin.setValue(256.0)
    # Deliberately leave source_text_edit blank
    dialog._on_save()
    gun = dialog.result_gun()
    assert gun is not None, "empty source must NOT block save"
    assert len(gun.sources) == 1
    assert "User-defined entry" in gun.sources[0].source
    assert "unverified" in gun.sources[0].source.lower()


def test_add_armor_dialog_empty_source_uses_dummy(qapp, registry) -> None:
    """Empty source on Add Armor must produce a dummy citation, not error."""
    from alpheidae.gui.user_data_dialogs import AddArmorDialog

    dialog = AddArmorDialog(set(registry.armors.keys()))
    dialog.id_edit.setText("ZZ_no_source_armor")
    dialog.name_edit.setText("Trust Test Armor")
    zz_idx = dialog.nation_combo.findData("ZZ")
    dialog.nation_combo.setCurrentIndex(zz_idx)
    homog_idx = dialog.type_combo.findData("homogeneous")
    dialog.type_combo.setCurrentIndex(homog_idx)
    dialog.bhn_spin.setValue(250.0)
    dialog.pe_spin.setValue(0.20)
    # Deliberately leave source_text_edit blank
    dialog._on_save()
    armor = dialog.result_armor()
    assert armor is not None, "empty source must NOT block save"
    assert len(armor.sources) == 1
    assert "User-defined entry" in armor.sources[0].source
    # PQF block (sourced=true) also gets the dummy
    assert armor.pqf_m79apclc is not None
    assert len(armor.pqf_m79apclc.sources) == 1
    assert "User-defined entry" in armor.pqf_m79apclc.sources[0].source


def test_add_armor_dialog_unsourced_pqf_path(qapp, registry, tmp_path) -> None:
    """An armor with is_sourced=False must require pqf_neighbors and
    pass Pydantic validation."""
    from alpheidae.gui.user_data_dialogs import AddArmorDialog

    dialog = AddArmorDialog(set(registry.armors.keys()))
    dialog.id_edit.setText("ZZ_test_unsourced")
    dialog.name_edit.setText("Test Unsourced")
    zz_idx = dialog.nation_combo.findData("ZZ")
    dialog.nation_combo.setCurrentIndex(zz_idx)
    # Switch to homogeneous (BHN single field)
    homog_idx = dialog.type_combo.findData("homogeneous")
    dialog.type_combo.setCurrentIndex(homog_idx)
    dialog.bhn_spin.setValue(250.0)
    dialog.pe_spin.setValue(0.20)

    # Toggle to unsourced — must add at least one neighbor
    dialog.pqf_sourced_check.setChecked(False)
    dialog.neighbor_id_edit.setText("US_STS_classB_WWII")
    dialog._add_neighbor()
    dialog.source_text_edit.setText("Test fixture")
    dialog._on_save()
    armor = dialog.result_armor()
    assert armor is not None
    assert armor.pqf_m79apclc is not None
    assert armor.pqf_m79apclc.is_sourced is False
    assert armor.pqf_m79apclc.pqf_neighbors is not None
    assert len(armor.pqf_m79apclc.pqf_neighbors) == 1


def test_damage_view_shows_empty_state_for_kernel_without_post_impact(
    qapp, registry,
) -> None:
    """Switching to a non-post-impact kernel (De Marre) clears the damage
    tab back to its empty pane."""
    window = MainWindow(registry)
    cv = window.calc_view
    dv = window.damage_view

    cv.armor_combo.setCurrentIndex(cv.armor_combo.findData("US_STS_ClassB_WWII"))
    cv.kernel_combo.setCurrentText("De Marre")
    cv.override_check.setChecked(True)
    cv.vstrike_manual.setValue(2000.0)
    cv.aof_manual.setValue(10.0)
    cv.calculate()

    # The damage tab should be on its empty pane.
    assert dv.stack.currentIndex() == DamageView._STACK_EMPTY
    assert "De Marre" in dv.empty_banner.text()


def test_caphd_removed_checkbox_routes_through_to_kernel(qapp, registry) -> None:
    """v1.6 cut-corner #4 sub-item: the "AP cap removed (diving shell)" checkbox
    on the Calculation tab plumbs through ShotInputs.caphd_removed to the
    FACEHARD pipeline. Default unchecked → caphd_removed=False on the inputs
    used by the kernel; toggle on → caphd_removed=True."""
    window = MainWindow(registry)
    cv = window.calc_view

    # Checkbox exists and starts unchecked.
    assert cv.caphd_removed_check.isChecked() is False

    # Drive Calculate once with the box unchecked, capture the inputs.
    cv.gun_combo.setCurrentIndex(cv.gun_combo.findData("US_16in_50_Mk7"))
    cv.armor_combo.setCurrentIndex(cv.armor_combo.findData("US_ClassA_WWII"))
    cv.kernel_combo.setCurrentText("FACEHARD")
    cv.thickness_spin.setValue(12.0)
    cv.override_check.setChecked(True)
    cv.vstrike_manual.setValue(2000.0)
    cv.aof_manual.setValue(15.0)
    cv.aof_detailed.setValue(15.0)
    cv.calculate()
    nbl_intact_text = cv.result_nbl.text()

    # Toggle the diving-shell checkbox and recalculate — for non-Type-91
    # projectiles (US AP Mk 8 has caphd=0) NBL must be identical because
    # the kernel ignores caphd_removed for caphd != 2.
    cv.caphd_removed_check.setChecked(True)
    cv.calculate()
    assert cv.result_nbl.text() == nbl_intact_text


def test_curved_plate_checkbox_routes_through_to_kernel(qapp, registry) -> None:
    """v1.6: the "Strongly curved plate" checkbox on the Calculation tab
    plumbs through ShotInputs.curved_plate → FacehardInputs.curved_plate
    without crashing. CRVFLAG semantics covered by unit tests in
    test_facehard_spike.py.
    """
    window = MainWindow(registry)
    cv = window.calc_view
    assert cv.curved_plate_check.isChecked() is False

    cv.gun_combo.setCurrentIndex(cv.gun_combo.findData("US_16in_50_Mk7"))
    cv.armor_combo.setCurrentIndex(cv.armor_combo.findData("US_ClassA_WWII"))
    cv.kernel_combo.setCurrentText("FACEHARD")
    cv.thickness_spin.setValue(12.0)
    cv.override_check.setChecked(True)
    cv.vstrike_manual.setValue(2000.0)
    cv.aof_manual.setValue(50.0)
    cv.aof_detailed.setValue(50.0)
    cv.calculate()
    flat_text = cv.result_nbl.text()

    cv.curved_plate_check.setChecked(True)
    cv.calculate()
    assert isinstance(cv.result_nbl.text(), str)
    assert flat_text


def test_armor_backing_changes_nbl(qapp, registry) -> None:
    """v1.6: enabling the ARMORBACK group with metal backing raises the
    computed NBL because TEFF goes up.
    """
    window = MainWindow(registry)
    cv = window.calc_view
    assert cv.backing_group.isChecked() is False

    cv.gun_combo.setCurrentIndex(cv.gun_combo.findData("US_16in_50_Mk7"))
    cv.armor_combo.setCurrentIndex(cv.armor_combo.findData("US_ClassA_WWII"))
    cv.kernel_combo.setCurrentText("FACEHARD")
    cv.thickness_spin.setValue(12.0)
    cv.override_check.setChecked(True)
    cv.vstrike_manual.setValue(2000.0)
    cv.aof_manual.setValue(20.0)
    cv.aof_detailed.setValue(20.0)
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
    the damage tab (BFPEN regime, EX/DF, VR, energy density)."""
    window = MainWindow(registry)
    cv = window.calc_view
    dv = window.damage_view

    cv.gun_combo.setCurrentIndex(cv.gun_combo.findData("US_16in_50_Mk7"))
    cv.armor_combo.setCurrentIndex(cv.armor_combo.findData("US_STS_ClassB_WWII"))
    cv.kernel_combo.setCurrentText("M79APCLC")
    cv.thickness_spin.setValue(8.0)
    # Drive a high-VS shot that should produce a complete penetration so
    # VR / EX populate as finite values rather than the -1 sentinel.
    cv.override_check.setChecked(True)
    cv.vstrike_manual.setValue(2400.0)
    cv.aof_manual.setValue(10.0)
    cv.aof_detailed.setValue(10.0)
    cv.calculate()

    # M79 pane is the active stack page.
    assert dv.stack.currentIndex() == DamageView._STACK_M79
    # Header: BFPEN regime label populated (not the empty dash).
    assert dv.m79_bfpen_value.text() != "—"
    # Reference velocities populated.
    assert "fps" in dv.m79_nbl_value.text()
    # VR populated as a velocity (not the em-dash sentinel) since VS > NBL.
    assert "fps" in dv.m79_vr_value.text()
    # Energy density rendered.
    assert "ft·lbs/in³" in dv.m79_energy_value.text()
