"""What the main window, the About tab and start-up DISPLAY.

Logo and window icon, the data-warning indicator and dialogs (start-up and
reload), the start-up failure dialog, and the texts of the About tab.
"""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path
from typing import ClassVar

import pytest
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QLabel, QMenu

import alpheidae
from alpheidae.data.loader import DataValidationError, LoadIssue
from alpheidae.data.packaging import user_data_root
from alpheidae.gui import app as app_module
from alpheidae.gui import main_window as main_window_module
from alpheidae.gui.about_panel import AboutPanel
from alpheidae.resources import resource_path
from tests import gui_harness as gh
from tests.gui_harness import isolated_user_data  # noqa: F401  (autouse fixture)

pytestmark = pytest.mark.gui

IOWA, MK8 = "US_16in_50_Mk7", "US_AP_Mk8"
CLASS_A = "US_ClassA_WWII"

USER_WARNINGS = (
    "guns/zz_bad.yaml: 1 validation error for Gun: caliber_in must be > 0",
    "armors/zz_twice.yaml: id 'US_ClassA_WWII' is already used by a curated armor; ignored",
)


def _labels(widget) -> str:
    """All label text of a widget tree (rich text included), for wording checks."""
    return "\n".join(label.text() for label in widget.findChildren(QLabel))


# ---------------------------------------------------------------------------
# The harness itself
# ---------------------------------------------------------------------------


def test_gui_tests_cannot_reach_the_real_user_data_directory(request) -> None:
    """The autouse fixture points the per-user data directory into tmp."""
    stand_in = request.getfixturevalue("isolated_user_data")
    root = user_data_root()
    assert Path(stand_in) in root.parents
    assert not root.exists()            # nothing is created just by asking


# ---------------------------------------------------------------------------
# Logo and icon
# ---------------------------------------------------------------------------


def test_the_logo_is_shown_on_the_about_tab() -> None:
    assert resource_path("alpheidae.png") is not None, "the logo file ships in the package"
    window = gh.main_window()
    logo = window.about_panel.logo_label
    assert logo is not None, "the About tab built its logo label"
    assert not logo.pixmap().isNull()
    assert logo.pixmap().width() > 0 and logo.pixmap().height() > 0
    assert window._tabs.indexOf(window.about_panel) >= 0


def test_the_logo_is_the_window_icon() -> None:
    icon = app_module._load_app_icon()
    assert not icon.isNull(), "the application icon loads from the package resources"
    assert not icon.pixmap(32, 32).isNull()

    application = gh.app()
    previous = application.windowIcon()
    try:
        application.setWindowIcon(icon)         # as run_gui does
        window = gh.main_window()
        assert not window.windowIcon().isNull()
        assert window.windowIcon().cacheKey() == icon.cacheKey()
    finally:
        application.setWindowIcon(previous if not previous.isNull() else QIcon())


# ---------------------------------------------------------------------------
# About tab wording
# ---------------------------------------------------------------------------


def test_the_about_tab_names_the_running_version() -> None:
    gh.app()
    assert f"Version {alpheidae.__version__}" in _labels(AboutPanel())


def test_the_about_tab_cites_its_sources_as_the_project_records_them() -> None:
    gh.app()
    text = _labels(AboutPanel())
    # Jurens's article: the journal page range (Docs/exterior_ballistics_provenance.md).
    assert "<i>Warship International</i> No. 1, 1984, pp. 49-72" in text
    assert "56-69" not in text
    # Range tables: the documents they were read from (Docs/range_table_verification.md).
    for source in ("OP 770", "OP 1188", "John Campbell", "Naval Weapons of World War Two",
                   "NavWeaps gun pages", "Docs/range_table_verification.md"):
        assert source in text, source
    # Compound angle: what the reducer computes, and what is reported beside it.
    assert ("the net obliquity is the exact angle between the shell's line of flight "
            "and the plate normal") in text
    assert "cosine-product short form" in text and "NavWeaps Forums, 2018" in text
    # Gratitude to living colleagues: nothing that speaks of them in the past.
    lowered = text.lower()
    for phrase in ("the late ", "died", "passed away", "in memory", "memorial",
                   "deceased", "posthumous"):
        assert phrase not in lowered, phrase


def test_the_about_tab_claims_only_what_is_checked() -> None:
    app = gh.app()
    assert app is not None
    text = _labels(AboutPanel())
    assert "bit-for-bit" not in text
    assert "tested against his original compiled programs" in text
    assert "FACEHD80.EXE" in text and "M79apclc.exe" in text
    # Attribution stays.
    assert "With Gratitude — Nathan Okun" in text
    assert "With Gratitude — W. J. Jurens" in text
    assert "Exterior Ballistics with MICROCOMPUTERS" in text
    # A file that does not ship with the program is said to be in the repository.
    assert "the project repository (<i>Docs/exterior_ballistics_provenance.md</i>)" in text


# ---------------------------------------------------------------------------
# What the program shows when it starts
# ---------------------------------------------------------------------------


def test_the_calculation_tab_starts_on_the_reference_case() -> None:
    """16"/50 Mk 7, AP Mk 8, Class A: the case with the BuOrd range table, so
    the first Calculate gives a result instead of a red "No result"."""
    window = gh.main_window()
    cv = window.calc_view
    assert cv.gun_combo.currentData() == IOWA
    assert cv.shell_combo.currentData() == MK8
    assert cv.armor_combo.currentData() == CLASS_A
    assert cv.kernel_combo.currentText() == "FACEHARD"

    cv.calculate()
    assert not gh.shown(cv.banner), cv.banner.text()
    assert cv.result_nbl.text().endswith(" fps")
    assert cv.result_verdict.text().startswith(("YES", "PARTIAL", "NO"))
    assert not cv.result_verdict.text().startswith("NO RESULT")


def test_without_the_reference_records_the_first_entries_are_selected() -> None:
    curated = gh.curated_registry()
    registry = dataclasses.replace(
        curated,
        guns={k: v for k, v in curated.guns.items() if k != IOWA},
        armors={k: v for k, v in curated.armors.items() if k != CLASS_A},
    )
    window = gh.main_window(registry)
    cv = window.calc_view
    assert cv.gun_combo.currentIndex() == 0 and cv.gun_combo.currentData() in registry.guns
    assert cv.shell_combo.currentIndex() == 0
    assert cv.armor_combo.currentIndex() == 0
    assert cv.armor_combo.currentData() in registry.armors


# ---------------------------------------------------------------------------
# Finding 13: user-data problems are shown — at start-up and on reload
# ---------------------------------------------------------------------------


def test_without_data_warnings_there_is_no_indicator() -> None:
    reg = dataclasses.replace(
        gh.curated_registry(), user_data_warnings=(), curated_data_warnings=())
    window = gh.main_window(reg)
    assert not gh.shown(window.user_warning_label)
    assert window.data_warnings_text() == ""


def test_user_data_problems_are_indicated_and_listed(monkeypatch) -> None:
    reg = dataclasses.replace(
        gh.curated_registry(), user_data_warnings=USER_WARNINGS, curated_data_warnings=())
    window = gh.main_window(reg)

    indicator = window.user_warning_label
    assert gh.shown(indicator)
    assert indicator.text() == "⚠ 2 user-data problems — Data ▸ Data warnings…"
    for warning in USER_WARNINGS:
        assert warning in indicator.toolTip()

    boxes = gh.capture_message_boxes(monkeypatch)
    window.show_user_data_warnings()
    (shown,) = boxes.of_kind("warning")
    for warning in USER_WARNINGS:
        assert warning in shown
    assert "not loaded, or not loaded as written" in shown

    actions = [a.text() for menu in window.menuBar().findChildren(QMenu)
               for a in menu.actions()]
    assert "Data &warnings…" in actions


def test_notes_on_the_shipped_data_are_indicated_and_listed(monkeypatch) -> None:
    note = ("range table 'us_16in_50_mk7__ap_mk8__mv2500': row 10000 yd: angle of fall "
            "5.01° is below the angle of elevation 5.05°")
    reg = dataclasses.replace(
        gh.curated_registry(), user_data_warnings=(), curated_data_warnings=(note,))
    window = gh.main_window(reg)
    assert gh.shown(window.user_warning_label)
    assert window.user_warning_label.text() == "⚠ 1 data-file note — Data ▸ Data warnings…"

    boxes = gh.capture_message_boxes(monkeypatch)
    window.show_user_data_warnings()
    (shown,) = boxes.of_kind("information")
    assert note in shown
    assert not boxes.of_kind("warning")


def test_a_data_file_note_about_the_range_table_used_is_shown_with_the_result() -> None:
    curated = gh.curated_registry()
    tables = curated.range_tables_for(IOWA, MK8, curated.shell(IOWA, MK8).new_gun_mv_fps)
    assert tables, "precondition: a range table for the 16-in Mk 8 at its new-gun MV"
    note = (f"range table {tables[0].id!r}: row 10000 yd: angle of fall is below the "
            "angle of elevation")
    other = "range table 'zz_unrelated': matches no gun"
    armor_note = f"armor {CLASS_A!r}: a note the loader attached to this armor"
    reg = dataclasses.replace(
        curated,
        curated_data_warnings=(note, other, armor_note),
        # The loader says which records each warning is about.
        warning_record_ids=(
            (note, (tables[0].id,)), (other, ("zz_unrelated",)), (armor_note, (CLASS_A,))),
    )
    window = gh.main_window(reg)
    cv = window.calc_view
    gh.select(cv.gun_combo, IOWA)
    gh.select(cv.armor_combo, CLASS_A)
    cv.range_spin.setValue(20000.0)
    cv.calculate()
    pane = gh.result_pane(cv)
    assert f"Data-file note on range table {tables[0].id}: {note}" in pane["warning"]
    assert note in pane["audit"]
    assert f"Data-file note on {IOWA} / {CLASS_A}: {armor_note}" in pane["warning"]
    assert armor_note in pane["audit"]
    assert other not in pane["warning"] and other not in pane["audit"]


def test_reload_shows_the_user_data_problems_it_found(monkeypatch) -> None:
    curated = gh.curated_registry()
    window = gh.main_window(dataclasses.replace(
        curated, user_data_warnings=(), curated_data_warnings=()))
    assert not gh.shown(window.user_warning_label)

    reloaded = dataclasses.replace(
        curated, user_data_warnings=USER_WARNINGS, curated_data_warnings=(),
        user_gun_ids=frozenset({IOWA}))
    monkeypatch.setattr(main_window_module, "load_all", lambda: reloaded)
    boxes = gh.capture_message_boxes(monkeypatch)
    window._on_reload_data()

    (shown,) = boxes.of_kind("warning")
    for warning in USER_WARNINGS:
        assert warning in shown
    assert f"{len(curated.guns)} guns" in shown
    assert not boxes.of_kind("information")
    # The indicator stays after the dialog is dismissed.
    assert gh.shown(window.user_warning_label)
    assert "2 user-data problems" in window.user_warning_label.text()
    # Every view works on the reloaded data.
    assert window.registry is reloaded
    assert window.calc_view.registry is reloaded
    assert window.chart_view.registry is reloaded
    assert window.bearing_view.registry is reloaded
    index = window.calc_view.gun_combo.findData(IOWA)
    assert window.calc_view.gun_combo.itemText(index).endswith("(user)")


def test_a_long_list_of_warnings_goes_into_the_scrolling_details(monkeypatch) -> None:
    """Fifty bad files must not produce a message box taller than the screen:
    the box says how many, and lists them behind "Show Details…"."""
    many = tuple(f"guns/zz_bad_{i:02d}.yaml: 1 validation error for Gun" for i in range(50))
    reg = dataclasses.replace(
        gh.curated_registry(), user_data_warnings=many, curated_data_warnings=())
    window = gh.main_window(reg)
    box = window._data_warnings_box()
    assert box.text().startswith("50 user-data problem(s) and 0 note(s)")
    assert "Show Details" in box.text()
    assert box.text().count("\n") < 5
    for warning in many:
        assert warning in box.detailedText()

    # A short list is shown in the box itself.
    few_window = gh.main_window(dataclasses.replace(reg, user_data_warnings=many[:2]))
    box = few_window._data_warnings_box()
    assert many[0] in box.text() and many[1] in box.text()
    assert box.detailedText() == ""


def test_a_reload_takes_results_computed_from_the_old_data_off_the_screen(
    monkeypatch,
) -> None:
    curated = gh.curated_registry()
    window = gh.main_window()
    cv, dv = window.calc_view, window.damage_view
    gh.select(cv.gun_combo, IOWA)
    gh.select(cv.armor_combo, CLASS_A)
    cv.thickness_spin.setValue(9.5)
    gh.manual_shot(cv, v_fps=1740.0, aof_deg=14.92)
    cv.calculate()
    cv._on_plot_clicked()
    cv._on_sweep_clicked()
    assert cv.result_nbl.text().endswith(" fps")
    assert window.chart_view.figure.axes and window.bearing_view.table.rowCount() > 0

    reloaded = dataclasses.replace(curated, user_gun_ids=frozenset({IOWA}))
    monkeypatch.setattr(main_window_module, "load_all", lambda: reloaded)
    gh.capture_message_boxes(monkeypatch)
    window._on_reload_data()

    reason = "the data was reloaded after this was calculated"
    # Nothing computed from the earlier data is left looking current ...
    assert cv.result_nbl.text() == "—"
    assert cv.result_verdict.text().startswith("NO RESULT — " + reason)
    assert reason in dv.empty_banner.text()
    assert window.chart_view.figure.axes == []
    assert reason in window.chart_view.title_label.text()
    assert window.bearing_view.table.rowCount() == 0
    assert reason in window.bearing_view.status_label.text()
    # ... and the inputs are all still there, so one click recomputes.
    assert cv.gun_combo.currentData() == IOWA and cv.armor_combo.currentData() == CLASS_A
    assert cv.thickness_spin.value() == 9.5 and cv.override_check.isChecked()
    cv.calculate()
    assert cv.result_nbl.text().endswith(" fps")
    assert window.bearing_view.rerun_button.isEnabled()
    window.bearing_view._on_rerun()
    assert window.bearing_view.table.rowCount() > 0


def test_a_reload_with_nothing_calculated_shows_no_alarm(monkeypatch) -> None:
    window = gh.main_window()
    monkeypatch.setattr(main_window_module, "load_all", gh.curated_registry)
    gh.capture_message_boxes(monkeypatch)
    window._on_reload_data()
    assert not gh.shown(window.calc_view.banner)
    assert window.calc_view.result_verdict.text() == "—"
    assert "Click 'Plot vs Range" in window.chart_view.title_label.text()
    assert "Click 'Sweep all bearings" in window.bearing_view.status_label.text()


def test_a_clean_reload_says_so_and_clears_the_indicator(monkeypatch) -> None:
    curated = gh.curated_registry()
    window = gh.main_window(dataclasses.replace(
        curated, user_data_warnings=USER_WARNINGS, curated_data_warnings=()))
    assert gh.shown(window.user_warning_label)

    clean = dataclasses.replace(curated, user_data_warnings=(), curated_data_warnings=())
    monkeypatch.setattr(main_window_module, "load_all", lambda: clean)
    boxes = gh.capture_message_boxes(monkeypatch)
    window._on_reload_data()
    (shown,) = boxes.of_kind("information")
    assert shown.startswith(f"Registry now has {len(curated.armors)} armors")
    assert not boxes.of_kind("warning")
    assert not gh.shown(window.user_warning_label)


def test_a_failed_reload_keeps_the_data_and_says_why(monkeypatch) -> None:
    window = gh.main_window()
    before = window.registry

    def broken():
        raise DataValidationError([LoadIssue(Path("guns/zz.yaml"), "weight must be > 0")])

    monkeypatch.setattr(main_window_module, "load_all", broken)
    boxes = gh.capture_message_boxes(monkeypatch)
    window._on_reload_data()
    (shown,) = boxes.of_kind("critical")
    assert "keeping previous registry" in shown
    assert "weight must be > 0" in shown
    assert window.registry is before
    assert window.calc_view.registry is before


# ---------------------------------------------------------------------------
# Data menu: the user-data dialogs
# ---------------------------------------------------------------------------


class _AcceptedDialog:
    """Stands in for AddGunDialog / AddArmorDialog: records how it was
    constructed and behaves as if the user had saved an entry."""

    class DialogCode:
        Accepted = 1

    made: ClassVar[list]

    def __init__(self, existing_ids, parent=None, **kwargs) -> None:
        self.existing_ids = set(existing_ids)
        self.kwargs = kwargs
        type(self).made.append(self)

    def exec(self) -> int:
        return self.DialogCode.Accepted

    def saved_path(self) -> Path:
        return Path("user_data") / "saved_entry.yaml"


def _entry(entry_id: str):
    return type("Entry", (), {"id": entry_id})()


def test_add_gun_lets_the_dialog_save_and_then_reloads(monkeypatch) -> None:
    class FakeGunDialog(_AcceptedDialog):
        made: ClassVar[list] = []

        def result_gun(self):
            return _entry("ZZ_new_gun")

    curated = gh.curated_registry()
    reloaded = dataclasses.replace(curated, user_gun_ids=frozenset({IOWA}))
    monkeypatch.setattr(main_window_module, "AddGunDialog", FakeGunDialog)
    monkeypatch.setattr(main_window_module, "load_all", lambda: reloaded)
    boxes = gh.capture_message_boxes(monkeypatch)
    window = gh.main_window()
    window._on_add_gun()

    (dialog,) = FakeGunDialog.made
    # The dialog writes the file itself, so a failed write keeps the form open.
    assert dialog.kwargs == {"persist": True}
    assert dialog.existing_ids == set(curated.guns)
    (shown,) = boxes.of_kind("information")
    assert "ZZ_new_gun" in shown and "saved_entry.yaml" in shown
    assert window.registry is reloaded
    assert window.calc_view.registry is reloaded


def test_add_armor_lets_the_dialog_save_and_then_reloads(monkeypatch) -> None:
    class FakeArmorDialog(_AcceptedDialog):
        made: ClassVar[list] = []

        def result_armor(self):
            return _entry("ZZ_new_armor")

    curated = gh.curated_registry()
    reloaded = dataclasses.replace(
        curated, user_armor_ids=frozenset({CLASS_A}), user_data_warnings=USER_WARNINGS)
    monkeypatch.setattr(main_window_module, "AddArmorDialog", FakeArmorDialog)
    monkeypatch.setattr(main_window_module, "load_all", lambda: reloaded)
    boxes = gh.capture_message_boxes(monkeypatch)
    window = gh.main_window()
    window._on_add_armor()

    (dialog,) = FakeArmorDialog.made
    assert dialog.kwargs == {"persist": True}
    assert dialog.existing_ids == set(curated.armors)
    assert "ZZ_new_armor" in boxes.of_kind("information")[0]
    # Problems the reload found are shown straight away.
    (problems,) = boxes.of_kind("warning")
    for warning in USER_WARNINGS:
        assert warning in problems
    assert window.registry is reloaded


def test_manage_user_entries_is_given_the_load_warnings(monkeypatch) -> None:
    seen: dict[str, object] = {}

    class FakeManageDialog:
        def __init__(self, parent=None, **kwargs) -> None:
            seen.update(kwargs)

        def exec(self) -> int:
            return 0

    reg = dataclasses.replace(gh.curated_registry(), user_data_warnings=USER_WARNINGS)
    monkeypatch.setattr(main_window_module, "ManageUserEntriesDialog", FakeManageDialog)
    monkeypatch.setattr(main_window_module, "load_all", lambda: reg)
    gh.capture_message_boxes(monkeypatch)
    window = gh.main_window(reg)
    window._on_manage_user_entries()
    assert seen == {"load_warnings": USER_WARNINGS}


# ---------------------------------------------------------------------------
# Start-up
# ---------------------------------------------------------------------------


def test_startup_opens_the_window_on_the_shipped_data(monkeypatch) -> None:
    gh.app()
    boxes = gh.capture_message_boxes(monkeypatch)
    window = app_module.open_main_window()      # real loader, isolated user data
    try:
        assert window is not None
        assert window.windowTitle() == "Alpheidae"
        assert window.registry.guns and window.registry.armors
        assert not window.registry.user_gun_ids  # no user data in the temp directory
        assert not boxes.of_kind("critical")
        assert f"{len(window.registry.guns)} guns" in window._registry_summary()
    finally:
        if window is not None:
            window.close()


def test_startup_lists_user_data_problems_once_the_window_is_up(monkeypatch) -> None:
    gh.app()
    reg = dataclasses.replace(
        gh.curated_registry(), user_data_warnings=USER_WARNINGS, curated_data_warnings=())
    monkeypatch.setattr(app_module, "load_all", lambda: reg)
    monkeypatch.setattr(app_module, "migrate_legacy_user_data", lambda: None)
    boxes = gh.capture_message_boxes(monkeypatch)
    window = app_module.open_main_window()
    try:
        assert window is not None
        (shown,) = boxes.of_kind("warning")
        for warning in USER_WARNINGS:
            assert warning in shown
        assert gh.shown(window.user_warning_label)
    finally:
        if window is not None:
            window.close()


def test_startup_shows_the_migration_message_in_the_status_bar(monkeypatch) -> None:
    gh.app()
    monkeypatch.setattr(app_module, "load_all", gh.curated_registry)
    monkeypatch.setattr(
        app_module, "migrate_legacy_user_data",
        lambda: "The user-data folder X cannot be used (Access is denied).")
    gh.capture_message_boxes(monkeypatch)
    window = app_module.open_main_window()
    try:
        assert window is not None
        assert window.statusBar().currentMessage() == (
            "The user-data folder X cannot be used (Access is denied).")
    finally:
        if window is not None:
            window.close()


@pytest.mark.parametrize(
    ("failure", "heading"),
    [
        (DataValidationError([LoadIssue(Path("armors/zz.yaml"), "pct_elongation is a fraction")]),
         "The data files could not be loaded"),
        (PermissionError(13, "Access is denied", "data/guns/zz.yaml"),
         "A data file could not be read"),
    ],
    ids=["validation", "unreadable"],
)
def test_startup_failure_is_shown_in_a_dialog_not_only_on_stderr(
    monkeypatch, capsys, failure, heading,
) -> None:
    gh.app()

    def broken():
        raise failure

    monkeypatch.setattr(app_module, "load_all", broken)
    monkeypatch.setattr(app_module, "migrate_legacy_user_data", lambda: None)
    boxes = gh.capture_message_boxes(monkeypatch)
    assert app_module.open_main_window() is None
    (shown,) = boxes.of_kind("critical")
    assert shown.startswith(heading)
    assert str(failure) in shown
    assert heading in capsys.readouterr().err


# ---------------------------------------------------------------------------
# The unattended self-check (`--self-check <file>`), for packaged builds
# ---------------------------------------------------------------------------


def test_the_self_check_runs_the_startup_shot_and_writes_what_it_found(tmp_path) -> None:
    gh.app()
    reg = gh.curated_registry()
    report = tmp_path / "self_check.txt"
    assert app_module.self_check(report) == 0
    text = report.read_text(encoding="utf-8")
    assert f"Alpheidae {alpheidae.__version__} self-check" in text
    assert (f"data: {len(reg.armors)} armors, {len(reg.guns)} guns, "
            f"{len(reg.range_tables)} range tables") in text
    assert "application icon: found" in text
    assert "start-up shot: US_16in_50_Mk7 / US_AP_Mk8 against US_ClassA_WWII" in text
    # FACEHD80.EXE's Navy limit for this shot (the reference case of
    # build/SMOKETEST.md step 2).
    assert "Navy limit shown: 1085 fps" in text
    # ... and the other things a first-time user does, each with a result.
    assert re.search(r"^chart against range: [1-9]\d* curves drawn$", text, re.M)
    assert "bearing sweep: 360 bearings" in text
    assert re.search(
        r"^KD estimator at 20,000 yd: 1[67]\d\d\.\d fps, angle of fall 1[45]\.\d\d deg$",
        text, re.M)
    assert text.rstrip().endswith("RESULT: OK")


def test_the_self_check_reports_a_failure_instead_of_raising(tmp_path, monkeypatch) -> None:
    gh.app()

    def broken(**_kwargs):
        raise DataValidationError(
            [LoadIssue(Path("armors/zz.yaml"), "pct_elongation is a fraction")])

    monkeypatch.setattr(app_module, "load_all", broken)
    report = tmp_path / "self_check.txt"
    assert app_module.self_check(report) == 1
    text = report.read_text(encoding="utf-8")
    assert "FAILED with DataValidationError" in text
    assert "pct_elongation is a fraction" in text
    assert text.rstrip().endswith("RESULT: FAILED (an error stopped it)")


def test_a_self_check_that_finds_no_limit_fails(tmp_path, monkeypatch) -> None:
    """A window that opens but shows no number is not a working program."""
    gh.app()
    from alpheidae.gui.calc_view import CalcView

    monkeypatch.setattr(CalcView, "calculate", lambda self: None)   # nothing is computed
    report = tmp_path / "self_check.txt"
    assert app_module.self_check(report) == 1
    text = report.read_text(encoding="utf-8")
    assert "FAILED with" not in text            # nothing raised: the window simply shows no limit
    assert "Navy limit shown:" in text
    assert "1085" not in text
    assert text.rstrip().endswith("RESULT: FAILED (calculation)")


def test_the_self_check_flag_checks_and_returns_without_running_the_event_loop(
    tmp_path, monkeypatch,
) -> None:
    application = gh.app()
    monkeypatch.setattr(
        type(application), "exec",
        lambda *_a: pytest.fail("the event loop was started"), raising=False)
    report = tmp_path / "self_check.txt"
    assert app_module.run_gui(["alpheidae", "--self-check", str(report)]) == 0
    assert report.read_text(encoding="utf-8").rstrip().endswith("RESULT: OK")


def test_the_self_check_flag_without_a_file_name_is_refused(monkeypatch) -> None:
    monkeypatch.setattr(
        app_module, "self_check", lambda _p: pytest.fail("ran without a report file"))
    assert app_module.run_gui(["alpheidae", "--self-check"]) == 2
