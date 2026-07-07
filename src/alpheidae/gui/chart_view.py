"""Penetration-vs-range chart tab.

Sweeps the chosen kernel across the gun's range table (or the KD8 estimator
when no table exists) and plots:
  - V_strike (red, dashed)
  - Naval Limit NBL (blue, solid)
  - Holing Limit HBL (green, solid)

Geometry assumption (stated in the chart title): a vertical belt at 90°
target angle, i.e. obliquity = angle of fall. The Calculation tab's
compound-angle inputs (belt inclination, target angle, heel, target class)
are NOT applied to this sweep.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from alpheidae.ballistics.kd import (
    AtmosphereModel as KdAtmosphereModel,
)
from alpheidae.ballistics.kd import (
    Projectile as KdProjectile,
)
from alpheidae.ballistics.kd import (
    kd_sweep_v_strike_aof,
    load_drag_table,
)
from alpheidae.ballistics.range_table import sweep_range
from alpheidae.calc.de_marre import DeMarreKernel
from alpheidae.calc.result import Applicability
from alpheidae.geometry.compound_angle import (
    DetailedAngleInputs,
    reduce_to_net_obliquity,
)
from alpheidae.calc.facehard.kernel import FacehardKernel
from alpheidae.calc.kernels import ShotInputs
from alpheidae.calc.krupp_allpurpose import KruppAllPurposeKernel
from alpheidae.calc.m79apclc import M79APCLCKernel
from alpheidae.calc.usn_empirical import UsnEmpiricalKernel
from alpheidae.data.registry import RegistryBundle


class ChartView(QWidget):
    def __init__(self, registry: RegistryBundle):
        super().__init__()
        self.registry = registry
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        self.title_label = QLabel("Click 'Plot vs Range →' on the Calculation tab to render a chart.")
        layout.addWidget(self.title_label)

        self.figure = Figure(figsize=(10, 6), tight_layout=True)
        self.canvas = FigureCanvasQTAgg(self.figure)
        layout.addWidget(NavigationToolbar2QT(self.canvas, self))
        layout.addWidget(self.canvas, stretch=1)

    def plot(self, gun_id: str, shell_id: str, armor_id: str,
             plate_thickness_in: float, kernel_name: str,
             mv_fps: float | None = None,
             use_kd_estimator: bool = False,
             angle_inputs: DetailedAngleInputs | None = None) -> None:
        """Render the pen-vs-range chart.

        `angle_inputs` carries the Calculation tab's compound-angle setup
        (target angle, belt inclination, heel, target class...); each sweep
        point substitutes its own angle of fall and reduces to net obliquity.
        None (expert mode) falls back to obliquity = AoF — a vertical belt
        at 90° target angle — and the title says so.
        """
        gun = self.registry.guns[gun_id]
        shell = next(s for s in gun.shells if s.id == shell_id)
        armor = self.registry.armors[armor_id]
        rt = next(iter(self.registry.range_tables_for(gun_id, shell_id)), None)

        if rt is None and not use_kd_estimator:
            self.title_label.setText(
                f"No range table for {gun_id} / {shell_id}. Tick "
                "'Estimate AoF + V_strike via KD-table' on the Calculation tab "
                "to use the KD8 fallback estimator."
            )
            self.figure.clear()
            self.canvas.draw_idle()
            return
        if rt is None and (mv_fps is None or shell.weight_kg <= 0):
            self.title_label.setText(
                f"KD estimator refused for {gun_id} / {shell_id}: muzzle velocity "
                "unset or shell weight missing."
            )
            self.figure.clear()
            self.canvas.draw_idle()
            return

        kernel = self._build_kernel(kernel_name, armor, shell)

        # Sweep axis: range table extents if present, otherwise an MV-keyed
        # default span for the KD estimator (1 kyd → 90% of vacuum max range).
        if rt is not None:
            rmin = rt.rows[0].range_yd
            rmax = rt.rows[-1].range_yd
        else:
            rmin = 1000.0
            # Vacuum max range = V^2/g; cap at 50 kyd for chart legibility.
            mv_mps = (mv_fps or 0.0) / 3.280839895013123
            vac_max_m = mv_mps * mv_mps / 9.80665
            rmax = min(50000.0, vac_max_m * 1.0936132983377078 * 0.9)
        ranges = np.linspace(rmin, rmax, 50)

        def _reduce_obliquity(aof_deg: float):
            """Per-point net obliquity: compound-angle reduction when the
            Calculation tab's detailed inputs were passed, else the
            vertical-belt fallback (obliquity = AoF)."""
            if angle_inputs is None:
                return aof_deg, None
            breakdown = reduce_to_net_obliquity(
                replace(angle_inputs, angle_of_fall_deg=aof_deg)
            )
            return breakdown.theta_net_deg, breakdown

        # Resolve V_strike + AoF per range: range-table interp OR KD sweep
        if rt is not None:
            def _build_inputs(lkp):
                ob_deg, breakdown = _reduce_obliquity(lkp.aof_deg)
                return ShotInputs(
                    projectile_diameter_in=gun.caliber_in,
                    projectile_weight_lb=shell.weight_lb,
                    projectile_body_weight_lb=shell.body_weight_lb,
                    striking_velocity_fps=lkp.vstrike_fps,
                    obliquity_deg=ob_deg,
                    plate_thickness_in=plate_thickness_in,
                    armor=armor,
                    shell=shell,
                    obliquity_breakdown=breakdown,
                )
            points = sweep_range(rt, ranges, _build_inputs, kernel.compute)
            v_strike_axis = [p.vstrike_fps for p in points]
            aof_axis = [p.aof_deg for p in points]
            range_axis = [p.range_yd for p in points]
            nbl_axis = [p.nbl_fps for p in points]
            hbl_axis = [p.hbl_fps for p in points]
            source_label = "range table"
        else:
            # KD8 / FF=1.0 / atmosphere-by-nation defaults — same as the
            # single-shot estimator on the Calculation tab. Documented as
            # ± ~5-10° AoF / ± ~5% V_strike with default form factor.
            atmos = self._kd_atmosphere_for(gun.nation)
            kd_proj = KdProjectile(
                mass_kg=shell.weight_kg,
                caliber_mm=gun.caliber_mm,
                form_factor=1.0,
                drag_table="KD8",
            )
            drag = load_drag_table("KD8")
            kd_pts = kd_sweep_v_strike_aof(
                kd_proj, drag,
                mv_mps=(mv_fps or 0.0) / 3.280839895013123,
                atmosphere=atmos,
                ranges_yd=ranges,
            )
            range_axis = [p.range_yd for p in kd_pts]
            v_strike_axis = [p.vstrike_fps for p in kd_pts]
            aof_axis = [p.aof_deg for p in kd_pts]
            # Now run the kernel at each (vstrike, aof) sample to get NBL/HBL
            nbl_axis, hbl_axis = [], []
            for r_yd, vs, ao, refused in zip(
                range_axis, v_strike_axis, aof_axis, [p.refused for p in kd_pts]
            ):
                if refused or not np.isfinite(vs) or not np.isfinite(ao):
                    nbl_axis.append(None)
                    hbl_axis.append(None)
                    continue
                ob_deg, breakdown = _reduce_obliquity(ao)
                inp = ShotInputs(
                    projectile_diameter_in=gun.caliber_in,
                    projectile_weight_lb=shell.weight_lb,
                    projectile_body_weight_lb=shell.body_weight_lb,
                    striking_velocity_fps=vs,
                    obliquity_deg=ob_deg,
                    plate_thickness_in=plate_thickness_in,
                    armor=armor,
                    shell=shell,
                    obliquity_breakdown=breakdown,
                )
                try:
                    kr = kernel.compute(inp)
                    if hasattr(kr, "naval_limit_fps"):
                        k_nbl = float(kr.naval_limit_fps)
                        level = getattr(
                            getattr(kr, "applicability", None), "level", None,
                        )
                        # NaN frames and computed-anyway REFUSE results are
                        # refusals, not plottable points (same rule as
                        # sweep_range on the range-table path).
                        if np.isnan(k_nbl) or level is Applicability.REFUSE:
                            nbl_axis.append(None)
                            hbl_axis.append(None)
                        else:
                            nbl_axis.append(k_nbl)
                            hbl_axis.append(float(kr.holing_limit_fps))
                    else:
                        nbl_axis.append(None)
                        hbl_axis.append(None)
                except (ValueError, NotImplementedError):
                    nbl_axis.append(None)
                    hbl_axis.append(None)
            source_label = "KD8 estimator (FF=1.0)"

        ranges_kyd = np.array([r / 1000.0 for r in range_axis])
        v_strike = np.array(v_strike_axis)
        nbl = np.array([v if v is not None else np.nan for v in nbl_axis])
        hbl = np.array([v if v is not None else np.nan for v in hbl_axis])

        self.figure.clear()
        ax = self.figure.add_subplot(111)
        ax.plot(ranges_kyd, v_strike, "r--", label="V_strike", linewidth=1.5)
        ax.plot(ranges_kyd, nbl, "b-", label=f"NBL ({kernel_name})", linewidth=1.5)
        ax.plot(ranges_kyd, hbl, "g-", label=f"HBL ({kernel_name})", linewidth=1.2, alpha=0.8)

        # Find the range at which V_strike crosses NBL (linear interp on the
        # discrete sweep) — this is the "max penetration range" for this plate.
        diff = v_strike - nbl
        cross_text = ""
        if np.any(np.isfinite(diff)):
            for i in range(len(diff) - 1):
                if (np.isfinite(diff[i]) and np.isfinite(diff[i + 1])
                        and diff[i] * diff[i + 1] < 0):
                    frac = diff[i] / (diff[i] - diff[i + 1])
                    cross_kyd = ranges_kyd[i] + frac * (ranges_kyd[i + 1] - ranges_kyd[i])
                    # Word by crossing direction: diff > 0 before the crossing
                    # means the plate is penetrated INSIDE this range and
                    # defeats the shell beyond it (the typical belt case);
                    # the opposite sign means penetration starts beyond it.
                    if diff[i] > 0:
                        direction = "plate penetrated inside this range"
                    else:
                        direction = "plate penetrated beyond this range"
                    cross_text = (
                        f"  •  V_strike = NBL at ~{cross_kyd * 1000:.0f} yd "
                        f"({direction})"
                    )
                    ax.axvline(cross_kyd, color="gray", linestyle=":", alpha=0.6)
                    break

        ax.set_xlabel("Range (kyd)")
        ax.set_ylabel("Velocity (fps)")
        ax.set_title(
            f"{gun.name} / {shell.id} vs {armor.id} ({plate_thickness_in:.1f} in)"
        )
        ax.grid(True, alpha=0.3)
        ax.legend(loc="best")

        if angle_inputs is not None:
            geometry_text = (
                f"  •  Compound angle applied per point: "
                f"{angle_inputs.target_class.value}, "
                f"target angle {angle_inputs.target_angle_deg:.0f}°, "
                f"belt incl {angle_inputs.belt_inclination_deg:+.0f}°"
            )
        else:
            geometry_text = (
                "  •  Expert mode: assumes vertical belt at 90° target angle "
                "(obliquity = AoF)"
            )
        self.title_label.setText(
            f"Penetration vs range: {gun.name} ({shell.id}, {plate_thickness_in:.1f}\" {armor.id})"
            f"  •  Kernel: {kernel_name}  •  V_strike + AoF: {source_label}{cross_text}"
            + geometry_text
        )
        self.canvas.draw_idle()

    @staticmethod
    def _kd_atmosphere_for(nation: str) -> KdAtmosphereModel:
        n = (nation or "").upper()
        if n == "US":
            return KdAtmosphereModel.US_PRE_1945
        if n in ("UK", "BR"):
            return KdAtmosphereModel.BRITISH
        return KdAtmosphereModel.ICAO

    def _build_kernel(self, name: str, armor, shell):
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
