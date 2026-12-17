"""Bearing Sweep tab — historian-feedback v1.6 wind-rose pen-vs-bearing chart.

Sweeps the chosen kernel across all relative bearings 0..360° at the
selected resolution and renders both:
  - A QTableWidget (top half): one row per bearing, with all inputs and
    outputs visible as the audit-trail companion to the chart.
  - A matplotlib polar chart (bottom half): NBL trace and V_strike
    threshold ring vs bearing, with a top-down ship outline at the
    polar origin. Points are colored by the calc layer's own verdict
    (`Result.penetrates_nbl`).

The sweep itself is `alpheidae.calc.bearing_sweep.sweep_full_circle`, which
runs every bearing through `uncertainty.compute_shot`: the same shot the
Calculation tab computes — including its FACEHARD nose-covering, curved-plate
and backing answers — with only the target angle (and, on the port side, the
signs of heel and yaw) changed per bearing.

CSV export dumps the same columns as the table, prefixed with a header
block carrying the scenario inputs.

Triggered from the Calculation tab via `bearing_sweep_requested`.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, replace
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

from alpheidae import __version__ as _ALPHEIDAE_VERSION
from alpheidae.calc.bearing_sweep import BearingSweepRow, sweep_full_circle
from alpheidae.calc.kernels import ShotInputs
from alpheidae.calc.result import BoundedResult, Result
from alpheidae.data.models import Armor, Gun, Shell
from alpheidae.data.registry import RegistryBundle
from alpheidae.geometry.compound_angle import DetailedAngleInputs
from alpheidae.gui.view_common import (
    BANNER_WARNING_STYLE,
    FH80_ABOVE_CEILING,
    FH80_VELOCITY_CEILING_FPS,
    HBL_NOT_MODELLED,
    KernelChoice,
    above_fh80_ceiling,
    applicability_warning,
    facehard_class_text,
    facehard_option_lines,
    fmt_bound,
    fmt_bounded_hbl,
    fmt_thickness,
    is_facehard_result,
    printed_nbl,
    shot_inputs_from_records,
    warning_summary,
    whole,
)


@dataclass(frozen=True, slots=True)
class BearingSweepRequest:
    """Bundle of inputs for a bearing sweep, emitted by the Calculation tab.

    `shot_inputs` is the Calculation tab's shot in full (weights, FACEHARD
    answers, striking velocity); its obliquity is overwritten per bearing.
    `range_yd` is None when V_strike did not come from a range lookup.
    `geometry_note` is non-empty when the swept geometry is NOT the one the
    Calculation tab computed (expert angle mode): it is shown on the tab, in
    the chart legend and in the CSV header.
    """

    gun_id: str
    shell_id: str
    armor_id: str
    kernel: KernelChoice
    shot_inputs: ShotInputs
    base_angle_inputs: DetailedAngleInputs
    range_yd: float | None = None
    velocity_source: str = ""
    geometry_note: str = ""

    @property
    def plate_thickness_in(self) -> float:
        return self.shot_inputs.plate_thickness_in

    @property
    def striking_velocity_fps(self) -> float:
        return self.shot_inputs.striking_velocity_fps

    @property
    def kernel_name(self) -> str:
        return self.kernel.name

    @classmethod
    def for_records(
        cls,
        registry: RegistryBundle,
        *,
        gun_id: str,
        shell_id: str,
        armor_id: str,
        plate_thickness_in: float,
        kernel_name: str,
        striking_velocity_fps: float,
        base_angle_inputs: DetailedAngleInputs,
        range_yd: float | None = None,
    ) -> BearingSweepRequest:
        """A sweep of the shot as the data records describe it (record body
        weight, every FACEHARD question answered "no")."""
        gun = registry.guns[gun_id]
        shell = registry.shell(gun_id, shell_id)
        armor = registry.armors[armor_id]
        return cls(
            gun_id=gun_id, shell_id=shell_id, armor_id=armor_id,
            kernel=KernelChoice(kernel_name),
            shot_inputs=shot_inputs_from_records(
                gun, shell, armor,
                plate_thickness_in=plate_thickness_in,
                striking_velocity_fps=striking_velocity_fps,
            ),
            base_angle_inputs=base_angle_inputs,
            range_yd=range_yd,
            velocity_source="manual override" if range_yd is None else "range lookup",
        )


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
    "V_strike as % of NBL",
    "V_strike as % of HBL",
    "Pens NBL",
    "Pens HBL",
    "Note",
]

_NOT_MODELLED_CELL = "not modelled"


def _number(value: float, decimals: int) -> str:
    """A velocity for a cell: to the whole ft/sec the way the original
    programs round (`view_common.whole`, INT(x + .5)) on screen; with the
    decimals asked for in the CSV."""
    return str(whole(value)) if decimals == 0 else f"{value:.{decimals}f}"


def _limit_cell(value: float, *, facehard: bool, decimals: int) -> str:
    """One limit velocity for a table / CSV cell (the header carries the unit).
    A FACEHARD limit above 4000 is ">4000", as FACEHD80 prints it."""
    if not math.isfinite(value):
        return ""
    if above_fh80_ceiling(value, facehard=facehard):
        return ">4000"
    return _number(value, decimals)


def _nbl_cell(result: Result, *, decimals: int) -> str:
    """The Navy limit of one row. On screen (whole numbers) M79APCLC's own
    printed number is shown where the kernel hands it over."""
    printed = printed_nbl(result) if decimals == 0 else None
    if printed is not None:
        return str(printed)
    return _limit_cell(
        result.naval_limit_fps, facehard=is_facehard_result(result), decimals=decimals)


class BearingSweepView(QWidget):
    def __init__(self, registry: RegistryBundle):
        super().__init__()
        self.registry = registry
        self._last_request: BearingSweepRequest | None = None
        self._last_rows: list[BearingSweepRow] = []
        self._last_step_deg: float = 1.0
        self._last_warning: str = ""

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
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        # The kernel's own WARN-level statement about these results (for
        # example M79APCLC's scope statement for a capped naval shell). It
        # can be several hundred characters long: word-wrapped, selectable.
        self.warning_label = QLabel("")
        self.warning_label.setWordWrap(True)
        self.warning_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        self.warning_label.setStyleSheet(BANNER_WARNING_STYLE)
        self.warning_label.setVisible(False)
        layout.addWidget(self.warning_label)

        # Shown when the swept geometry differs from the Calculation tab's.
        self.geometry_label = QLabel("")
        self.geometry_label.setWordWrap(True)
        self.geometry_label.setStyleSheet(BANNER_WARNING_STYLE)
        self.geometry_label.setVisible(False)
        layout.addWidget(self.geometry_label)

        # --- Splitter: table on top, chart on bottom --------------------
        splitter = QSplitter(Qt.Orientation.Vertical)

        self.table = QTableWidget()
        self.table.setColumnCount(len(_TABLE_COLUMNS))
        self.table.setHorizontalHeaderLabels(_TABLE_COLUMNS)
        self.table.setSortingEnabled(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        # Keep a few rows in sight whatever the banners above take.
        self.table.setMinimumHeight(150)
        splitter.addWidget(self.table)

        chart_container = QWidget()
        chart_layout = QVBoxLayout(chart_container)
        chart_layout.setContentsMargins(0, 0, 0, 0)
        # Constrained layout: it makes room for the legend, which is placed
        # OUTSIDE the polar axes (see _render_chart), so that the legend box
        # never sits on the radial labels or the 45-degree tick.
        self.figure = Figure(figsize=(8, 8), layout="constrained")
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

    def invalidate(self, reason: str) -> None:
        """Take a displayed sweep off the screen because what it was computed
        from has changed. "Re-run sweep" then computes it from the data as it
        is now. Does nothing when no sweep is displayed."""
        if self._last_rows:
            self._clear(f"No sweep: {reason} (Re-run sweep).")

    # ------------------------------------------------------------------ Internals

    def _on_rerun(self) -> None:
        if self._last_request is None:
            return
        self._run_with_current_resolution()

    def _clear(self, message: str) -> None:
        """Nothing to show: empty the table and chart so that no earlier
        sweep stays on screen under a new status line."""
        self._last_rows = []
        self.table.setRowCount(0)
        self.figure.clear()
        self.canvas.draw_idle()
        self.geometry_label.setVisible(False)
        self.warning_label.setVisible(False)
        self._last_warning = ""
        self.export_button.setEnabled(False)
        self.status_label.setText(message)

    def _run_with_current_resolution(self) -> None:
        if self._last_request is None:
            return
        request = self._last_request
        step_deg = _RESOLUTION_OPTIONS[self.resolution_combo.currentIndex()][1]

        gun = self.registry.guns.get(request.gun_id)
        armor = self.registry.armors.get(request.armor_id)
        if gun is None or armor is None:
            self._clear(
                f"Registry no longer has {request.gun_id!r} or {request.armor_id!r}; "
                f"sweep aborted."
            )
            return
        shell = next((s for s in gun.shells if s.id == request.shell_id), None)
        if shell is None:
            self._clear(
                f"Gun {request.gun_id!r} no longer has shell {request.shell_id!r}; "
                "sweep aborted."
            )
            return

        # The records as the registry holds them NOW (a reload may have
        # replaced them); everything entered on the Calculation tab is kept.
        base_inputs = replace(
            request.shot_inputs,
            armor=armor,
            shell=shell,
            projectile_diameter_in=gun.caliber_in,
            projectile_weight_lb=shell.weight_lb,
        )

        try:
            kernel = request.kernel.build()
            rows = sweep_full_circle(
                kernel,
                base_inputs,
                request.base_angle_inputs,
                step_deg=step_deg,
                registry=self.registry,
            )
        except Exception as exc:  # never leave the previous sweep on screen
            self._clear(f"Sweep failed ({type(exc).__name__}): {exc}")
            return
        self._last_rows = rows
        self._last_step_deg = step_deg

        self._populate_table(rows)
        self._render_chart(rows, request, gun, shell, armor, step_deg)

        n_refused = sum(1 for r in rows if r.result is None)
        n_bounded = sum(1 for r in rows if isinstance(r.result, BoundedResult))
        n_pen = sum(
            1 for r in rows
            if isinstance(r.result, Result) and r.result.penetrates_nbl
        )
        counts = f"{n_pen} penetrate NBL, {n_refused} refused"
        if n_bounded:
            counts += f", {n_bounded} bounded only (plate quality undocumented)"
        self.status_label.setText(
            f"{gun.name} / {request.shell_id} vs {request.armor_id} "
            f"({fmt_thickness(request.plate_thickness_in)})  •  "
            f"V_strike = {whole(request.striking_velocity_fps)} fps"
            + (f" ({request.velocity_source})" if request.velocity_source else "")
            + "  •  "
            f"AoF = {request.base_angle_inputs.angle_of_fall_deg:.2f}°  •  "
            f"kernel = {request.kernel.label()}  •  step = {step_deg}°  •  "
            f"{len(rows)} bearings  ({counts})"
        )
        self.geometry_label.setText(request.geometry_note)
        self.geometry_label.setVisible(bool(request.geometry_note))
        self._last_warning = warning_summary(
            [w for w in (applicability_warning(r.result) for r in rows) if w],
            len(rows), "bearings",
        )
        self.warning_label.setText(self._last_warning)
        self.warning_label.setVisible(bool(self._last_warning))
        self.rerun_button.setEnabled(True)
        self.export_button.setEnabled(True)

    # -------- Table rendering ---------------------------------------------

    @staticmethod
    def _row_cells(row: BearingSweepRow, *, csv_form: bool) -> list[str]:
        """The 13 cells of one row. `csv_form` gives full-precision numbers
        and EMPTY cells where there is no number; the on-screen table gives
        rounded numbers and says in words why a cell has none."""
        br = row.obliquity_breakdown
        v_strike = row.inputs.striking_velocity_fps
        d_angle, d_vel, d_pct = (3, 1, 2) if csv_form else (1, 0, 1)
        blank = "" if csv_form else "—"
        head = [
            f"{row.bearing_deg:.{d_angle}f}",
            f"{row.target_angle_deg:.{d_angle}f}",
            BearingSweepView._fmt(br.theta_v_deg),
            BearingSweepView._fmt(br.theta_h_deg),
            f"{br.theta_net_deg:.{3 if csv_form else 2}f}",
            _number(v_strike, d_vel),
        ]
        result = row.result
        if result is None:
            return [*head, *([blank] * 6), row.refusal_reason or "refused"]
        if isinstance(result, Result):
            fh = is_facehard_result(result)

            def pct(value: float, limit: float) -> str:
                # No percentage of a limit FACEHD80 gives no number for.
                if above_fh80_ceiling(limit, facehard=fh) or not math.isfinite(value):
                    return blank
                return f"{value:.{d_pct}f}"

            if result.models_holing_limit:
                hbl = _limit_cell(result.holing_limit_fps, facehard=fh, decimals=d_vel)
                pct_hbl = pct(result.pct_hbl_of_strike, result.holing_limit_fps)
                pens_hbl = "Y" if result.penetrates_hbl else "N"
                note = ""
            else:
                # No holing limit in this formula: no number, and no verdict.
                hbl = "" if csv_form else _NOT_MODELLED_CELL
                pct_hbl = blank
                pens_hbl = blank
                note = "HBL " + HBL_NOT_MODELLED
            return [
                *head,
                _nbl_cell(result, decimals=d_vel),
                hbl,
                pct(result.pct_nbl_of_strike, result.naval_limit_fps),
                pct_hbl,
                "Y" if result.penetrates_nbl else "N",
                pens_hbl,
                note,
            ]
        # BoundedResult — bounds only, never a central value or a verdict.
        return [
            *head,
            fmt_bound(result.nbl_low_fps, result.nbl_high_fps, unit="", decimals=d_vel,
                      facehard=is_facehard_result(result)),
            fmt_bounded_hbl(result, unit="", decimals=d_vel),
            blank, blank, blank, blank,
            result.reason or "bounded (plate quality undocumented)",
        ]

    def _populate_table(self, rows: list[BearingSweepRow]) -> None:
        self.table.setRowCount(len(rows))
        for r_idx, row in enumerate(rows):
            for c_idx, txt in enumerate(self._row_cells(row, csv_form=False)):
                self.table.setItem(r_idx, c_idx, QTableWidgetItem(txt))
        self.table.resizeColumnsToContents()

    @staticmethod
    def _fmt(v: float) -> str:
        if v is None or (isinstance(v, float) and not math.isfinite(v)):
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
        # A FACEHARD limit above 4000 ft/sec is one FACEHD80 gives no number
        # for (">4000 ft/sec"): it is not drawn at its value. Those bearings
        # get their own marker on the 4000 ring instead.
        above = np.array([
            isinstance(row.result, Result) and above_fh80_ceiling(
                row.result.naval_limit_fps, facehard=is_facehard_result(row.result))
            for row in rows
        ], dtype=bool)
        nbls = np.array([
            row.result.naval_limit_fps
            if isinstance(row.result, Result) and not above[i] else np.nan
            for i, row in enumerate(rows)
        ])
        v_strike = request.striking_velocity_fps

        # Close the curve so the polar trace wraps back to bearing 0° cleanly.
        bearings_closed = np.append(bearings_rad, bearings_rad[0])
        nbls_closed = np.append(nbls, nbls[0])

        # NBL trace
        if np.any(np.isfinite(nbls)):
            ax.plot(bearings_closed, nbls_closed, color="#1f4e79", linewidth=2.0,
                    label="NBL", zorder=3)

        # Undocumented plate quality: the neighbor-derived BOUNDS on the NBL,
        # drawn and labelled as bounds. There is no NBL trace for such an armor.
        def _bound(side: str) -> np.ndarray:
            values = np.array([
                getattr(row.result, side) if isinstance(row.result, BoundedResult) else np.nan
                for row in rows
            ], dtype=float)
            if request.kernel.is_facehard:
                with np.errstate(invalid="ignore"):
                    values = np.where(values > FH80_VELOCITY_CEILING_FPS, np.nan, values)
            return values

        bound_high = _bound("nbl_high_fps")
        bound_low = _bound("nbl_low_fps")
        if np.any(np.isfinite(bound_high)):
            ax.plot(bearings_closed, np.append(bound_high, bound_high[0]),
                    color="#1f4e79", linewidth=1.6, linestyle=":", zorder=3,
                    label="NBL upper BOUND (plate quality undocumented)")
        if np.any(np.isfinite(bound_low)):
            ax.plot(bearings_closed, np.append(bound_low, bound_low[0]),
                    color="#1f4e79", linewidth=1.3, linestyle="-.", zorder=3,
                    label="NBL lower BOUND (plate quality undocumented)")

        # V_strike threshold ring
        ax.plot(bearings_closed,
                np.full_like(bearings_closed, v_strike, dtype=float),
                color="#c0392b", linewidth=1.4, linestyle="--",
                label=f"V_strike = {whole(v_strike)} fps", zorder=2)

        # Color points by the calc layer's own verdict for each row, the one
        # the table's "Pens NBL" column shows.
        has_value = np.array([isinstance(row.result, Result) for row in rows], dtype=bool)
        pen_mask = np.array([
            isinstance(row.result, Result) and row.result.penetrates_nbl
            for row in rows
        ], dtype=bool)
        safe_mask = has_value & ~pen_mask & ~above
        if np.any(safe_mask):
            ax.scatter(bearings_rad[safe_mask], nbls[safe_mask],
                       color="#2e7d32", s=8, zorder=4, label="safe")
        if np.any(above):
            ax.scatter(bearings_rad[above],
                       np.full(int(above.sum()), FH80_VELOCITY_CEILING_FPS),
                       color="#2e7d32", s=10, zorder=4, marker="^",
                       label=f"safe — NBL {FH80_ABOVE_CEILING} (no number)")
        if np.any(pen_mask):
            ax.scatter(bearings_rad[pen_mask], nbls[pen_mask],
                       color="#c62828", s=14, zorder=5, marker="x",
                       label="penetrates")

        # Radial limits with a small headroom (presentation only).
        drawn = np.concatenate([nbls, bound_high, bound_low])
        drawn = drawn[np.isfinite(drawn)]
        if np.any(above):
            ax.set_ylim(0, FH80_VELOCITY_CEILING_FPS * 1.05)
        elif drawn.size:
            ax.set_ylim(0, float(max(drawn.max(), v_strike) * 1.05))
        else:
            ax.set_ylim(0, max(v_strike * 1.2, 1000.0))

        # Ship outline overlay at the polar origin (axes-fraction).
        self._draw_ship_outline(ax)

        # Title and legend belong to the FIGURE: the layout engine then keeps
        # both clear of the polar axes and of each other.
        self.figure.suptitle(
            f"{gun.name} / {request.shell_id} vs {armor.id} "
            f"({fmt_thickness(request.plate_thickness_in)})  •  step={step_deg}°"
        )
        # The legend belongs to the figure, not the axes: "outside" lets the
        # layout engine shrink the axes to make room, whatever the window
        # proportions, so the box cannot cover the plot.
        self.figure.legend(loc="outside right center")
        ax.grid(True, alpha=0.4)

        # Cardinal bearings (N=bow, E=starboard broadside, S=stern, W=port broadside)
        ax.set_xticks(np.radians([0, 45, 90, 135, 180, 225, 270, 315]))
        ax.set_xticklabels(["BOW", "45°", "STBD", "135°", "STERN",
                             "225°", "PORT", "315°"])

        self._draw_input_summary(request, gun, shell, armor)

        self.canvas.draw_idle()

    def _draw_input_summary(
        self,
        request: BearingSweepRequest,
        gun: Gun,
        shell: Shell,
        armor: Armor,
    ) -> None:
        """Short-form input summary legend in the lower-left corner
        (historian feedback: a second legend saying what is being shown)."""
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
            f"Plate:     {fmt_thickness(request.plate_thickness_in)}  "
            f"{armor.id} ({armor_type_short})"
        )
        rows.append(f"V_strike:  {whole(request.striking_velocity_fps)} fps")
        rows.append(f"Kernel:    {request.kernel.label()}")
        if request.geometry_note:
            rows.append("Geometry:  vertical plate (expert mode — see tab)")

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
        shot = request.shot_inputs
        # UTF-8 BOM so Excel opens it without column-misalignment surprises
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            # Header block: scenario inputs
            writer.writerow([f"# Alpheidae v{_ALPHEIDAE_VERSION} — bearing sweep export"])
            writer.writerow(["# Gun", gun_name, request.gun_id])
            writer.writerow(["# Shell", request.shell_id])
            writer.writerow(["# Projectile diameter (in)", f"{shot.projectile_diameter_in:g}"])
            writer.writerow(["# Projectile weight as fired (lb)", f"{shot.projectile_weight_lb:g}"])
            writer.writerow(["# Armor", request.armor_id])
            writer.writerow(["# Plate thickness (in)", f"{request.plate_thickness_in:.3f}"])
            writer.writerow(["# Kernel", request.kernel.label()])
            if request.kernel.is_facehard:
                nation = request.kernel.fh80_nation_index
                index = request.kernel.fh80_projectile_index
                if nation is None or index is None:
                    nation = shot.shell.fh80_nation_index
                    index = shot.shell.fh80_projectile_index
                writer.writerow([
                    "# FACEHARD projectile class", facehard_class_text(nation, index),
                ])
                for line in facehard_option_lines(shot):
                    label, _, value = line.partition(": ")
                    writer.writerow([f"# {label}", value])
            writer.writerow(["# V_strike (fps)", f"{request.striking_velocity_fps:.1f}"])
            writer.writerow(["# V_strike source", request.velocity_source])
            writer.writerow([
                "# Range (yd)",
                "" if request.range_yd is None else f"{request.range_yd:.0f}",
            ])
            ai = request.base_angle_inputs
            writer.writerow(["# AoF (deg)", f"{ai.angle_of_fall_deg:.3f}"])
            writer.writerow(["# Belt inclination (deg)", f"{ai.belt_inclination_deg:.3f}"])
            writer.writerow(["# Deck inclination (deg)", f"{ai.deck_inclination_deg:.3f}"])
            writer.writerow(["# Target pitch (deg)", f"{ai.target_pitch_deg:.3f}"])
            writer.writerow([
                "# Target heel (deg; starboard side, sign flipped for port bearings)",
                f"{ai.target_heel_deg:.3f}",
            ])
            writer.writerow([
                "# Yaw (deg; starboard side, sign flipped for port bearings)",
                f"{ai.yaw_deg:.3f}",
            ])
            writer.writerow(["# Hull flare (deg)", f"{ai.hull_flare_deg:.3f}"])
            writer.writerow(["# Target plate class", ai.target_class.value])
            writer.writerow(["# Bearing step (deg)", f"{self._last_step_deg:g}"])
            if request.geometry_note:
                writer.writerow(["# Geometry note", request.geometry_note])
            for line in self._last_warning.splitlines():
                writer.writerow(["# Kernel warning", line.removeprefix("• ")])
            writer.writerow([])
            writer.writerow(_TABLE_COLUMNS)
            for row in self._last_rows:
                writer.writerow(self._row_cells(row, csv_form=True))
