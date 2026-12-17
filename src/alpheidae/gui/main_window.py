"""Top-level QMainWindow with five tabs: Calculation, Pen vs Range,
Bearing Sweep, Damage, About."""

from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QLabel,
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QTabWidget,
)

from alpheidae.data.loader import load_all
from alpheidae.data.registry import RegistryBundle
from alpheidae.gui.about_panel import AboutPanel
from alpheidae.gui.bearing_view import BearingSweepView
from alpheidae.gui.calc_view import CalcView
from alpheidae.gui.chart_view import ChartView
from alpheidae.gui.damage_view import DamageView
from alpheidae.gui.manage_user_entries_dialog import ManageUserEntriesDialog
from alpheidae.gui.user_data_dialogs import AddArmorDialog, AddGunDialog
from alpheidae.gui.view_common import STATUS_NOTE_STYLE, STATUS_PROBLEM_STYLE

# A list of data warnings up to this size is shown in the message box itself;
# a longer one goes into the box's scrolling details.
_INLINE_WARNING_LINES = 14
_INLINE_WARNING_CHARS = 1800

_RELOADED = (
    "the data was reloaded after this was calculated — calculate again to see "
    "the result for the data as it is now"
)


class MainWindow(QMainWindow):
    def __init__(self, registry: RegistryBundle):
        super().__init__()
        self.setWindowTitle("Alpheidae")
        self.resize(1280, 820)

        self.registry = registry

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.setTabPosition(QTabWidget.TabPosition.North)

        self.calc_view = CalcView(registry)
        self.chart_view = ChartView(registry)
        self.bearing_view = BearingSweepView(registry)
        self.damage_view = DamageView()
        self.about_panel = AboutPanel()

        # The chart consumes the same inputs the user assembled on the calc tab,
        # so the chart view subscribes to the calc view's "Plot vs range" button.
        self.calc_view.plot_requested.connect(self._handle_plot_request)

        # The bearing-sweep tab subscribes to the calc view's "Sweep all bearings"
        # button (v1.6 historian-feedback wind-rose chart).
        self.calc_view.bearing_sweep_requested.connect(self._handle_bearing_sweep_request)

        # The damage tab subscribes to the calc view's post-impact signals:
        # FACEHARD (limits table + damage outputs), M79APCLC (its printed
        # post-impact numbers), or the reason there is nothing to show.
        self.calc_view.damage_computed.connect(self.damage_view.update_facehard)
        self.calc_view.m79_post_impact_computed.connect(self.damage_view.update_m79)
        self.calc_view.damage_unavailable.connect(self.damage_view.show_empty_state)

        tabs.addTab(self.calc_view, "Calculation")
        tabs.addTab(self.chart_view, "Pen vs Range")
        tabs.addTab(self.bearing_view, "Bearing Sweep")
        tabs.addTab(self.damage_view, "Damage State")
        tabs.addTab(self.about_panel, "About")
        self._tabs = tabs
        self.setCentralWidget(tabs)

        # Data menu — Item 10b/10c entry point for user-defined entries.
        self._build_menus()

        bar = QStatusBar()
        self.setStatusBar(bar)
        # Stays visible for as long as there are user-data problems; the
        # transient message next to it disappears after a few seconds.
        self.user_warning_label = QLabel("")
        self.user_warning_label.setStyleSheet(STATUS_PROBLEM_STYLE)
        bar.addPermanentWidget(self.user_warning_label)
        self._show_registry_status()

    # ------------------------------------------------------------------ status

    def _registry_summary(self) -> str:
        registry = self.registry
        msg = (
            f"{len(registry.armors)} armors  •  "
            f"{len(registry.guns)} guns  •  "
            f"{len(registry.range_tables)} range tables loaded"
        )
        n_user = (
            len(registry.user_armor_ids)
            + len(registry.user_gun_ids)
            + len(registry.user_range_table_ids)
        )
        if n_user:
            msg += f"  •  {n_user} user entries"
        return msg

    def _show_registry_status(self) -> None:
        """Counts as a transient status message; data problems as a permanent
        indicator whose tooltip (and Data ▸ Data warnings…) gives every
        message in full."""
        self.statusBar().showMessage(self._registry_summary(), 10000)
        n_user = len(self.registry.user_data_warnings)
        n_curated = len(self.registry.curated_data_warnings)
        parts: list[str] = []
        if n_user:
            parts.append(f"{n_user} user-data problem{'s' if n_user != 1 else ''}")
        if n_curated:
            parts.append(f"{n_curated} data-file note{'s' if n_curated != 1 else ''}")
        if parts:
            self.user_warning_label.setText(
                "⚠ " + ", ".join(parts) + " — Data ▸ Data warnings…")
            self.user_warning_label.setToolTip(self.data_warnings_text())
        else:
            self.user_warning_label.setText("")
            self.user_warning_label.setToolTip("")
        # User files that failed to load are the user's to fix: red. Notes on
        # the shipped data are information: amber.
        self.user_warning_label.setStyleSheet(
            STATUS_PROBLEM_STYLE if n_user else STATUS_NOTE_STYLE)
        self.user_warning_label.setVisible(bool(parts))

    def user_data_warnings_text(self) -> str:
        """Every problem met while loading the user-data directory, one per
        line; empty when there was none."""
        return "\n".join(f"• {w}" for w in self.registry.user_data_warnings)

    def curated_data_warnings_text(self) -> str:
        """Every non-fatal finding about the data shipped with the program,
        one per line; empty when there was none."""
        return "\n".join(f"• {w}" for w in self.registry.curated_data_warnings)

    def data_warnings_text(self) -> str:
        """User-data problems, then notes on the shipped data, with headings;
        empty when there is neither."""
        blocks: list[str] = []
        user = self.user_data_warnings_text()
        if user:
            blocks.append(
                "User-data files that were not loaded, or not loaded as "
                "written. The entries they describe are missing from the lists "
                "until the files are corrected (Data ▸ Manage User Entries…, "
                "then Data ▸ Reload Data):\n\n" + user
            )
        curated = self.curated_data_warnings_text()
        if curated:
            blocks.append(
                "Notes on the data files shipped with the program (the files "
                "loaded; these are things a reader of the numbers should "
                "know):\n\n" + curated
            )
        return "\n\n".join(blocks)

    def _data_warnings_box(self, title: str = "Data warnings", lead: str = "") -> QMessageBox:
        """The message box that lists the data warnings (or says there are
        none), not yet shown. A short list is the box's text; a long one goes
        into its scrolling "Show Details…" part, so that the box never grows
        past the screen. `lead` is put in front of the text."""
        text = self.data_warnings_text()
        n_user = len(self.registry.user_data_warnings)
        n_curated = len(self.registry.curated_data_warnings)
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setIcon(
            QMessageBox.Icon.Warning if n_user else QMessageBox.Icon.Information)
        prefix = lead + "\n\n" if lead else ""
        if not text:
            box.setText(
                prefix + "No problems were found in the data files or the "
                "user-data directory.")
        elif text.count("\n") <= _INLINE_WARNING_LINES and len(text) <= _INLINE_WARNING_CHARS:
            box.setText(prefix + text)
        else:
            box.setText(
                prefix + f"{n_user} user-data problem(s) and {n_curated} note(s) on "
                "the shipped data files. \"Show Details…\" lists them all.")
            box.setDetailedText(text)
        return box

    def show_user_data_warnings(self) -> None:
        """Dialog listing the data warnings (or saying there are none)."""
        self._data_warnings_box().exec()

    # ------------------------------------------------------------------- menus

    def _build_menus(self) -> None:
        bar = self.menuBar()
        data_menu = bar.addMenu("&Data")

        add_gun_action = QAction("Add &Gun…", self)
        add_gun_action.triggered.connect(self._on_add_gun)
        data_menu.addAction(add_gun_action)

        add_armor_action = QAction("Add &Armor…", self)
        add_armor_action.triggered.connect(self._on_add_armor)
        data_menu.addAction(add_armor_action)

        manage_action = QAction("&Manage User Entries…", self)
        manage_action.triggered.connect(self._on_manage_user_entries)
        data_menu.addAction(manage_action)

        data_menu.addSeparator()

        reload_action = QAction("&Reload Data", self)
        reload_action.setShortcut("F5")
        reload_action.triggered.connect(self._on_reload_data)
        data_menu.addAction(reload_action)

        warnings_action = QAction("Data &warnings…", self)
        warnings_action.triggered.connect(self.show_user_data_warnings)
        data_menu.addAction(warnings_action)

    def _on_add_gun(self) -> None:
        # persist=True: the dialog writes the entry itself when Save is
        # clicked and, if the write fails, stays open with everything typed
        # so far. An accepted dialog therefore means the file is on disk.
        dialog = AddGunDialog(set(self.registry.guns.keys()), self, persist=True)
        if dialog.exec() != AddGunDialog.DialogCode.Accepted:
            return
        gun = dialog.result_gun()
        if gun is None:
            return
        QMessageBox.information(
            self, "Gun saved",
            f"Saved {gun.id!r} to:\n{dialog.saved_path()}\n\nReloading registry…",
        )
        self._reload_registry(report_warnings=True)

    def _on_add_armor(self) -> None:
        dialog = AddArmorDialog(set(self.registry.armors.keys()), self, persist=True)
        if dialog.exec() != AddArmorDialog.DialogCode.Accepted:
            return
        armor = dialog.result_armor()
        if armor is None:
            return
        QMessageBox.information(
            self, "Armor saved",
            f"Saved {armor.id!r} to:\n{dialog.saved_path()}\n\nReloading registry…",
        )
        self._reload_registry(report_warnings=True)

    def _on_manage_user_entries(self) -> None:
        # The dialog shows, next to each file, why the loader did not take it.
        dialog = ManageUserEntriesDialog(
            self, load_warnings=self.registry.user_data_warnings)
        dialog.exec()
        # Refresh registry in case entries were deleted while open. (Open in
        # editor edits don't auto-reload — historian uses F5 after save.)
        self._reload_registry(report_warnings=True)

    def _on_reload_data(self) -> None:
        if not self._reload_registry():
            return
        text = (
            f"Registry now has {len(self.registry.armors)} armors, "
            f"{len(self.registry.guns)} guns, "
            f"{len(self.registry.range_tables)} range tables."
        )
        if self.registry.user_data_warnings:
            self._data_warnings_box(
                "Data reloaded — with user-data problems", lead=text).exec()
        else:
            QMessageBox.information(self, "Data reloaded", text)

    def _reload_registry(self, *, report_warnings: bool = False) -> bool:
        """Reload registry and refresh all views' dropdowns / state.

        On a load failure keep the current registry and surface the error
        rather than crash. Returns True when the registry was replaced.
        `report_warnings` shows the user-data problems dialog if the reload
        found any (the status-bar indicator is updated either way).
        """
        try:
            new_registry = load_all()
        except Exception as e:
            QMessageBox.critical(
                self, "Reload failed",
                f"Data reload failed; keeping previous registry.\n\n{e}",
            )
            return False
        self.registry = new_registry
        # Rebuild each view in place. (Cheap — same load takes < 100ms.)
        self.calc_view.replace_registry(new_registry)
        self.chart_view.registry = new_registry
        self.bearing_view.registry = new_registry
        # Whatever is on screen was computed from the data as it was before:
        # it is taken down rather than left looking current. The inputs stay.
        self.calc_view.invalidate_results(_RELOADED)
        self.chart_view.invalidate(_RELOADED)
        self.bearing_view.invalidate(_RELOADED)
        self._show_registry_status()
        if report_warnings and new_registry.user_data_warnings:
            self.show_user_data_warnings()
        return True

    def _handle_plot_request(self, request) -> None:  # PlotRequest
        """User clicked 'Plot vs Range' — switch to chart tab and refresh it."""
        self.chart_view.plot(request)
        self._tabs.setCurrentWidget(self.chart_view)

    def _handle_bearing_sweep_request(self, request) -> None:
        """User clicked 'Sweep all bearings' — switch to bearing tab and run it."""
        self.bearing_view.run_sweep(request)
        self._tabs.setCurrentWidget(self.bearing_view)
