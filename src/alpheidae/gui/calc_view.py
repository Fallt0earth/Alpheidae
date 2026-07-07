"""Calculation tab — inputs on the left, result + audit + citations on the right.

Inputs:
  - Gun & shell selectors (populated from registry)
  - Muzzle velocity radio (new gun / avg gun / supercharge / manual)
  - Range with V_strike + AoF auto-fill from the range table; manual override toggle
  - Armor selector + plate thickness
  - Compound-angle inputs: detailed (9 fields) or expert (theta_v / theta_h) toggle
  - Kernel selector (FACEHARD / M79APCLC / De Marre / Krupp / USN Empirical)
  - Calculate button
  - Plot vs Range button (signals MainWindow to switch to chart tab)

Result:
  - Naval Limit + bracket
  - Holing Limit + bracket
  - V_strike, % NBL/HBL, penetration verdict
  - Red banner if BoundedResult (unsourced PQF)

Audit trail (read-only QTextEdit) + Citations list with clickable URLs.
"""

from __future__ import annotations

import math
from dataclasses import replace as dc_replace
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDesktopServices, QFont, QTextCursor
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from alpheidae import __version__ as _ALPHEIDAE_VERSION
from alpheidae.ballistics.kd import (
    AtmosphereModel as KdAtmosphereModel,
)
from alpheidae.ballistics.kd import (
    FiringConditions as KdFiringConditions,
)
from alpheidae.ballistics.kd import (
    Projectile as KdProjectile,
)
from alpheidae.ballistics.kd import (
    integrate_trajectory as kd_integrate,
)
from alpheidae.ballistics.kd import (
    load_drag_table as kd_load,
)
from alpheidae.ballistics.kd import (
    solve_qe_for_range as kd_solve_qe,
)
from alpheidae.ballistics.kd.form_factor import FormFactorOutOfRange as KdOutOfRange
from alpheidae.ballistics.range_table import BallisticLookup, RangeTableMiss, lookup
from alpheidae.calc.de_marre import DeMarreKernel
from alpheidae.calc.facehard.armor_info import FH80ArmorIndex
from alpheidae.calc.facehard.damage import (
    DamageInputs,
    DamageOutputs,
    compute_facehard_damage,
)
from alpheidae.calc.facehard.kernel import FacehardKernel
from alpheidae.calc.facehard.nbl_pipeline import (
    FacehardInputs,
    compute_facehard_nbl_hbl,
)
from alpheidae.calc.kernels import PenetrationKernel, ShotInputs
from alpheidae.calc.krupp_allpurpose import KruppAllPurposeKernel
from alpheidae.calc.m79apclc import M79APCLCKernel
from alpheidae.calc.result import Applicability, BoundedResult, Result
from alpheidae.calc.uncertainty import (
    compute_bounded_via_neighbors,
    compute_with_full_bracket,
)
from alpheidae.calc.usn_empirical import UsnEmpiricalKernel
from alpheidae.data.models import Armor, ArmorType, Gun, Shell
from alpheidae.data.registry import RegistryBundle
from alpheidae.geometry.compound_angle import (
    DetailedAngleInputs,
    TargetClass,
    expert_obliquity,
    reduce_to_net_obliquity,
)


KERNEL_NAMES = ("FACEHARD", "M79APCLC", "De Marre", "Krupp All-Purpose", "USN Empirical")


def _audit_header_lines() -> list[str]:
    """Single-source-of-truth banner stamped at the top of every audit dump.

    Carrying the running app version in the audit means screenshots emailed
    by the historian are self-identifying: we can tell at a glance which
    build produced a number, which is useful when calibrations change.
    """
    return [
        f"Alpheidae v{_ALPHEIDAE_VERSION}",
        "=" * 50,
    ]


class CalcView(QWidget):
    plot_requested = Signal(str, str, str, float, str, object, bool, object)
    """Args: gun_id, shell_id, armor_id, plate_thickness_in, kernel_name,
    mv_fps (float | None), use_kd_estimator (bool).

    Last two args added in the v1.7 KD-fallback wiring so the chart can
    drive its sweep from the Jurens KD8 trajectory integrator when no
    range table covers the gun. mv_fps is None if neither preset nor
    manual MV is set."""

    bearing_sweep_requested = Signal(object)
    """Args: BearingSweepRequest. v1.6 historian-feedback wind-rose chart."""

    damage_computed = Signal(object, object)
    """Emitted on every successful FACEHARD calculation. Args: (DamageOutputs,
    context_dict). The damage tab subscribes and renders. Emitted with
    (None, reason_str) to signal an empty/cleared state."""

    m79_post_impact_computed = Signal(object, object)
    """Emitted on every successful M79APCLC calculation. Args:
    (intermediates_dict, context_dict). The damage tab subscribes and
    renders the M79APCLC post-impact pane (BFPEN, EX/DF, VR, energy
    density). v1.6 Item 7 follow-on."""

    damage_unavailable = Signal(str)
    """Emitted when post-impact cannot be rendered (kernel without
    post-impact analytics — De Marre / Krupp / USN Empirical — or a
    refused / bounded result). Carries a human-readable reason."""

    def __init__(self, registry: RegistryBundle):
        super().__init__()
        self.registry = registry

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._build_input_pane())
        splitter.addWidget(self._build_result_pane())
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(splitter)

        self._refresh_shell_choices()
        self._refresh_range_table_lookup()

    # --- Registry hot-reload (Item 10c) -------------------------------------

    def replace_registry(self, registry: RegistryBundle) -> None:
        """Rebuild gun + armor dropdowns from a new registry.

        Called by MainWindow after Add Gun / Add Armor / Reload Data so user
        entries appear in the dropdowns without an app restart. User-origin
        entries are flagged with a `(user)` suffix.
        """
        self.registry = registry
        # Preserve current selections so a save/reload doesn't reset the form.
        prev_gun = self.gun_combo.currentData()
        prev_armor = self.armor_combo.currentData()
        self.gun_combo.blockSignals(True)
        self.gun_combo.clear()
        for gun_id, gun in sorted(self.registry.guns.items()):
            label = f"{gun.nation} — {gun.name} ({gun.year_introduced or '?'})"
            if registry.is_user_gun(gun_id):
                label += "  (user)"
            self.gun_combo.addItem(label, gun_id)
        if prev_gun:
            idx = self.gun_combo.findData(prev_gun)
            if idx >= 0:
                self.gun_combo.setCurrentIndex(idx)
        self.gun_combo.blockSignals(False)

        self.armor_combo.blockSignals(True)
        self.armor_combo.clear()
        for armor_id, armor in sorted(self.registry.armors.items()):
            label = f"{armor.nation} — {armor.name}"
            if armor.pqf_facehard and not armor.pqf_facehard.is_sourced:
                label = "⚠ " + label + " (PQF unsourced)"
            elif armor.pqf_m79apclc and not armor.pqf_m79apclc.is_sourced:
                label = "⚠ " + label + " (PQF unsourced)"
            if registry.is_user_armor(armor_id):
                label += "  (user)"
            self.armor_combo.addItem(label, armor_id)
        if prev_armor:
            idx = self.armor_combo.findData(prev_armor)
            if idx >= 0:
                self.armor_combo.setCurrentIndex(idx)
        self.armor_combo.blockSignals(False)

        self._refresh_shell_choices()
        self._refresh_range_table_lookup()

    # --- Input pane ----------------------------------------------------------

    def _build_input_pane(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        # --- Gun + Shell --------------------------------------------------
        gun_box = QGroupBox("Gun and Projectile")
        gun_form = QFormLayout(gun_box)
        self.gun_combo = QComboBox()
        # Same label format as replace_registry() — including the "(user)"
        # suffix, so entries don't get relabeled by the first F5 reload.
        for gun_id, gun in sorted(self.registry.guns.items()):
            label = f"{gun.nation} — {gun.name} ({gun.year_introduced or '?'})"
            if self.registry.is_user_gun(gun_id):
                label += "  (user)"
            self.gun_combo.addItem(label, gun_id)
        self.gun_combo.currentIndexChanged.connect(self._refresh_shell_choices)
        gun_form.addRow("Gun:", self.gun_combo)

        self.shell_combo = QComboBox()
        self.shell_combo.currentIndexChanged.connect(self._refresh_range_table_lookup)
        gun_form.addRow("Shell:", self.shell_combo)

        # MV radios
        mv_row = QWidget()
        mv_layout = QHBoxLayout(mv_row)
        mv_layout.setContentsMargins(0, 0, 0, 0)
        self.mv_radio_new = QRadioButton("new gun")
        self.mv_radio_avg = QRadioButton("avg gun")
        self.mv_radio_super = QRadioButton("supercharge")
        self.mv_radio_manual = QRadioButton("manual:")
        self.mv_radio_new.setChecked(True)
        self.mv_manual = QDoubleSpinBox()
        self.mv_manual.setRange(100.0, 4000.0)
        self.mv_manual.setSuffix(" fps")
        self.mv_manual.setValue(2500.0)
        for w in (self.mv_radio_new, self.mv_radio_avg, self.mv_radio_super,
                  self.mv_radio_manual, self.mv_manual):
            mv_layout.addWidget(w)
        self.mv_group = QButtonGroup()
        for rb in (self.mv_radio_new, self.mv_radio_avg,
                   self.mv_radio_super, self.mv_radio_manual):
            self.mv_group.addButton(rb)
        self.mv_group.buttonClicked.connect(self._refresh_range_table_lookup)
        gun_form.addRow("MV:", mv_row)
        layout.addWidget(gun_box)

        # --- Range / V_strike / AoF -----------------------------------------
        range_box = QGroupBox("Range / Striking Velocity / Angle of Fall")
        range_form = QFormLayout(range_box)
        self.range_spin = QDoubleSpinBox()
        self.range_spin.setRange(0.0, 60000.0)
        self.range_spin.setSuffix(" yd")
        self.range_spin.setValue(20000.0)
        self.range_spin.setSingleStep(1000.0)
        self.range_spin.valueChanged.connect(self._refresh_range_table_lookup)
        range_form.addRow("Range:", self.range_spin)

        self.vstrike_label = QLabel("(no range table)")
        range_form.addRow("V_strike (auto):", self.vstrike_label)
        self.aof_label = QLabel("(no range table)")
        range_form.addRow("AoF (auto):", self.aof_label)

        # v1.7 Item 1: KD-table fallback estimator. Active only when the
        # range-table interp returns a miss AND this box is on. Hardcoded
        # defaults (KD8 / FF=1.0 / atmosphere-by-nation) for v1.7; per-shell
        # form factors live as a future-cycle YAML schema addition.
        self.kd_estimate_check = QCheckBox(
            "Estimate AoF + V_strike via KD-table when range table absent"
        )
        self.kd_estimate_check.setToolTip(
            "Falls back to a Jurens-1984 KD8 trajectory integration when no "
            "range table covers the requested range. Empirical error band "
            "(see Docs/v1.7-kd-validation-report.txt): median ~5% V_strike / "
            "~0.85° AoF with default FF=1.0; ~2% V_strike / ~0.3° AoF when "
            "a per-shell form factor is fitted to a primary range table."
        )
        self.kd_estimate_check.toggled.connect(self._refresh_range_table_lookup)
        range_form.addRow(self.kd_estimate_check)

        self.override_check = QCheckBox("Override V_strike & AoF (manual entry)")
        self.override_check.toggled.connect(self._on_override_toggled)
        range_form.addRow(self.override_check)

        self.vstrike_manual = QDoubleSpinBox()
        self.vstrike_manual.setRange(50.0, 4000.0)
        self.vstrike_manual.setSuffix(" fps")
        self.vstrike_manual.setValue(1740.0)
        self.vstrike_manual.setEnabled(False)
        range_form.addRow("V_strike (manual):", self.vstrike_manual)

        self.aof_manual = QDoubleSpinBox()
        self.aof_manual.setRange(0.0, 89.0)
        self.aof_manual.setSuffix(" °")
        self.aof_manual.setSingleStep(0.5)
        self.aof_manual.setValue(14.92)
        self.aof_manual.setEnabled(False)
        range_form.addRow("AoF (manual):", self.aof_manual)
        layout.addWidget(range_box)

        # --- Armor / thickness ---------------------------------------------
        armor_box = QGroupBox("Armor")
        armor_form = QFormLayout(armor_box)
        self.armor_combo = QComboBox()
        for armor_id, armor in sorted(self.registry.armors.items()):
            label = f"{armor.nation} — {armor.name}"
            if armor.pqf_facehard and not armor.pqf_facehard.is_sourced:
                label = "⚠ " + label + " (PQF unsourced)"
            elif armor.pqf_m79apclc and not armor.pqf_m79apclc.is_sourced:
                label = "⚠ " + label + " (PQF unsourced)"
            if self.registry.is_user_armor(armor_id):
                label += "  (user)"
            self.armor_combo.addItem(label, armor_id)
        armor_form.addRow("Armor:", self.armor_combo)

        self.thickness_spin = QDoubleSpinBox()
        self.thickness_spin.setRange(0.1, 50.0)
        self.thickness_spin.setSuffix(" in")
        self.thickness_spin.setSingleStep(0.5)
        self.thickness_spin.setValue(12.0)
        armor_form.addRow("Thickness:", self.thickness_spin)
        layout.addWidget(armor_box)

        # --- Compound angle: detailed/expert toggle ------------------------
        angle_box = QGroupBox("Compound Angle of Impact")
        angle_layout = QVBoxLayout(angle_box)
        toggle_row = QHBoxLayout()
        self.detailed_radio = QRadioButton("Detailed (auto-compose θ_v, θ_h)")
        self.expert_radio = QRadioButton("Expert (raw θ_v, θ_h)")
        self.detailed_radio.setChecked(True)
        self.detailed_radio.toggled.connect(self._on_angle_mode_toggled)
        toggle_row.addWidget(self.detailed_radio)
        toggle_row.addWidget(self.expert_radio)
        toggle_row.addStretch()
        angle_layout.addLayout(toggle_row)

        self.angle_stack = QStackedWidget()
        self.angle_stack.addWidget(self._build_detailed_angle_panel())
        self.angle_stack.addWidget(self._build_expert_angle_panel())
        angle_layout.addWidget(self.angle_stack)
        layout.addWidget(angle_box)

        # --- Kernel selector + buttons -------------------------------------
        kernel_box = QGroupBox("Calculation")
        kernel_form = QFormLayout(kernel_box)
        self.kernel_combo = QComboBox()
        for k in KERNEL_NAMES:
            self.kernel_combo.addItem(k)
        kernel_form.addRow("Kernel:", self.kernel_combo)

        # CAPHDLOSS exposure (cut corner #4 sub-item, v1.6).
        # Active only when the projectile carries CAPHD=2 (JP Type 91 family,
        # JP proj 9-10). Models the diving-shell case from Pearl Harbor /
        # Force Z where the AP cap was deliberately designed to come off on
        # water entry.
        self.caphd_removed_check = QCheckBox(
            "AP cap removed (diving shell — JP Type 91 only)"
        )
        self.caphd_removed_check.setToolTip(
            "When the projectile carries the JP Type 91 cap-head flag (CAPHD=2; "
            "JP proj 9-10 in projectile_data.py), checking this box subtracts "
            "CAPHDLOSS = 0.045·cos²(2·(OB-45°)) from PLM and PDM, modeling "
            "the diving-shell water-entry cap-loss case (Pearl Harbor, Force Z). "
            "On other projectiles this flag is silently ignored."
        )
        kernel_form.addRow(self.caphd_removed_check)

        # CURV exposure (cut corner remainder, v1.6).
        # Curved-plate rule (FH80MAIN.BAS:226-230): turret faces, cylindrical
        # barbettes, dome-shaped armor. Activates the body-damage-suppression
        # branch in the FACEHARD damage chain (CRVRL=1 path).
        self.curved_plate_check = QCheckBox(
            "Strongly curved plate (turret face / cylinder / dome)"
        )
        self.curved_plate_check.setToolTip(
            "When the impact target is a strongly curved surface — turret face, "
            "barbette cylinder, dome — this activates FACEHARD's curved-plate "
            "rule (BAS:226-230, 978-979). Effect: at OB > 45° against non-"
            "shatter-resistant projectiles (SHATRES < 2), body damage is "
            "suppressed because the projectile glances away rather than "
            "transmitting full energy. Other kernels ignore this flag."
        )
        kernel_form.addRow(self.curved_plate_check)

        # ARMORBACK exposure (cut corner remainder, v1.6).
        # Backing materials behind the face-hardened plate. Adds to TEFF
        # (penetration thickness) without modifying projectile damage.
        # Group is checkable — unchecked = no backing (default).
        self.backing_group = QGroupBox("Armor backing (FACEHARD only)")
        self.backing_group.setCheckable(True)
        self.backing_group.setChecked(False)
        self.backing_group.setToolTip(
            "FH80 ARMORBACK chain (BAS:241-263). Wood/cement/metal layers "
            "behind the plate add to effective penetration thickness only — "
            "they do NOT affect projectile damage. Wood is ~100x weaker than "
            "the face plate per inch; cement ~25x weaker; metal uses De "
            "Marre's spaced-armor formula. Other kernels ignore."
        )
        backing_form = QFormLayout(self.backing_group)
        self.backing_wood_spin = QDoubleSpinBox()
        self.backing_wood_spin.setRange(0.0, 50.0)
        self.backing_wood_spin.setSingleStep(0.5)
        self.backing_wood_spin.setSuffix(" in")
        backing_form.addRow("Wood:", self.backing_wood_spin)
        self.backing_cement_spin = QDoubleSpinBox()
        self.backing_cement_spin.setRange(0.0, 30.0)
        self.backing_cement_spin.setSingleStep(0.5)
        self.backing_cement_spin.setSuffix(" in")
        backing_form.addRow("Cement:", self.backing_cement_spin)
        self.backing_metal_spin = QDoubleSpinBox()
        self.backing_metal_spin.setRange(0.0, 12.0)
        self.backing_metal_spin.setSingleStep(0.25)
        self.backing_metal_spin.setSuffix(" in")
        backing_form.addRow("Metal (total):", self.backing_metal_spin)
        self.backing_metal_type_combo = QComboBox()
        self.backing_metal_type_combo.addItems([
            "1. Wrought Iron (Q=0.6)",
            "2. Mild Steel WWI (Q=0.7)",
            "3. HT/Nickel Steel (Q=0.8)",
            "4. Post-WWI HT / Ducol (Q=0.9)",
            "5. STS / Krupp grade (Q=1.0)",
        ])
        self.backing_metal_type_combo.setCurrentIndex(4)  # default STS
        backing_form.addRow("Metal type:", self.backing_metal_type_combo)
        self.backing_num_plates_spin = QSpinBox()
        self.backing_num_plates_spin.setRange(1, 8)
        self.backing_num_plates_spin.setValue(1)
        backing_form.addRow("Plates:", self.backing_num_plates_spin)
        kernel_form.addRow(self.backing_group)

        self.calc_button = QPushButton("Calculate")
        self.calc_button.clicked.connect(self.calculate)
        bf = self.calc_button.font()
        bf.setBold(True)
        self.calc_button.setFont(bf)
        kernel_form.addRow(self.calc_button)

        self.plot_button = QPushButton("Plot vs Range →")
        self.plot_button.clicked.connect(self._on_plot_clicked)
        kernel_form.addRow(self.plot_button)

        self.sweep_button = QPushButton("Sweep all bearings →")
        self.sweep_button.setToolTip(
            "Run the kernel across all relative bearings 0..360° and display "
            "as a polar wind-rose chart with a per-bearing table."
        )
        self.sweep_button.clicked.connect(self._on_sweep_clicked)
        kernel_form.addRow(self.sweep_button)

        layout.addWidget(kernel_box)
        layout.addStretch()

        scroll.setWidget(body)
        return scroll

    def _build_detailed_angle_panel(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setContentsMargins(0, 0, 0, 0)

        def _spin(min_v, max_v, init=0.0, step=1.0, suffix=" °"):
            sb = QDoubleSpinBox()
            sb.setRange(min_v, max_v)
            sb.setValue(init)
            sb.setSingleStep(step)
            sb.setSuffix(suffix)
            return sb

        self.aof_detailed = _spin(0.0, 89.0, 14.92, 0.5)
        self.aof_detailed.setToolTip("Angle of fall (auto-filled from range table; can be overridden above)")
        form.addRow("Angle of fall:", self.aof_detailed)
        self.belt_inc = _spin(-30.0, 30.0, 0.0, 1.0)
        self.belt_inc.setToolTip(
            "Belt inclination from vertical: + = top edge tilted TOWARD the "
            "firer, adds to angle of fall (Iowa = +19, Yamato = +20). "
            "Use negative for a plate whose top leans away (e.g. sloped-back "
            "turret face)."
        )
        form.addRow("Belt inclination:", self.belt_inc)
        self.deck_inc = _spin(-30.0, 30.0, 0.0, 1.0)
        self.deck_inc.setToolTip("Deck inclination: + = sloped down toward outboard")
        form.addRow("Deck inclination:", self.deck_inc)
        self.target_pitch = _spin(-15.0, 15.0, 0.0, 0.5)
        self.target_pitch.setToolTip("Target ship pitch: + = bow up")
        form.addRow("Target pitch:", self.target_pitch)
        self.target_heel = _spin(-30.0, 30.0, 0.0, 0.5)
        self.target_heel.setToolTip("Target ship heel: + = top of struck side toward firer")
        form.addRow("Target heel:", self.target_heel)
        self.target_angle = _spin(0.0, 180.0, 90.0, 5.0)
        self.target_angle.setToolTip("US convention: 90° = perfect broadside (0° horizontal obliquity)")
        form.addRow("Target angle:", self.target_angle)
        self.yaw_spin = _spin(-15.0, 15.0, 0.0, 0.5)
        self.yaw_spin.setToolTip("Projectile yaw (signed). Merged into θ_h at half magnitude per Okun's rule.")
        form.addRow("Yaw:", self.yaw_spin)
        self.flare_spin = _spin(-30.0, 30.0, 0.0, 1.0)
        self.flare_spin.setToolTip("Hull flare angle (e.g. forward-of-midship): + adds to θ_h")
        form.addRow("Hull flare:", self.flare_spin)

        self.target_class_combo = QComboBox()
        for tc in TargetClass:
            self.target_class_combo.addItem(tc.value, tc)
        form.addRow("Target plate class:", self.target_class_combo)
        return w

    def _build_expert_angle_panel(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setContentsMargins(0, 0, 0, 0)
        self.theta_v_spin = QDoubleSpinBox()
        self.theta_v_spin.setRange(0.0, 89.0)
        self.theta_v_spin.setSuffix(" ° from-normal")
        form.addRow("θ_v:", self.theta_v_spin)
        self.theta_h_spin = QDoubleSpinBox()
        self.theta_h_spin.setRange(0.0, 89.0)
        self.theta_h_spin.setSuffix(" ° from-normal")
        form.addRow("θ_h:", self.theta_h_spin)
        return w

    def _on_angle_mode_toggled(self, _checked: bool) -> None:
        self.angle_stack.setCurrentIndex(0 if self.detailed_radio.isChecked() else 1)

    # --- Result pane ---------------------------------------------------------

    def _build_result_pane(self) -> QWidget:
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 8, 8, 8)

        self.banner = QLabel("")
        self.banner.setStyleSheet(
            "background:#fee; color:#900; border:1px solid #c66; "
            "padding:8px; font-weight:bold;"
        )
        self.banner.setWordWrap(True)
        self.banner.setVisible(False)
        layout.addWidget(self.banner)

        # Result summary
        result_box = QGroupBox("Result")
        rform = QFormLayout(result_box)
        self.result_nbl = QLabel("—")
        self.result_nbl_bracket = QLabel("—")
        self.result_hbl = QLabel("—")
        self.result_hbl_bracket = QLabel("—")
        self.result_vstrike = QLabel("—")
        self.result_pct = QLabel("—")
        self.result_verdict = QLabel("—")
        font_bold = self.result_verdict.font()
        font_bold.setBold(True)
        self.result_verdict.setFont(font_bold)
        rform.addRow("Naval Limit (NBL):", self.result_nbl)
        rform.addRow("  bracket:", self.result_nbl_bracket)
        rform.addRow("Holing Limit (HBL):", self.result_hbl)
        rform.addRow("  bracket:", self.result_hbl_bracket)
        rform.addRow("V_strike:", self.result_vstrike)
        rform.addRow("% of NBL/HBL:", self.result_pct)
        rform.addRow("Penetration:", self.result_verdict)
        layout.addWidget(result_box)

        # Audit trail
        audit_box = QGroupBox("Audit Trail")
        audit_layout = QVBoxLayout(audit_box)
        self.audit_text = QTextEdit()
        self.audit_text.setReadOnly(True)
        f = QFont("Consolas, Courier New, monospace")
        f.setStyleHint(QFont.StyleHint.Monospace)
        self.audit_text.setFont(f)
        audit_layout.addWidget(self.audit_text)
        copy_btn = QPushButton("Copy audit trail")
        copy_btn.clicked.connect(lambda: self.audit_text.selectAll() or self.audit_text.copy())
        audit_layout.addWidget(copy_btn)
        layout.addWidget(audit_box, stretch=1)

        # Citations
        cite_box = QGroupBox("Citations")
        cite_layout = QVBoxLayout(cite_box)
        self.citations_label = QLabel("(no calculation yet)")
        self.citations_label.setTextFormat(Qt.TextFormat.RichText)
        self.citations_label.setOpenExternalLinks(True)
        self.citations_label.setWordWrap(True)
        cite_layout.addWidget(self.citations_label)
        layout.addWidget(cite_box)

        return body

    # --- Helpers --------------------------------------------------------------

    def _current_gun(self) -> Gun | None:
        gun_id = self.gun_combo.currentData()
        return self.registry.guns.get(gun_id)

    def _current_shell(self) -> Shell | None:
        gun = self._current_gun()
        shell_id = self.shell_combo.currentData()
        if gun is None or shell_id is None:
            return None
        for s in gun.shells:
            if s.id == shell_id:
                return s
        return None

    def _current_armor(self) -> Armor | None:
        return self.registry.armors.get(self.armor_combo.currentData())

    def _refresh_shell_choices(self) -> None:
        gun = self._current_gun()
        prev_shell = self.shell_combo.currentData()
        self.shell_combo.clear()
        if gun is None:
            return
        for s in gun.shells:
            label = f"{s.id} — {s.type.value} {s.weight_lb:.0f} lb"
            self.shell_combo.addItem(label, s.id)
        # Preserve the selected shell across registry reloads (F5) — without
        # this the combo silently resets to the gun's first shell.
        if prev_shell:
            idx = self.shell_combo.findData(prev_shell)
            if idx >= 0:
                self.shell_combo.setCurrentIndex(idx)
        self._refresh_range_table_lookup()

    def _on_override_toggled(self, on: bool) -> None:
        self.vstrike_manual.setEnabled(on)
        self.aof_manual.setEnabled(on)
        self._refresh_range_table_lookup()

    def _selected_mv_fps(self) -> float | None:
        shell = self._current_shell()
        if shell is None:
            return None
        if self.mv_radio_new.isChecked():
            return shell.new_gun_mv_fps
        if self.mv_radio_avg.isChecked():
            return shell.avg_gun_mv_fps
        if self.mv_radio_super.isChecked():
            return shell.supercharge_mv_fps
        return float(self.mv_manual.value())

    def _refresh_range_table_lookup(self) -> None:
        """Look up V_strike & AoF from the matching range table (if available).

        Fallback chain: manual override > range table > KD-estimator (if box
        on) > "(use Override above)".
        """
        if self.override_check.isChecked():
            self.vstrike_label.setText("(manual override)")
            self.aof_label.setText("(manual override)")
            # Mirror the manual AoF into the detailed-angle spinbox so the
            # two panes agree (calculate() uses the manual value directly).
            self.aof_detailed.setValue(float(self.aof_manual.value()))
            return
        gun = self._current_gun()
        shell = self._current_shell()
        if gun is None or shell is None:
            self.vstrike_label.setText("—")
            self.aof_label.setText("—")
            return
        last_miss: RangeTableMiss | None = None
        for rt in self.registry.range_tables_for(gun.id, shell.id):
            res = lookup(rt, float(self.range_spin.value()))
            if isinstance(res, BallisticLookup):
                self.vstrike_label.setText(f"{res.vstrike_fps:.0f} fps  ({res.interpolation})")
                self.aof_label.setText(f"{res.aof_deg:.2f}°")
                # Mirror into the detailed-angle AoF spinbox
                self.aof_detailed.setValue(res.aof_deg)
                return
            if isinstance(res, RangeTableMiss):
                # Another table for the same gun/shell may still cover this
                # range (user-added tables) — keep trying.
                last_miss = res
        if last_miss is not None:
            if self.kd_estimate_check.isChecked():
                self._try_kd_estimator_into_labels(gun, shell)
            else:
                self.vstrike_label.setText(f"(out of range table: {last_miss.reason})")
                self.aof_label.setText("—")
            return
        # No range table at all
        if self.kd_estimate_check.isChecked():
            self._try_kd_estimator_into_labels(gun, shell)
        else:
            self.vstrike_label.setText("(no range table for this gun/shell)")
            self.aof_label.setText("(use Override above)")

    def _try_kd_estimator_into_labels(self, gun: Gun, shell: Shell) -> None:
        """Try the KD estimator and write into the auto-fill labels."""
        est, est_audit = self._estimate_v_aof_via_kd(gun, shell)
        if est is None:
            reason = est_audit[-1] if est_audit else "KD estimator refused"
            self.vstrike_label.setText("(KD estimator refused)")
            self.vstrike_label.setToolTip(reason)
            self.aof_label.setText("—")
            self.aof_label.setToolTip(reason)
            return
        v_fps, aof_deg = est
        self.vstrike_label.setText(f"{v_fps:.0f} fps  (KD8 estimate)")
        self.vstrike_label.setToolTip("")
        self.aof_label.setText(f"{aof_deg:.2f}°  (KD8 estimate)")
        self.aof_label.setToolTip("")
        self.aof_detailed.setValue(aof_deg)

    # --- Calculate ----------------------------------------------------------

    def calculate(self) -> None:
        gun = self._current_gun()
        shell = self._current_shell()
        armor = self._current_armor()
        if not (gun and shell and armor):
            self.audit_text.setPlainText(
                "\n".join(_audit_header_lines() + ["Select gun, shell, and armor first."])
            )
            return

        # 1) Resolve V_strike and AoF (manual override or from range table)
        v_strike, aof, v_audit = self._resolve_v_and_aof(gun, shell)
        if v_strike is None:
            self.audit_text.setPlainText("\n".join(_audit_header_lines() + v_audit))
            return

        # 2) Reduce compound angle
        if self.detailed_radio.isChecked():
            # With manual override on, the override AoF is authoritative —
            # never the detailed spinbox (which may hold a stale auto-filled
            # value). Without override, the detailed spinbox is the visible,
            # user-tunable AoF, kept mirrored by the resolution paths. (A
            # truthiness test here would also silently discard a deliberate
            # 0° flat-trajectory entry.)
            if self.override_check.isChecked():
                aof_for_reduction = aof
            else:
                aof_for_reduction = float(self.aof_detailed.value())
            angle_inputs = DetailedAngleInputs(
                angle_of_fall_deg=aof_for_reduction,
                belt_inclination_deg=float(self.belt_inc.value()),
                deck_inclination_deg=float(self.deck_inc.value()),
                target_pitch_deg=float(self.target_pitch.value()),
                target_heel_deg=float(self.target_heel.value()),
                target_angle_deg=float(self.target_angle.value()),
                yaw_deg=float(self.yaw_spin.value()),
                hull_flare_deg=float(self.flare_spin.value()),
                target_class=self.target_class_combo.currentData(),
            )
            obliquity_breakdown = reduce_to_net_obliquity(angle_inputs)
        else:
            obliquity_breakdown = expert_obliquity(
                float(self.theta_v_spin.value()),
                float(self.theta_h_spin.value()),
            )

        # 3) Build ShotInputs
        inp = ShotInputs(
            projectile_diameter_in=gun.caliber_in,
            projectile_weight_lb=shell.weight_lb,
            projectile_body_weight_lb=shell.body_weight_lb,
            striking_velocity_fps=v_strike,
            obliquity_deg=obliquity_breakdown.theta_net_deg,
            plate_thickness_in=float(self.thickness_spin.value()),
            armor=armor,
            shell=shell,
            obliquity_breakdown=obliquity_breakdown,
            caphd_removed=self.caphd_removed_check.isChecked(),
            curved_plate=self.curved_plate_check.isChecked(),
            backing_wood_in=(
                self.backing_wood_spin.value()
                if self.backing_group.isChecked() else 0.0
            ),
            backing_cement_in=(
                self.backing_cement_spin.value()
                if self.backing_group.isChecked() else 0.0
            ),
            backing_metal_total_in=(
                self.backing_metal_spin.value()
                if self.backing_group.isChecked() else 0.0
            ),
            backing_metal_type=self.backing_metal_type_combo.currentIndex() + 1,
            backing_num_plates=self.backing_num_plates_spin.value(),
        )

        # 4) Pick kernel
        kernel = self._build_kernel(armor, shell)

        # 5) Compute (with full ±V±Ob bracket; route to bounded if unsourced)
        result = self._dispatch_compute(kernel, inp, armor)

        # 6) Render
        self._render_result(result, obliquity_breakdown, v_audit)

        # 7) FACEHARD-only: compute damage state and emit for the Damage tab.
        self._maybe_emit_damage(result, inp, armor, gun, shell)

    def _resolve_v_and_aof(self, gun: Gun, shell: Shell) -> tuple[float | None, float, list[str]]:
        audit: list[str] = []
        if self.override_check.isChecked():
            audit.append(f"Manual override: V_strike={self.vstrike_manual.value():.0f} fps, "
                         f"AoF={self.aof_manual.value():.2f}°")
            return float(self.vstrike_manual.value()), float(self.aof_manual.value()), audit

        any_miss = False
        for rt in self.registry.range_tables_for(gun.id, shell.id):
            res = lookup(rt, float(self.range_spin.value()))
            if isinstance(res, BallisticLookup):
                audit.append(f"Range table {rt.id!r} @ {res.range_yd:.0f} yd "
                             f"({res.interpolation}): V={res.vstrike_fps:.0f} fps, "
                             f"AoF={res.aof_deg:.2f}°")
                audit.extend(res.audit)
                return res.vstrike_fps, res.aof_deg, audit
            if isinstance(res, RangeTableMiss):
                # Try remaining tables for the same gun/shell before falling
                # back — a user-added table may cover this range.
                any_miss = True
                audit.append(f"Range table {rt.id!r} miss ({res.reason}).")

        if not any_miss:
            audit.append(f"No range table for {gun.id} / {shell.id}.")
        if self.kd_estimate_check.isChecked():
            est, est_audit = self._estimate_v_aof_via_kd(gun, shell)
            audit.extend(est_audit)
            if est is not None:
                v_fps, aof_deg = est
                return v_fps, aof_deg, audit
            audit.append("KD estimator refused; enable manual override.")
        else:
            audit.append("Tick the KD-estimator box, or enable manual override.")
        return None, 0.0, audit

    # ----- KD-table estimator (v1.7 Item 1) --------------------------------
    #
    # Maps the user's selected (gun, shell, range, MV) onto the Jurens-1984
    # KD8 trajectory integrator. Refuses if shell weight is missing or MV
    # cannot be resolved. Form factor is hard-coded to 1.0 for v1.7 with an
    # honest disclaimer in the audit; per-shell form-factor fields land in
    # a future cycle.

    @staticmethod
    def _kd_atmosphere_for(nation: str) -> KdAtmosphereModel:
        n = (nation or "").upper()
        if n == "US":
            return KdAtmosphereModel.US_PRE_1945
        if n in ("UK", "BR"):
            return KdAtmosphereModel.BRITISH
        return KdAtmosphereModel.ICAO

    def _estimate_v_aof_via_kd(
        self, gun: Gun, shell: Shell
    ) -> tuple[tuple[float, float] | None, list[str]]:
        """Run the KD8 trajectory solver to estimate V_strike + AoF.

        Returns ((v_strike_fps, aof_deg), audit_lines) on success, or
        (None, audit_lines) on refusal — the audit lines always carry the
        reason so callers can surface it instead of discarding it.
        """
        audit: list[str] = []
        mv_fps = self._selected_mv_fps()
        if mv_fps is None or mv_fps <= 0:
            audit.append("KD estimator: muzzle velocity unset for this MV mode.")
            return None, audit
        if shell.weight_kg <= 0 or gun.caliber_mm <= 0:
            audit.append(
                "KD estimator: shell weight or gun caliber missing in registry."
            )
            return None, audit

        target_yd = float(self.range_spin.value())
        target_m = target_yd * 0.9144

        drag_name = "KD8"
        drag = kd_load(drag_name)
        atmos = self._kd_atmosphere_for(gun.nation)
        ff = 1.0  # v1.7 hardcoded default; see follow-on for per-shell library

        proj = KdProjectile(
            mass_kg=shell.weight_kg,
            caliber_mm=gun.caliber_mm,
            form_factor=ff,
            drag_table=drag_name,
        )
        fire_template = KdFiringConditions(
            muzzle_velocity_mps=mv_fps / 3.280839895013123,
            departure_angle_deg=10.0,  # bracket seed; solver picks the answer
            atmosphere=atmos,
        )

        try:
            qe_deg = kd_solve_qe(proj, fire_template, drag, target_m)
        except KdOutOfRange as exc:
            audit.append(f"KD estimator: {exc}")
            return None, audit

        fire = KdFiringConditions(
            muzzle_velocity_mps=fire_template.muzzle_velocity_mps,
            departure_angle_deg=qe_deg,
            atmosphere=atmos,
        )
        traj = kd_integrate(proj, fire, drag)

        audit.append(
            f"KD-table estimate: drag={drag_name}, FF={ff:.2f} (default), "
            f"atmosphere={atmos.value}, MV={mv_fps:.0f} fps."
        )
        audit.append(
            f"  Solved QE = {qe_deg:.2f}°  → "
            f"range {traj.range_yd:.0f} yd, "
            f"V_strike {traj.vstrike_fps:.0f} fps, "
            f"AoF {traj.angle_of_fall_deg:.2f}°, "
            f"ToF {traj.time_of_flight_s:.1f} s, "
            f"max ord {traj.max_ord_ft:.0f} ft."
        )
        audit.append(
            "  Empirical error band measured against the 6 published range tables "
            "with full data (Docs/v1.7-kd-validation-report.txt): "
            "median ~5% V_strike / ~0.85° AoF with default FF=1.0; "
            "median ~2% V_strike / ~0.30° AoF if a per-shell FF is fitted. "
            "Use tools/fit_form_factor.py to fit FF when a primary range table exists."
        )
        return (traj.vstrike_fps, traj.angle_of_fall_deg), audit

    def _build_kernel(self, armor: Armor, shell: Shell) -> PenetrationKernel:
        name = self.kernel_combo.currentText()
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

    def _dispatch_compute(self, kernel: PenetrationKernel, inp: ShotInputs,
                           armor: Armor) -> Result | BoundedResult:
        # Decide which PQF block applies for the unsourced check
        pqf_block = (armor.pqf_facehard if armor.type is ArmorType.FACE_HARDENED
                     else armor.pqf_m79apclc)
        if pqf_block is not None and not pqf_block.is_sourced:
            return compute_bounded_via_neighbors(kernel, inp, self.registry)
        return compute_with_full_bracket(kernel, inp)

    def _render_result(self, result, obliquity_breakdown, prefix_audit: list[str]) -> None:
        if isinstance(result, BoundedResult):
            self.banner.setText(
                "⚠ This armor's plate quality factor is undocumented in the historical "
                "record (Okun §7.5). The bracket below spans the nearest documented "
                "neighbor armors. No central single-value estimate is offered."
            )
            self.banner.setVisible(True)
            self.result_nbl.setText("n/a (bounded)")
            self.result_nbl_bracket.setText(
                f"{result.nbl_low_fps:.0f} – {result.nbl_high_fps:.0f} fps"
                if math.isfinite(result.nbl_low_fps) else "(could not bound)"
            )
            self.result_hbl.setText("n/a (bounded)")
            self.result_hbl_bracket.setText(
                f"{result.hbl_low_fps:.0f} – {result.hbl_high_fps:.0f} fps"
                if math.isfinite(result.hbl_low_fps) else "(could not bound)"
            )
            self.result_vstrike.setText(f"{result.striking_velocity_fps:.0f} fps")
            self.result_pct.setText("n/a (bounded)")
            self.result_verdict.setText("INDETERMINATE — see banner above")
            audit_lines = _audit_header_lines() + prefix_audit + result.notes + [result.reason]
        elif (result.applicability.level is Applicability.REFUSE
              or math.isnan(result.naval_limit_fps)):
            # Kernels refuse by returning a NaN Result frame — without this
            # branch the pane would show "nan fps" and an affirmative
            # "Penetration: NO" for a shot the kernel declined to evaluate.
            self.banner.setText(
                f"⚠ Kernel refused this calculation: {result.applicability.message}"
            )
            self.banner.setVisible(True)
            self.result_nbl.setText("—")
            self.result_nbl_bracket.setText("—")
            self.result_hbl.setText("—")
            self.result_hbl_bracket.setText("—")
            self.result_vstrike.setText(f"{result.striking_velocity_fps:.0f} fps")
            self.result_pct.setText("—")
            self.result_verdict.setText(
                f"REFUSED — {result.applicability.message}"
            )
            audit_lines = (
                _audit_header_lines()
                + prefix_audit
                + [f"Kernel: {result.kernel}"]
                + [f"Applicability (refuse): {result.applicability.message}"]
                + result.notes
            )
        else:
            self.banner.setVisible(False)
            self.result_nbl.setText(f"{result.naval_limit_fps:.0f} fps")
            self.result_nbl_bracket.setText(
                f"{result.bracket.nbl_low_fps:.0f} – {result.bracket.nbl_high_fps:.0f} fps "
                f"  ({', '.join(result.bracket.perturbations)})"
            )
            self.result_hbl.setText(f"{result.holing_limit_fps:.0f} fps")
            self.result_hbl_bracket.setText(
                f"{result.bracket.hbl_low_fps:.0f} – {result.bracket.hbl_high_fps:.0f} fps"
            )
            self.result_vstrike.setText(f"{result.striking_velocity_fps:.0f} fps")
            self.result_pct.setText(
                f"{result.pct_nbl_of_strike:.1f}% NBL  /  {result.pct_hbl_of_strike:.1f}% HBL"
            )
            verdict = []
            if result.penetrates_nbl:
                verdict.append("YES (full body penetration, NBL)")
            elif result.penetrates_hbl:
                verdict.append("PARTIAL (holes plate, HBL)")
            else:
                verdict.append("NO")
            self.result_verdict.setText("  •  ".join(verdict))
            audit_lines = (
                _audit_header_lines()
                + prefix_audit
                + [f"Compound angle: θ_v={obliquity_breakdown.theta_v_deg:.2f}°, "
                   f"θ_h={obliquity_breakdown.theta_h_deg:.2f}°, "
                   f"θ_net={obliquity_breakdown.theta_net_deg:.2f}°"]
                + obliquity_breakdown.audit_notes
                + [f"Kernel: {result.kernel}"]
                + [f"Formula: {result.formula_used}"]
                + [f"Applicability ({result.applicability.level.value}): "
                   f"{result.applicability.message}" if result.applicability.message else ""]
                + [""]
                + ["--- Intermediate values ---"]
                + [f"  {k} = {v:.6g}" for k, v in result.intermediates.items()
                   if isinstance(v, (int, float))]
                + [""]
                + result.notes
            )

        self.audit_text.setPlainText("\n".join(line for line in audit_lines if line is not None))
        # Update citations
        if result.citations:
            html = "<ul>"
            for c in result.citations:
                if c.url:
                    html += f"<li><a href='{c.url}'>{c.source}</a></li>"
                else:
                    html += f"<li>{c.source}</li>"
            html += "</ul>"
            self.citations_label.setText(html)
        else:
            self.citations_label.setText("(no citations attached)")

    def _maybe_emit_damage(
        self,
        result,
        inp: ShotInputs,
        armor: Armor,
        gun: Gun,
        shell: Shell,
    ) -> None:
        """Route to the right post-impact signal for the Damage tab.

        Three branches:
          1. FACEHARD: run the full damage chain and emit damage_computed.
          2. M79APCLC: emit m79_post_impact_computed with intermediates from
             the kernel's Result.
          3. Other (De Marre / Krupp / USN Empirical) or refused / bounded:
             emit damage_unavailable with a human-readable reason.
        """
        kernel_name = self.kernel_combo.currentText()

        # Refused / bounded short-circuit — applies to every kernel.
        if isinstance(result, BoundedResult):
            self.damage_unavailable.emit(
                "Post-impact not computed for unsourced-PQF (BoundedResult)."
            )
            return
        if isinstance(result, Result) and result.applicability.level is Applicability.REFUSE:
            self.damage_unavailable.emit(
                f"{kernel_name} refused this shot: {result.applicability.message}"
            )
            return

        # M79APCLC branch: post-impact analytics live in result.intermediates.
        if kernel_name == "M79APCLC":
            self._emit_m79_post_impact(result, inp, armor, gun, shell)
            return

        # Other non-FACEHARD kernels — no post-impact analytics available.
        if kernel_name != "FACEHARD":
            self.damage_unavailable.emit(
                f"{kernel_name} kernel does not produce post-impact analytics."
            )
            return

        # FACEHARD branch: requires full FH80 index mapping on shell + armor.
        if (
            shell.fh80_nation_index is None
            or shell.fh80_projectile_index is None
            or armor.fh80_armor_index is None
        ):
            self.damage_unavailable.emit(
                "Shell or armor lacks FH80 indices required for damage."
            )
            return

        try:
            bl = compute_facehard_nbl_hbl(FacehardInputs(
                armor=armor.fh80_armor_index,
                nation=shell.fh80_nation_index,
                projectile_index=shell.fh80_projectile_index,
                plate_thickness_in=inp.plate_thickness_in,
                diameter_in=inp.projectile_diameter_in,
                weight_lb=inp.projectile_weight_lb,
                obliquity_deg=inp.obliquity_deg,
                body_weight_lb=inp.projectile_body_weight_lb,
                striking_velocity_fps=inp.striking_velocity_fps,
                caphd_removed=inp.caphd_removed,
                curved_plate=inp.curved_plate,
                backing_wood_in=inp.backing_wood_in,
                backing_cement_in=inp.backing_cement_in,
                backing_metal_total_in=inp.backing_metal_total_in,
                backing_metal_type=inp.backing_metal_type,
                backing_num_plates=inp.backing_num_plates,
            ))
            armor_idx_enum = FH80ArmorIndex(armor.fh80_armor_index)
            dmg = compute_facehard_damage(
                bl.intermediates,
                DamageInputs(
                    vs_fps=inp.striking_velocity_fps,
                    ob_deg=inp.obliquity_deg,
                    plate_thickness_in=inp.plate_thickness_in,
                    diameter_in=inp.projectile_diameter_in,
                    body_weight_lb=(
                        inp.projectile_body_weight_lb or inp.projectile_weight_lb
                    ),
                    # bl.armor_params carries the runtime ARMORINFO output
                    # (e.g. Harvey THNCHL=1 for UB>75 plates) — the raw
                    # ARMOR_TABLE entry would lose those adjustments.
                    armor=bl.armor_params,
                    armor_idx=int(armor_idx_enum),
                    proj=bl.projectile,
                ),
            )
        except (ValueError, NotImplementedError) as e:
            self.damage_unavailable.emit(
                f"FACEHARD damage chain raised: {e}"
            )
            return

        context = {
            "gun_name": gun.name,
            "shell_id": shell.id,
            "armor_name": armor.name,
            "plate_thickness_in": inp.plate_thickness_in,
            "vs_fps": inp.striking_velocity_fps,
            "ob_deg": inp.obliquity_deg,
            "kernel_audit": list(bl.audit),
        }
        self.damage_computed.emit(dmg, context)

    def _emit_m79_post_impact(
        self,
        result,
        inp: ShotInputs,
        armor: Armor,
        gun: Gun,
        shell: Shell,
    ) -> None:
        """Pull post-impact analytics out of the M79APCLC Result and emit
        them on `m79_post_impact_computed`. v1.6 Item 7 follow-on."""
        if not isinstance(result, Result):
            self.damage_unavailable.emit(
                "M79APCLC produced no Result (refused or bounded)."
            )
            return
        # The kernel populates these intermediates directly (see
        # M79APCLCKernel.compute → return Result(..., intermediates={...})).
        intermediates = dict(result.intermediates)
        context = {
            "gun_name": gun.name,
            "shell_id": shell.id,
            "armor_name": armor.name,
            "plate_thickness_in": inp.plate_thickness_in,
            "vs_fps": inp.striking_velocity_fps,
            "ob_deg": inp.obliquity_deg,
            "nbl_fps": result.naval_limit_fps,
            "kernel_notes": list(result.notes),
        }
        self.m79_post_impact_computed.emit(intermediates, context)

    def _on_plot_clicked(self) -> None:
        gun = self._current_gun()
        shell = self._current_shell()
        armor = self._current_armor()
        if not (gun and shell and armor):
            return
        # Compound-angle inputs for the sweep: the per-range AoF replaces
        # angle_of_fall_deg at each point; everything else (target angle,
        # belt inclination, heel, class) is carried from the detailed panel.
        # Expert mode passes None — raw θ_v/θ_h don't generalize across a
        # range sweep, so the chart falls back to obliquity = AoF (vertical
        # belt at broadside) and says so in the title.
        if self.detailed_radio.isChecked():
            tc_raw = self.target_class_combo.currentData()
            target_class = (
                tc_raw if isinstance(tc_raw, TargetClass) else TargetClass(tc_raw)
            )
            angle_inputs = DetailedAngleInputs(
                angle_of_fall_deg=0.0,  # placeholder; per-point AoF substituted
                belt_inclination_deg=float(self.belt_inc.value()),
                deck_inclination_deg=float(self.deck_inc.value()),
                target_pitch_deg=float(self.target_pitch.value()),
                target_heel_deg=float(self.target_heel.value()),
                target_angle_deg=float(self.target_angle.value()),
                yaw_deg=float(self.yaw_spin.value()),
                hull_flare_deg=float(self.flare_spin.value()),
                target_class=target_class,
            )
        else:
            angle_inputs = None
        self.plot_requested.emit(
            gun.id, shell.id, armor.id,
            float(self.thickness_spin.value()),
            self.kernel_combo.currentText(),
            self._selected_mv_fps(),
            self.kd_estimate_check.isChecked(),
            angle_inputs,
        )

    def _on_sweep_clicked(self) -> None:
        """Build a BearingSweepRequest from current inputs and emit it.

        Reuses the same V_strike/AoF resolution as the Calculate button (range
        table lookup or manual override). The detailed-angle inputs are used
        as-is; target_angle is overwritten per bearing by the sweep engine.
        """
        from alpheidae.gui.bearing_view import BearingSweepRequest

        gun = self._current_gun()
        shell = self._current_shell()
        armor = self._current_armor()
        if not (gun and shell and armor):
            self.audit_text.setPlainText("\n".join(
                _audit_header_lines()
                + ["Select gun, shell, and armor before running a bearing sweep."]
            ))
            return

        v_strike, aof, v_audit = self._resolve_v_and_aof(gun, shell)
        if v_strike is None:
            self.audit_text.setPlainText("\n".join(
                _audit_header_lines()
                + ["Cannot sweep bearings: V_strike unresolved.", ""]
                + v_audit
            ))
            return

        # Build base angle inputs from the detailed panel (target_angle gets
        # overwritten per bearing). If the user is in expert mode, fall back
        # to a default DetailedAngleInputs with just the AoF — expert mode's
        # raw θ_v/θ_h doesn't generalize across all bearings.
        if self.detailed_radio.isChecked():
            # Qt round-trips str-Enum subclasses as plain str via QVariant,
            # losing .value. Normalize back to the enum here.
            tc_raw = self.target_class_combo.currentData()
            target_class = (
                tc_raw if isinstance(tc_raw, TargetClass) else TargetClass(tc_raw)
            )
            base_angles = DetailedAngleInputs(
                # Manual override is authoritative; otherwise the detailed
                # spinbox (mirrored + user-tunable). A truthiness test here
                # would discard a deliberate 0° entry and prefer stale
                # spinbox values over the override.
                angle_of_fall_deg=(
                    aof if self.override_check.isChecked()
                    else float(self.aof_detailed.value())
                ),
                belt_inclination_deg=float(self.belt_inc.value()),
                deck_inclination_deg=float(self.deck_inc.value()),
                target_pitch_deg=float(self.target_pitch.value()),
                target_heel_deg=float(self.target_heel.value()),
                target_angle_deg=90.0,  # placeholder; overwritten per bearing
                yaw_deg=float(self.yaw_spin.value()),
                hull_flare_deg=float(self.flare_spin.value()),
                target_class=target_class,
            )
        else:
            base_angles = DetailedAngleInputs(
                angle_of_fall_deg=aof,
                target_angle_deg=90.0,
            )

        # Carry the range_spin value only when V_strike came from a range-table
        # lookup; manual override means there is no meaningful single range to
        # show on the chart's input-summary legend.
        range_yd = (
            None if self.override_check.isChecked()
            else float(self.range_spin.value())
        )

        request = BearingSweepRequest(
            gun_id=gun.id,
            shell_id=shell.id,
            armor_id=armor.id,
            plate_thickness_in=float(self.thickness_spin.value()),
            kernel_name=self.kernel_combo.currentText(),
            striking_velocity_fps=v_strike,
            base_angle_inputs=base_angles,
            range_yd=range_yd,
        )
        self.bearing_sweep_requested.emit(request)
