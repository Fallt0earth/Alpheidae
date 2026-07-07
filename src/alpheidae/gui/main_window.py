"""Top-level QMainWindow with five tabs: Calculation, Pen vs Range,
Bearing Sweep, Damage, About."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QTabWidget,
)

from alpheidae.data.loader import load_all
from alpheidae.data.registry import RegistryBundle
from alpheidae.data.user_data_io import save_user_armor, save_user_gun
from alpheidae.gui.about_panel import AboutPanel
from alpheidae.gui.bearing_view import BearingSweepView
from alpheidae.gui.calc_view import CalcView
from alpheidae.gui.chart_view import ChartView
from alpheidae.gui.damage_view import DamageView
from alpheidae.gui.manage_user_entries_dialog import ManageUserEntriesDialog
from alpheidae.gui.user_data_dialogs import AddArmorDialog, AddGunDialog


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

        # The damage tab subscribes to the calc view's post-impact signals.
        # Two kernels populate it: FACEHARD (full damage state machine) and
        # M79APCLC (post-impact analytics — v1.6 Item 7 follow-on).
        self.calc_view.damage_computed.connect(self.damage_view.update_damage)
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
        if registry.user_data_warnings:
            msg += f"  •  ⚠ {len(registry.user_data_warnings)} user-data warnings"
        bar.showMessage(msg, 10000)
        self.setStatusBar(bar)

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

    def _on_add_gun(self) -> None:
        existing = set(self.registry.guns.keys())
        dialog = AddGunDialog(existing, self)
        if dialog.exec() != AddGunDialog.DialogCode.Accepted:
            return
        gun = dialog.result_gun()
        if gun is None:
            return
        try:
            path = save_user_gun(gun)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(
                self, "Save failed",
                f"Could not save gun {gun.id!r}:\n{e}",
            )
            return
        QMessageBox.information(
            self, "Gun saved",
            f"Saved {gun.id!r} to:\n{path}\n\nReloading registry…",
        )
        self._reload_registry()

    def _on_add_armor(self) -> None:
        existing = set(self.registry.armors.keys())
        dialog = AddArmorDialog(existing, self)
        if dialog.exec() != AddArmorDialog.DialogCode.Accepted:
            return
        armor = dialog.result_armor()
        if armor is None:
            return
        try:
            path = save_user_armor(armor)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(
                self, "Save failed",
                f"Could not save armor {armor.id!r}:\n{e}",
            )
            return
        QMessageBox.information(
            self, "Armor saved",
            f"Saved {armor.id!r} to:\n{path}\n\nReloading registry…",
        )
        self._reload_registry()

    def _on_manage_user_entries(self) -> None:
        dialog = ManageUserEntriesDialog(self)
        dialog.exec()
        # Refresh registry in case entries were deleted while open. (Open in
        # editor edits don't auto-reload — historian uses F5 after save.)
        self._reload_registry()

    def _on_reload_data(self) -> None:
        self._reload_registry()
        QMessageBox.information(
            self, "Data reloaded",
            f"Registry now has {len(self.registry.armors)} armors, "
            f"{len(self.registry.guns)} guns.",
        )

    def _reload_registry(self) -> None:
        """Reload registry and refresh all views' dropdowns / state.

        On data validation failure (curated-side, never user-side), keep the
        current registry and surface the error rather than crash.
        """
        try:
            new_registry = load_all()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(
                self, "Reload failed",
                f"Data reload failed; keeping previous registry.\n\n{e}",
            )
            return
        self.registry = new_registry
        # Rebuild each view in place. (Cheap — same load takes < 100ms.)
        self.calc_view.replace_registry(new_registry)
        self.chart_view.registry = new_registry
        self.bearing_view.registry = new_registry

    def _handle_plot_request(self, gun_id: str, shell_id: str,
                              armor_id: str, plate_thickness_in: float,
                              kernel_name: str,
                              mv_fps: float | None,
                              use_kd_estimator: bool,
                              angle_inputs) -> None:
        """User clicked 'Plot vs Range' — switch to chart tab and refresh it."""
        self.chart_view.plot(
            gun_id=gun_id, shell_id=shell_id,
            armor_id=armor_id, plate_thickness_in=plate_thickness_in,
            kernel_name=kernel_name,
            mv_fps=mv_fps,
            use_kd_estimator=use_kd_estimator,
            angle_inputs=angle_inputs,
        )
        self._tabs.setCurrentWidget(self.chart_view)

    def _handle_bearing_sweep_request(self, request) -> None:
        """User clicked 'Sweep all bearings' — switch to bearing tab and run it."""
        self.bearing_view.run_sweep(request)
        self._tabs.setCurrentWidget(self.bearing_view)
