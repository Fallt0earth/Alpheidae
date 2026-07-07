"""Bearing Sweep tab — historian-feedback v1.6 wind-rose pen-vs-bearing chart.

Sweeps the chosen kernel across all relative bearings 0..360° at the
selected resolution and renders both:
  - A QTableWidget (top half): one row per bearing, with all inputs and
    outputs visible as the audit-trail companion to the chart.
  - A matplotlib polar chart (bottom half): NBL trace and V_strike
    threshold ring vs bearing, with a top-down ship outline at the
    polar origin. Points are colored green where V_strike < NBL (safe)
    and red where V_strike ≥ NBL (penetrates).

CSV export dumps the same columns as the table, prefixed with a header
block carrying scenario inputs (gun, shell, armor, V_strike, AoF,
plate thickness, kernel, resolution).

Triggered from the Calculation tab via `bearing_sweep_requested`.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from matplotlib.patches import Ellipse
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from alpheidae.calc.bearing_sweep import BearingSweepRow, sweep_full_circle
from alpheidae.calc.de_marre import DeMarreKernel
from alpheidae.calc.facehard.kernel import FacehardKernel
from alpheidae.calc.kernels import PenetrationKernel, ShotInputs
from alpheidae.calc.krupp_allpurpose import KruppAllPurposeKernel
from alpheidae.calc.m79apclc import M79APCLCKernel
from alpheidae.calc.result import Result
from alpheidae.calc.usn_empirical import UsnEmpiricalKernel
from alpheidae.data.models import Armor, Gun, Shell
from alpheidae.data.registry import RegistryBundle
from alpheidae.geometry.compound_angle import DetailedAngleInputs


@dataclass(frozen=True, slots=True)
class BearingSweepRequest:
    """Bundle of inputs for a bearing sweep, emitted by the Calculation tab.

    `range_yd` is None when V_strike came from a manual override rather than
    a range-table lookup; the input-summary legend on the chart elides the
    range row in that case.
    """

    gun_id: str
    shell_id: str
    armor_id: str
    plate_thickness_in: float
    kernel_name: str
    striking_velocity_fps: float
    base_angle_inputs: DetailedAngleInputs
    range_yd: float | None = None


_RESOLUTION_OPTIONS: list[tuple[str, float]] = [
    ("1.0° (360 bearings)", 1.0),
    ("0.5° (720 bearings)", 0.5),
    ("2.0° (180 bearings)", 2.0),
    ("5.0° (72 bearings)",  5.0),
]


_TABLE_COLUMNS: list[str] = [
    "Bearing (°)",
    "Target angle (°)",
    "θ_v (°)",
    "θ_h (°)",
    "θ_net (°)",
    "V_strike (fps)",
    "NBL (fps)",
    "HBL (fps)",
    "% NBL",
    "% HBL",
    "Pens NBL",
    "Pens HBL",
    "Note",
]


class BearingSweepView(QWidget):
    def __init__(self, registry: RegistryBundle):
        super().__init__()
        self.registry = registry
        self._last_request: BearingSweepRequest | None = None
        self._last_rows: list[BearingSweepRow] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        # --- Toolbar -----------------------------------------------------
        toolbar = QHBoxLayout()

        toolbar.addWidget(QLabel("Resolution:"))
        self.resolution_combo = QComboBox()
        for label, _step in _RESOLUTION_OPTIONS:
            self.resolution_combo.addItem(label)
        self.resolution_combo.setCurrentIndex(0)
        toolbar.addWidget(self.resolution_combo)

        self.rerun_button = QPushButton("Re-run sweep")
        self.rerun_button.clicked.connect(self._on_rerun)
        self.rerun_button.setEnabled(False)
        toolbar.addWidget(self.rerun_button)

        self.export_button = QPushButton("Export CSV…")
        self.export_button.clicked.connect(self._on_export_csv)
        self.export_button.setEnabled(False)
        toolbar.addWidget(self.export_button)

        toolbar.addStretch()
        layout.addLayout(toolbar)

        # --- Status label -----------------------------------------------
        self.status_label = QLabel(
            "Click 'Sweep all bearings →' on the Calculation tab to run a sweep."
        )
        layout.addWidget(self.status_label)

        # --- Splitter: table on top, chart on bottom --------------------
        splitter = QSplitter(Qt.Orientation.Vertical)

        self.table = QTableWidget()
        self.table.setColumnCount(len(_TABLE_COLUMNS))
        self.table.setHorizontalHeaderLabels(_TABLE_COLUMNS)
        self.table.setSortingEnabled(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        splitter.addWidget(self.table)

        chart_container = QWidget()
        chart_layout = QVBoxLayout(chart_container)
        chart_layout.setContentsMargins(0, 0, 0, 0)
        self.figure = Figure(figsize=(8, 8), tight_layout=True)
        self.canvas = FigureCanvasQTAgg(self.figure)
        chart_layout.addWidget(NavigationToolbar2QT(self.canvas, self))
        chart_layout.addWidget(self.canvas, stretch=1)
        splitter.addWidget(chart_container)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter, stretch=1)

    # ------------------------------------------------------------------ Public API

    def run_sweep(self, request: BearingSweepRequest) -> None:
        """Run a bearing sweep with the given request and render results."""
        self._last_request = request
        self._run_with_current_resolution()

    # ------------------------------------------------------------------ Internals

    def _on_rerun(self) -> None:
        if self._last_request is None:
            return
        self._run_with_current_resolution()

    def _run_with_current_resolution(self) -> None:
        if self._last_request is None:
            return
        request = self._last_request
        step_deg = _RESOLUTION_OPTIONS[self.resolution_combo.currentIndex()][1]

        gun = self.registry.guns.get(request.gun_id)
        armor = self.registry.armors.get(request.armor_id)
        if gun is None or armor is None:
            self.status_label.setText(
                f"Registry no longer has {request.gun_id!r} or {request.armor_id!r}; "
                f"sweep aborted."
            )
            return
        shell = next((s for s in gun.shells if s.id == request.shell_id), None)
        if shell is None:
            self.status_label.setText(
                f"Gun {request.gun_id!r} no longer has shell {request.shell_id!r}."
            )
            return

        try:
            kernel = self._build_kernel(request.kernel_name, armor, shell)
        except ValueError as e:
            self.status_label.setText(f"Kernel build failed: {e}")
            return

        base_inputs = ShotInputs(
            projectile_diameter_in=gun.caliber_in,
            projectile_weight_lb=shell.weight_lb,
            projectile_body_weight_lb=shell.body_weight_lb,
            striking_velocity_fps=request.striking_velocity_fps,
            obliquity_deg=0.0,  # overwritten per bearing by the sweep engine
            plate_thickness_in=request.plate_thickness_in,
            armor=armor,
            shell=shell,
        )

        rows = sweep_full_circle(
            kernel,
            base_inputs,
            request.base_angle_inputs,
            step_deg=step_deg,
        )
        self._last_rows = rows

        self._populate_table(rows)
        self._render_chart(rows, request, gun, shell, armor, step_deg)

        n_refused = sum(1 for r in rows if r.result is None)
        n_pen = sum(
            1 for r in rows
            if isinstance(r.result, Result) and r.result.penetrates_nbl
        )
        self.status_label.setText(
            f"{gun.name} / {request.shell_id} vs {request.armor_id} "
            f"({request.plate_thickness_in:.1f}\")  •  "
            f"V_strike = {request.striking_velocity_fps:.0f} fps  •  "
            f"AoF = {request.base_angle_inputs.angle_of_fall_deg:.2f}°  •  "
            f"kernel = {request.kernel_name}  •  step = {step_deg}°  •  "
            f"{len(rows)} bearings  ({n_pen} penetrate NBL, {n_refused} refused)"
        )
        self.rerun_button.setEnabled(True)
        self.export_button.setEnabled(True)

    def _build_kernel(
        self, name: str, armor: Armor, shell: Shell
    ) -> PenetrationKernel:
        if name == "FACEHARD":
            return FacehardKernel(
                nation_index=shell.fh80_nation_index,
                projectile_index=shell.fh80_projectile_index,
                armor_index=armor.fh80_armor_index,
            )
        if name == "M79APCLC":
            return M79APCLCKernel()
        if name == "De Marre":
            return DeMarreKernel()
        if name == "Krupp All-Purpose":
            return KruppAllPurposeKernel()
        if name == "USN Empirical":
            return UsnEmpiricalKernel()
        raise ValueError(f"Unknown kernel: {name!r}")

    # -------- Table rendering ---------------------------------------------

    def _populate_table(self, rows: list[BearingSweepRow]) -> None:
        self.table.setRowCount(len(rows))
        for r_idx, row in enumerate(rows):
            br = row.obliquity_breakdown
            v_strike = row.inputs.striking_velocity_fps
            cells: list[str]
            if row.result is None:
                cells = [
                    f"{row.bearing_deg:.1f}",
                    f"{row.target_angle_deg:.1f}",
                    self._fmt(br.theta_v_deg),
                    self._fmt(br.theta_h_deg),
                    f"{br.theta_net_deg:.2f}",
                    f"{v_strike:.0f}",
                    "—", "—", "—", "—", "—", "—",
                    row.refusal_reason or "refused",
                ]
            elif isinstance(row.result, Result):
                nbl = row.result.naval_limit_fps
                hbl = row.result.holing_limit_fps
                cells = [
                    f"{row.bearing_deg:.1f}",
                    f"{row.target_angle_deg:.1f}",
                    self._fmt(br.theta_v_deg),
                    self._fmt(br.theta_h_deg),
                    f"{br.theta_net_deg:.2f}",
                    f"{v_strike:.0f}",
                    f"{nbl:.0f}",
                    f"{hbl:.0f}",
                    f"{row.result.pct_nbl_of_strike:.1f}",
                    f"{row.result.pct_hbl_of_strike:.1f}",
                    "Y" if row.result.penetrates_nbl else "N",
                    "Y" if row.result.penetrates_hbl else "N",
                    "",
                ]
            else:  # BoundedResult — show bounds, no central
                br_res = row.result
                nbl_band = (
                    f"{br_res.nbl_low_fps:.0f}–{br_res.nbl_high_fps:.0f}"
                    if math.isfinite(br_res.nbl_low_fps) else "—"
                )
                hbl_band = (
                    f"{br_res.hbl_low_fps:.0f}–{br_res.hbl_high_fps:.0f}"
                    if math.isfinite(br_res.hbl_low_fps) else "—"
                )
                cells = [
                    f"{row.bearing_deg:.1f}",
                    f"{row.target_angle_deg:.1f}",
                    self._fmt(br.theta_v_deg),
                    self._fmt(br.theta_h_deg),
                    f"{br.theta_net_deg:.2f}",
                    f"{v_strike:.0f}",
                    nbl_band,
                    hbl_band,
                    "—", "—", "—", "—",
                    br_res.reason or "bounded (unsourced PQF)",
                ]
            for c_idx, txt in enumerate(cells):
                item = QTableWidgetItem(txt)
                self.table.setItem(r_idx, c_idx, item)
        self.table.resizeColumnsToContents()

    @staticmethod
    def _fmt(v: float) -> str:
        if v is None or (isinstance(v, float) and (math.isnan(v) or not math.isfinite(v))):
            return "—"
        return f"{v:.2f}"

    # -------- Polar chart -------------------------------------------------

    def _render_chart(
        self,
        rows: list[BearingSweepRow],
        request: BearingSweepRequest,
        gun: Gun,
        shell: Shell,
        armor: Armor,
        step_deg: float,
    ) -> None:
        self.figure.clear()
        ax = self.figure.add_subplot(111, projection="polar")
        ax.set_theta_zero_location("N")  # bearing 0° at top (bow)
        ax.set_theta_direction(-1)        # clockwise (nautical convention)

        bearings_rad = np.radians([row.bearing_deg for row in rows])
        nbls = np.array([
            row.result.naval_limit_fps if isinstance(row.result, Result) else np.nan
            for row in rows
        ])
        v_strike = request.striking_velocity_fps

        # Close the curve so the polar trace wraps back to bearing 0° cleanly.
        bearings_closed = np.append(bearings_rad, bearings_rad[0])
        nbls_closed = np.append(nbls, nbls[0])

        # NBL trace
        ax.plot(bearings_closed, nbls_closed, color="#1f4e79", linewidth=2.0,
                label="NBL", zorder=3)

        # V_strike threshold ring
        ax.plot(bearings_closed,
                np.full_like(bearings_closed, v_strike, dtype=float),
                color="#c0392b", linewidth=1.4, linestyle="--",
                label=f"V_strike = {v_strike:.0f} fps", zorder=2)

        # Color points by safe (V_strike < NBL) vs penetrates (V_strike ≥ NBL)
        safe_mask = nbls > v_strike
        pen_mask = (~safe_mask) & np.isfinite(nbls)
        if np.any(safe_mask):
            ax.scatter(bearings_rad[safe_mask], nbls[safe_mask],
                       color="#2e7d32", s=8, zorder=4, label="safe")
        if np.any(pen_mask):
            ax.scatter(bearings_rad[pen_mask], nbls[pen_mask],
                       color="#c62828", s=14, zorder=5, marker="x",
                       label="penetrates")

        # Set y-axis (radial) limits with a small headroom for the ship outline.
        finite_nbls = nbls[np.isfinite(nbls)]
        if finite_nbls.size:
            r_max = float(max(finite_nbls.max(), v_strike) * 1.05)
            ax.set_ylim(0, r_max)
        else:
            ax.set_ylim(0, max(v_strike * 1.2, 1000.0))

        # Ship outline overlay at the polar origin (axes-fraction).
        # A simple cigar shape oriented bow-up, ~10% of axis width.
        self._draw_ship_outline(ax)

        ax.set_title(
            f"{gun.name} / {request.shell_id} vs {armor.id} "
            f"({request.plate_thickness_in:.1f}\")  •  step={step_deg}°",
            pad=20,
        )
        ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.0))
        ax.grid(True, alpha=0.4)

        # Annotate cardinal bearings (N=bow, E=starboard broadside, S=stern, W=port broadside)
        ax.set_xticks(np.radians([0, 45, 90, 135, 180, 225, 270, 315]))
        ax.set_xticklabels(["BOW", "45°", "STBD", "135°", "STERN",
                             "225°", "PORT", "315°"])

        # Second legend (historian-feedback): short-form input summary in the
        # lower-left corner. Complements the title and the trace legend by
        # showing the scenario inputs at a glance.
        self._draw_input_summary(request, gun, shell, armor)

        self.canvas.draw_idle()

    def _draw_input_summary(
        self,
        request: "BearingSweepRequest",
        gun: Gun,
        shell: Shell,
        armor: Armor,
    ) -> None:
        """Render a short-form input summary legend in the lower-left corner.

        Captured from `Docs/historian_feedback.md`: the historian wants a
        second legend with a quick reference for what's being shown.
        Fields: gun/shell, range, AoF, plate thickness, armor type.
        """
        # Format armor type (face_hardened → "FH", homogeneous → "homog.")
        armor_type_short = {
            "face_hardened": "FH",
            "homogeneous": "homog.",
        }.get(armor.type.value, armor.type.value)

        ai = request.base_angle_inputs
        rows: list[str] = [
            f"Gun:       {gun.name}",
            f"Shell:     {shell.id}  ({shell.weight_lb:.0f} lb)",
        ]
        if request.range_yd is not None:
            rows.append(f"Range:     {request.range_yd:,.0f} yd")
        else:
            rows.append("Range:     (manual override)")
        rows.append(f"AoF:       {ai.angle_of_fall_deg:.2f}°")
        rows.append(
            f"Plate:     {request.plate_thickness_in:.1f}\"  "
            f"{armor.id} ({armor_type_short})"
        )
        rows.append(f"V_strike:  {request.striking_velocity_fps:.0f} fps")
        rows.append(f"Kernel:    {request.kernel_name}")

        # Underlined title row
        body = "Inputs\n" + "─" * 28 + "\n" + "\n".join(rows)

        self.figure.text(
            0.01, 0.01, body,
            fontsize=8,
            family="monospace",
            verticalalignment="bottom",
            horizontalalignment="left",
            bbox=dict(
                boxstyle="round,pad=0.5",
                facecolor="#f5f5f5",
                edgecolor="#888888",
                alpha=0.9,
            ),
        )

    @staticmethod
    def _draw_ship_outline(ax) -> None:
        """Sketch a top-down ship at the polar origin in axes-fraction coords.

        Bow at 12 o'clock (matches set_theta_zero_location('N')), stern at 6,
        starboard at 3, port at 9. Drawn as a thin grey ellipse so it doesn't
        compete with the data trace.
        """
        # axes fraction: (0.5, 0.5) is the center; ellipse spans ±5% width,
        # ±10% height (roughly L/B ≈ 8 for a battleship-shaped silhouette)
        ship = Ellipse(
            xy=(0.5, 0.5), width=0.08, height=0.18,
            transform=ax.transAxes,
            facecolor="#cccccc", edgecolor="#666666", linewidth=1.0,
            alpha=0.7, zorder=1,
        )
        ax.add_patch(ship)

    # -------- CSV export --------------------------------------------------

    def _on_export_csv(self) -> None:
        if not self._last_rows or self._last_request is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export bearing sweep to CSV", "bearing_sweep.csv",
            "CSV files (*.csv);;All files (*)",
        )
        if not path:
            return
        try:
            self._write_csv(Path(path))
        except OSError as e:
            QMessageBox.critical(self, "Export failed", f"Could not write CSV:\n{e}")
            return
        self.status_label.setText(f"Exported {len(self._last_rows)} rows to {path}")

    def _write_csv(self, path: Path) -> None:
        request = self._last_request
        assert request is not None  # guarded by caller
        gun = self.registry.guns.get(request.gun_id)
        gun_name = gun.name if gun else request.gun_id
        # UTF-8 BOM so Excel opens it without column-misalignment surprises
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            # Header block: scenario inputs
            writer.writerow(["# Alpheidae — bearing sweep export"])
            writer.writerow(["# Gun", gun_name])
            writer.writerow(["# Shell", request.shell_id])
            writer.writerow(["# Armor", request.armor_id])
            writer.writerow(["# Plate thickness (in)", f"{request.plate_thickness_in:.3f}"])
            writer.writerow(["# Kernel", request.kernel_name])
            writer.writerow(["# V_strike (fps)", f"{request.striking_velocity_fps:.1f}"])
            ai = request.base_angle_inputs
            writer.writerow(["# AoF (deg)", f"{ai.angle_of_fall_deg:.3f}"])
            writer.writerow(["# Belt inclination (deg)", f"{ai.belt_inclination_deg:.3f}"])
            writer.writerow(["# Deck inclination (deg)", f"{ai.deck_inclination_deg:.3f}"])
            writer.writerow(["# Target pitch (deg)", f"{ai.target_pitch_deg:.3f}"])
            writer.writerow(["# Target heel (deg)", f"{ai.target_heel_deg:.3f}"])
            writer.writerow(["# Yaw (deg)", f"{ai.yaw_deg:.3f}"])
            writer.writerow(["# Hull flare (deg)", f"{ai.hull_flare_deg:.3f}"])
            # Qt's QVariant round-trip can downgrade a str-Enum subclass to
            # plain str, so guard the .value access.
            tc = ai.target_class
            tc_str = tc.value if hasattr(tc, "value") else str(tc)
            writer.writerow(["# Target plate class", tc_str])
            writer.writerow([])
            writer.writerow(_TABLE_COLUMNS)
            for row in self._last_rows:
                br = row.obliquity_breakdown
                v_strike = row.inputs.striking_velocity_fps
                if row.result is None:
                    writer.writerow([
                        f"{row.bearing_deg:.3f}", f"{row.target_angle_deg:.3f}",
                        self._fmt(br.theta_v_deg), self._fmt(br.theta_h_deg),
                        f"{br.theta_net_deg:.3f}",
                        f"{v_strike:.1f}",
                        "", "", "", "", "", "",
                        row.refusal_reason or "refused",
                    ])
                elif isinstance(row.result, Result):
                    writer.writerow([
                        f"{row.bearing_deg:.3f}", f"{row.target_angle_deg:.3f}",
                        self._fmt(br.theta_v_deg), self._fmt(br.theta_h_deg),
                        f"{br.theta_net_deg:.3f}",
                        f"{v_strike:.1f}",
                        f"{row.result.naval_limit_fps:.1f}",
                        f"{row.result.holing_limit_fps:.1f}",
                        f"{row.result.pct_nbl_of_strike:.2f}",
                        f"{row.result.pct_hbl_of_strike:.2f}",
                        "Y" if row.result.penetrates_nbl else "N",
                        "Y" if row.result.penetrates_hbl else "N",
                        "",
                    ])
                else:  # BoundedResult
                    br_res = row.result
                    nbl_band = (
                        f"{br_res.nbl_low_fps:.1f}–{br_res.nbl_high_fps:.1f}"
                        if math.isfinite(br_res.nbl_low_fps) else ""
                    )
                    hbl_band = (
                        f"{br_res.hbl_low_fps:.1f}–{br_res.hbl_high_fps:.1f}"
                        if math.isfinite(br_res.hbl_low_fps) else ""
                    )
                    writer.writerow([
                        f"{row.bearing_deg:.3f}", f"{row.target_angle_deg:.3f}",
                        self._fmt(br.theta_v_deg), self._fmt(br.theta_h_deg),
                        f"{br.theta_net_deg:.3f}",
                        f"{v_strike:.1f}",
                        nbl_band,
                        hbl_band,
                        "", "", "", "",
                        br_res.reason or "bounded (unsourced PQF)",
                    ])
