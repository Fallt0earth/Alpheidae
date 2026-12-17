"""Penetration-vs-range chart tab.

Sweeps the chosen kernel across the gun's range table for the selected muzzle
velocity (or the KD-table estimator when there is none) and plots:
  - V_strike (red, dashed)
  - Naval Limit NBL (blue, solid)
  - Holing Limit HBL (green, solid) — only for a formula that models one
  - for an armor of undocumented plate quality: the neighbor-derived BOUNDS
    on the NBL (dotted), labelled as bounds — never an NBL curve

Every point is the Calculation tab's own shot (`PlotRequest.shot_inputs`:
weights, FACEHARD nose-covering / curved-plate / backing answers, projectile
class) computed through `uncertainty.compute_shot`, with the striking
velocity and angle of fall of that range. In detailed angle mode the
compound-angle inputs are reduced again at every range; in expert mode the
chart assumes a vertical plate at 90° target angle (obliquity = angle of
fall) and says so.

The sweep, and where V_strike crosses the NBL, are the calc layer's
(`range_table.sweep_range` / `sweep_samples` / `nbl_crossings`,
`ballistics.kd.estimate_sweep`); this module draws and words them.

A point the kernel refuses is left out of the curve and counted, with the
reason, in the line above the chart — never drawn at a substitute value. A
FACEHARD limit above 4000 ft/sec, for which FACEHD80.EXE prints ">4000
ft/sec" and no number, is not drawn either; the legend says how many.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QVBoxLayout,
    QWidget,
)

from alpheidae.ballistics.kd import (
    DEFAULT_DRAG_TABLE,
    DEFAULT_FORM_FACTOR,
    estimate_sweep,
)
from alpheidae.ballistics.range_table import (
    SweepPoint,
    nbl_crossing_gaps,
    nbl_crossings,
    sweep_range,
    sweep_samples,
)
from alpheidae.calc.kernels import ShotInputs
from alpheidae.calc.result import BoundedResult, Result
from alpheidae.calc.uncertainty import compute_shot
from alpheidae.data.models import RangeTable
from alpheidae.data.registry import RegistryBundle
from alpheidae.geometry.compound_angle import (
    DetailedAngleInputs,
    reduce_to_net_obliquity,
)
from alpheidae.gui.view_common import (
    BANNER_WARNING_STYLE,
    FH80_ABOVE_CEILING,
    FH80_VELOCITY_CEILING_FPS,
    HBL_NOT_MODELLED,
    KernelChoice,
    applicability_warning,
    fmt_signed_deg,
    fmt_thickness,
    shot_inputs_from_records,
    warning_summary,
    whole,
)

# Number of ranges sampled across the sweep axis (presentation resolution).
_N_SAMPLES = 50
# Sweep axis of the KD estimator when there is no table to take it from.
# Ranges the gun cannot reach come back refused and are left out.
_KD_AXIS_YD = (1000.0, 50000.0)


@dataclass(frozen=True, slots=True)
class PlotRequest:
    """Everything the chart needs, emitted by the Calculation tab.

    `shot_inputs` is the Calculation tab's shot in full; its striking
    velocity and obliquity are replaced at every range. `angle_inputs` is
    None in expert angle mode. `mv_fps` is the muzzle velocity of the shot:
    only a range table computed for it is used. `range_table_id` names the
    table the Calculation tab resolved, so both tabs read the same one.
    """

    gun_id: str
    shell_id: str
    armor_id: str
    kernel: KernelChoice
    shot_inputs: ShotInputs
    angle_inputs: DetailedAngleInputs | None = None
    mv_fps: float | None = None
    mv_mode: str = ""
    use_kd_estimator: bool = False
    range_table_id: str | None = None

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
        mv_fps: float | None = None,
        use_kd_estimator: bool = False,
        angle_inputs: DetailedAngleInputs | None = None,
    ) -> PlotRequest:
        """A chart of the shot as the data records describe it (record body
        weight, every FACEHARD question answered "no"; the shell's new-gun
        muzzle velocity unless another is given)."""
        gun = registry.guns[gun_id]
        shell = registry.shell(gun_id, shell_id)
        armor = registry.armors[armor_id]
        mv_mode = "given"
        if mv_fps is None:
            mv_fps, mv_mode = shell.new_gun_mv_fps, "new gun"
        return cls(
            gun_id=gun_id, shell_id=shell_id, armor_id=armor_id,
            kernel=KernelChoice(kernel_name),
            shot_inputs=shot_inputs_from_records(
                gun, shell, armor,
                plate_thickness_in=plate_thickness_in,
                striking_velocity_fps=float("nan"),
            ),
            angle_inputs=angle_inputs,
            mv_fps=mv_fps,
            mv_mode=mv_mode,
            use_kd_estimator=use_kd_estimator,
        )


def _column(points: list[SweepPoint], name: str) -> np.ndarray:
    """One SweepPoint field as a float array, None becoming NaN."""
    return np.array(
        [np.nan if getattr(p, name) is None else getattr(p, name) for p in points],
        dtype=float,
    )


class ChartView(QWidget):
    def __init__(self, registry: RegistryBundle):
        super().__init__()
        self.registry = registry
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        self.title_label = QLabel("Click 'Plot vs Range →' on the Calculation tab to render a chart.")
        self.title_label.setWordWrap(True)
        layout.addWidget(self.title_label)

        # The kernel's own WARN-level statement about the plotted results
        # (M79APCLC's runs to some 700 characters): word-wrapped, selectable.
        self.warning_label = QLabel("")
        self.warning_label.setWordWrap(True)
        self.warning_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        self.warning_label.setStyleSheet(BANNER_WARNING_STYLE)
        self.warning_label.setVisible(False)
        layout.addWidget(self.warning_label)

        self.figure = Figure(figsize=(10, 6), tight_layout=True)
        self.canvas = FigureCanvasQTAgg(self.figure)
        layout.addWidget(NavigationToolbar2QT(self.canvas, self))
        layout.addWidget(self.canvas, stretch=1)

    # ------------------------------------------------------------------ API

    def plot(self, request: PlotRequest) -> None:
        """Render the pen-vs-range chart for `request`.

        Whatever goes wrong, the previous chart does not stay on screen under
        a new request: the figure is cleared and the reason shown.
        """
        try:
            self._plot(request)
        except Exception as exc:
            self._clear(f"Chart could not be drawn ({type(exc).__name__}): {exc}")

    def invalidate(self, reason: str) -> None:
        """Take a drawn chart off the screen because what it was computed
        from has changed. Does nothing when no chart is drawn."""
        if self.figure.axes:
            self._clear(f"No chart: {reason}.")

    # ------------------------------------------------------------ internals

    def _clear(self, message: str) -> None:
        self.title_label.setText(message)
        self.warning_label.setVisible(False)
        self.figure.clear()
        self.canvas.draw_idle()

    def _range_table(self, request: PlotRequest) -> RangeTable | None:
        """The table the Calculation tab named, else the first one for the
        gun and shell at the request's muzzle velocity. A table computed for
        another muzzle velocity is not used."""
        if request.range_table_id is not None:
            rt = self.registry.range_tables.get(request.range_table_id)
            if rt is not None:
                return rt
        if request.mv_fps is None:
            return None
        return next(
            iter(self.registry.range_tables_for(
                request.gun_id, request.shell_id, request.mv_fps)),
            None,
        )

    def _no_table_text(self, request: PlotRequest) -> str:
        """Why there is no range table to sweep."""
        who = f"{request.gun_id} / {request.shell_id}"
        if request.mv_fps is None:
            return (
                f"No muzzle velocity is set for the selected MV mode "
                f"({request.mv_mode or 'none'}), so no range table can be "
                f"matched for {who}."
            )
        others = self.registry.range_tables_for_other_mv(
            request.gun_id, request.shell_id, request.mv_fps)
        if others:
            return (
                f"No range table for {who} at MV {whole(request.mv_fps)} fps ("
                + "; ".join(f"{rt.id} is for MV {whole(rt.mv_fps)} fps" for rt in others)
                + " — select that MV on the Calculation tab to use it)."
            )
        return f"No range table for {who}."

    def _plot(self, request: PlotRequest) -> None:
        gun = self.registry.guns.get(request.gun_id)
        armor = self.registry.armors.get(request.armor_id)
        shell = None if gun is None else next(
            (s for s in gun.shells if s.id == request.shell_id), None)
        if gun is None or shell is None or armor is None:
            self._clear(
                f"Registry no longer has gun {request.gun_id!r} / shell "
                f"{request.shell_id!r} / armor {request.armor_id!r}; nothing plotted."
            )
            return
        rt = self._range_table(request)

        if rt is None and not request.use_kd_estimator:
            self._clear(
                self._no_table_text(request)
                + " Tick 'Estimate AoF + V_strike via KD-table' on the "
                f"Calculation tab to use the {DEFAULT_DRAG_TABLE} fallback estimator."
            )
            return
        if rt is None and request.mv_fps is None:
            self._clear(
                f"KD estimator refused for {request.gun_id} / {request.shell_id}: "
                "no muzzle velocity is set for the selected MV mode."
            )
            return

        kernel = request.kernel.build()
        template = replace(
            request.shot_inputs,
            armor=armor,
            shell=shell,
            projectile_diameter_in=gun.caliber_in,
            projectile_weight_lb=shell.weight_lb,
        )
        angle_inputs = request.angle_inputs

        def _inputs_at(vstrike_fps: float, aof_deg: float) -> ShotInputs:
            """The shot at one range: compound-angle reduction when the
            Calculation tab's detailed inputs were passed, else a vertical
            plate at broadside (obliquity = angle of fall)."""
            if angle_inputs is None:
                return replace(
                    template, striking_velocity_fps=vstrike_fps,
                    obliquity_deg=aof_deg, obliquity_breakdown=None,
                )
            breakdown = reduce_to_net_obliquity(
                replace(angle_inputs, angle_of_fall_deg=aof_deg)
            )
            return replace(
                template, striking_velocity_fps=vstrike_fps,
                obliquity_deg=breakdown.theta_net_deg, obliquity_breakdown=breakdown,
            )

        warnings: list[str] = []

        def _compute(inputs: ShotInputs) -> Result | BoundedResult:
            result = compute_shot(kernel, inputs, self.registry, full_bracket=False)
            warning = applicability_warning(result)
            if warning:
                warnings.append(warning)
            return result

        if rt is not None:
            ranges = np.linspace(rt.rows[0].range_yd, rt.rows[-1].range_yd, _N_SAMPLES)
            points = sweep_range(
                rt, [float(r) for r in ranges],
                lambda lkp: _inputs_at(lkp.vstrike_fps, lkp.aof_deg),
                _compute,
            )
            source_label = f"range table {rt.id} (table MV {whole(rt.mv_fps)} fps)"
        else:
            # `estimate_sweep` is `estimate_at_range` — the Calculation tab's
            # single-shot estimate — at each range, with the same choices.
            kd_points = estimate_sweep(
                caliber_mm=gun.caliber_mm, mass_kg=shell.weight_kg,
                mv_fps=request.mv_fps,
                ranges_yd=[float(r) for r in np.linspace(*_KD_AXIS_YD, _N_SAMPLES)],
                nation=gun.nation,
            )
            points = sweep_samples(
                (
                    (p.range_yd, p.vstrike_fps, p.aof_deg,
                     (p.refusal_reason or "KD estimator refused") if p.refused else None)
                    for p in kd_points
                ),
                _inputs_at,
                _compute,
            )
            source_label = (
                f"{DEFAULT_DRAG_TABLE} estimator (FF={DEFAULT_FORM_FACTOR:g}, "
                f"MV {whole(request.mv_fps)} fps) — an ESTIMATE, not range-table values"
            )

        self._draw(request, points, source_label,
                   gun_name=gun.name, thickness=fmt_thickness(template.plate_thickness_in))
        warning = warning_summary(warnings, len(points), "ranges")
        self.warning_label.setText(warning)
        self.warning_label.setVisible(bool(warning))

    def _draw(
        self,
        request: PlotRequest,
        points: list[SweepPoint],
        source_label: str,
        *,
        gun_name: str,
        thickness: str,
    ) -> None:
        ranges_kyd = _column(points, "range_yd") / 1000.0
        v_strike = _column(points, "vstrike_fps")
        nbl = _column(points, "nbl_fps")
        hbl = _column(points, "hbl_fps")
        low = _column(points, "nbl_low_fps")
        high = _column(points, "nbl_high_fps")
        kernel_label = request.kernel.label()

        # A FACEHARD limit above 4000 ft/sec is one FACEHD80 gives no number
        # for (">4000 ft/sec"): such points are clipped out of the curves, so
        # that a value the program would never print neither appears nor sets
        # the axis.
        n_clipped = 0
        if request.kernel.is_facehard:
            with np.errstate(invalid="ignore"):
                n_clipped = int(np.count_nonzero(nbl > FH80_VELOCITY_CEILING_FPS))
                nbl, hbl, low, high = (
                    np.where(a > FH80_VELOCITY_CEILING_FPS, np.nan, a)
                    for a in (nbl, hbl, low, high)
                )
        hbl_modelled = bool(np.any(np.isfinite(hbl)))
        has_low = bool(np.any(np.isfinite(low)))
        has_high = bool(np.any(np.isfinite(high)))

        self.figure.clear()
        ax = self.figure.add_subplot(111)
        ax.plot(ranges_kyd, v_strike, "r--", label="V_strike", linewidth=1.5)
        if np.any(np.isfinite(nbl)):
            ax.plot(ranges_kyd, nbl, "b-", label=f"NBL ({kernel_label})", linewidth=1.5)
        if hbl_modelled:
            ax.plot(ranges_kyd, hbl, "g-", label=f"HBL ({kernel_label})",
                    linewidth=1.2, alpha=0.8)
        # Undocumented plate quality: bounds from the neighbor armors, drawn
        # and labelled as bounds. There is no NBL curve for such an armor.
        if has_high:
            ax.plot(ranges_kyd, high, "b:", linewidth=1.4,
                    label="NBL upper BOUND (neighbor armor; plate quality undocumented)")
        if has_low:
            ax.plot(ranges_kyd, low, color="b", linestyle="-.", linewidth=1.2,
                    label="NBL lower BOUND (neighbor armor; plate quality undocumented)")
        if has_low and has_high:
            ax.fill_between(ranges_kyd, low, high, color="b", alpha=0.08,
                            label="NBL lies somewhere in this band")
        if n_clipped:
            # Legend entry without a mark: what is missing from the curve.
            ax.plot([], [], " ", label=(
                f"NBL {FH80_ABOVE_CEILING} at {n_clipped} of {len(points)} ranges: "
                "not drawn (FACEHD80 prints no number)"
            ))

        # Where V_strike crosses the NBL: every crossing, from the calc layer.
        crossings = nbl_crossings(points)
        cross_parts: list[str] = []
        for c in crossings:
            ax.axvline(c.range_yd / 1000.0, color="gray", linestyle=":", alpha=0.6)
            cross_parts.append(
                f"~{c.range_yd:.0f} yd ("
                + ("penetrates at shorter ranges — outer edge of a vulnerable zone"
                   if c.penetrates_inside
                   else "penetrates at longer ranges — inner edge of a vulnerable zone")
                + ")"
            )
        # A change of verdict across samples the kernel could not answer has
        # no range to quote; saying "does not cross" there would be wrong.
        gap_parts = [
            f"between {lo:.0f} and {hi:.0f} yd ("
            + ("penetrates" if inside else "does not penetrate")
            + f" at {lo:.0f} yd, the reverse at {hi:.0f} yd; no value in between)"
            for lo, hi, inside in nbl_crossing_gaps(points)
        ]
        if cross_parts:
            cross_text = (
                "  •  V_strike = NBL at " + "; ".join(cross_parts)
                + " — interpolated between sweep samples"
            )
        elif gap_parts:
            cross_text = ""
        elif np.any(np.isfinite(nbl)):
            cross_text = "  •  V_strike does not cross the NBL within the plotted ranges"
        else:
            cross_text = ""
        if gap_parts:
            cross_text += (
                "  •  V_strike crosses the NBL somewhere " + "; ".join(gap_parts))

        ax.set_xlabel("Range (kyd)")
        ax.set_ylabel("Velocity (fps)")
        ax.set_title(f"{gun_name} / {request.shell_id} vs {request.armor_id} ({thickness})")
        ax.grid(True, alpha=0.3)
        ax.legend(loc="best")

        a = request.angle_inputs
        if a is not None:
            geometry_text = (
                "  •  Compound angle applied per point: "
                f"{a.target_class.value}, target angle {a.target_angle_deg:.1f}°, "
                f"belt incl {fmt_signed_deg(a.belt_inclination_deg)}, "
                f"deck incl {fmt_signed_deg(a.deck_inclination_deg)}, "
                f"heel {fmt_signed_deg(a.target_heel_deg)}, "
                f"pitch {fmt_signed_deg(a.target_pitch_deg)}, "
                f"hull flare {fmt_signed_deg(a.hull_flare_deg)}, "
                f"yaw {fmt_signed_deg(a.yaw_deg)}"
            )
        else:
            geometry_text = (
                "  •  Expert mode: assumes vertical belt at 90° target angle "
                "(obliquity = AoF); the θ_v / θ_h entered on the Calculation "
                "tab are not used"
            )

        notes = ""
        if n_clipped:
            notes += (
                f"  •  NBL is {FH80_ABOVE_CEILING} at {n_clipped} of {len(points)} "
                "ranges: FACEHD80 gives no number there, and none is drawn"
            )
        if not hbl_modelled:
            notes += f"  •  HBL {HBL_NOT_MODELLED}"
        bounded = [
            p for p in points
            if p.nbl_fps is None and (p.nbl_low_fps is not None or p.nbl_high_fps is not None)
        ]
        if bounded:
            notes += (
                f"  •  {len(bounded)} of {len(points)} ranges: BOUNDS only, no NBL — "
                f"{bounded[0].refusal_reason or 'plate quality undocumented'}"
            )
        refusals = [
            p.refusal_reason or "refused" for p in points
            if p.refused and p.nbl_low_fps is None and p.nbl_high_fps is None
        ]
        if refusals:
            distinct = list(dict.fromkeys(refusals))
            more = f" (+{len(distinct) - 1} other reason(s))" if len(distinct) > 1 else ""
            notes += (
                f"  •  {len(refusals)} of {len(points)} ranges have no value: "
                f"{distinct[0]}{more}"
            )
        self.title_label.setText(
            f"Penetration vs range: {gun_name} ({request.shell_id}, {thickness} "
            f"{request.armor_id})  •  Kernel: {kernel_label}  •  V_strike + AoF: "
            f"{source_label}{cross_text}" + geometry_text + notes
        )
        self.canvas.draw_idle()
