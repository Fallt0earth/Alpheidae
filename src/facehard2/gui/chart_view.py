"""Penetration-vs-range chart tab.

Sweeps the chosen kernel across the gun's range table and plots:
  - V_strike (red, dashed)
  - Naval Limit NBL (blue, solid)
  - Holing Limit HBL (green, solid)

Plate-thickness slider lets the user explore "what plate thickness does NBL
match V_strike at this range" by visual inspection.
"""

from __future__ import annotations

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

from facehard2.ballistics.range_table import sweep_range
from facehard2.calc.de_marre import DeMarreKernel
from facehard2.calc.facehard.kernel import FacehardKernel
from facehard2.calc.kernels import ShotInputs
from facehard2.calc.krupp_allpurpose import KruppAllPurposeKernel
from facehard2.calc.m79apclc import M79APCLCKernel
from facehard2.calc.usn_empirical import UsnEmpiricalKernel
from facehard2.data.registry import RegistryBundle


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
             plate_thickness_in: float, kernel_name: str) -> None:
        gun = self.registry.guns[gun_id]
        shell = next(s for s in gun.shells if s.id == shell_id)
        armor = self.registry.armors[armor_id]
        rt = next(iter(self.registry.range_tables_for(gun_id, shell_id)), None)
        if rt is None:
            self.title_label.setText(f"No range table available for {gun_id} / {shell_id}.")
            self.figure.clear()
            self.canvas.draw_idle()
            return

        kernel = self._build_kernel(kernel_name, armor, shell)

        # Sweep at 50 evenly-spaced ranges across the table
        rmin = rt.rows[0].range_yd
        rmax = rt.rows[-1].range_yd
        ranges = np.linspace(rmin, rmax, 50)

        def _build_inputs(lkp):
            return ShotInputs(
                projectile_diameter_in=gun.caliber_in,
                projectile_weight_lb=shell.weight_lb,
                projectile_body_weight_lb=shell.body_weight_lb,
                striking_velocity_fps=lkp.vstrike_fps,
                obliquity_deg=lkp.aof_deg,  # belt impact, broadside, no other angle
                plate_thickness_in=plate_thickness_in,
                armor=armor,
                shell=shell,
            )

        points = sweep_range(rt, ranges, _build_inputs, kernel.compute)

        ranges_kyd = np.array([p.range_yd / 1000.0 for p in points])
        v_strike = np.array([p.vstrike_fps for p in points])
        nbl = np.array([p.nbl_fps if p.nbl_fps is not None else np.nan for p in points])
        hbl = np.array([p.hbl_fps if p.hbl_fps is not None else np.nan for p in points])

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
                    cross_text = (
                        f"  •  V_strike = NBL at ~{cross_kyd * 1000:.0f} yd "
                        f"(plate just barely penetrated beyond this range)"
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

        self.title_label.setText(
            f"Penetration vs range: {gun.name} ({shell.id}, {plate_thickness_in:.1f}\" {armor.id})"
            f"  •  Kernel: {kernel_name}{cross_text}"
        )
        self.canvas.draw_idle()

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
