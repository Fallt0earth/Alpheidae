"""Top-level QMainWindow with three tabs: Calculation, Pen vs Range, About."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMainWindow, QStatusBar, QTabWidget

from navpen.data.registry import RegistryBundle
from navpen.gui.about_panel import AboutPanel
from navpen.gui.calc_view import CalcView
from navpen.gui.chart_view import ChartView
from navpen.gui.damage_view import DamageView


class MainWindow(QMainWindow):
    def __init__(self, registry: RegistryBundle):
        super().__init__()
        self.setWindowTitle("Naval Penetration Simulator (v1)")
        self.resize(1280, 820)

        self.registry = registry

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.setTabPosition(QTabWidget.TabPosition.North)

        self.calc_view = CalcView(registry)
        self.chart_view = ChartView(registry)
        self.damage_view = DamageView()
        self.about_panel = AboutPanel()

        # The chart consumes the same inputs the user assembled on the calc tab,
        # so the chart view subscribes to the calc view's "Plot vs range" button.
        self.calc_view.plot_requested.connect(self._handle_plot_request)

        # The damage tab subscribes to the calc view's FACEHARD signals.
        self.calc_view.damage_computed.connect(self.damage_view.update_damage)
        self.calc_view.damage_unavailable.connect(self.damage_view.show_empty_state)

        tabs.addTab(self.calc_view, "Calculation")
        tabs.addTab(self.chart_view, "Pen vs Range")
        tabs.addTab(self.damage_view, "Damage State")
        tabs.addTab(self.about_panel, "About")
        self._tabs = tabs
        self.setCentralWidget(tabs)

        bar = QStatusBar()
        bar.showMessage(
            f"{len(registry.armors)} armors  •  "
            f"{len(registry.guns)} guns  •  "
            f"{len(registry.range_tables)} range tables loaded",
            10000,
        )
        self.setStatusBar(bar)

    def _handle_plot_request(self, gun_id: str, shell_id: str,
                              armor_id: str, plate_thickness_in: float,
                              kernel_name: str) -> None:
        """User clicked 'Plot vs Range' — switch to chart tab and refresh it."""
        self.chart_view.plot(
            gun_id=gun_id, shell_id=shell_id,
            armor_id=armor_id, plate_thickness_in=plate_thickness_in,
            kernel_name=kernel_name,
        )
        self._tabs.setCurrentWidget(self.chart_view)
