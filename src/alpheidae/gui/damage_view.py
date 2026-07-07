"""Damage State tab — exposes the post-impact analytics of whichever
kernel was last run.

Two modes drive a `QStackedWidget`:

  - **FACEHARD mode** (the original v1.4 panel) — full post-impact damage
    state machine: PENTYP, PENFLG, EX/OBDF/OB45, plug weights (normal /
    delta / total), velocities (VNPLUG / VDPLUG / VR), damage flags
    (NSBRK / BRK / BDYDM / CRTGD with NDAP / CRTAPR thresholds), and
    the BAS-line audit trail.

  - **M79APCLC mode** (v1.6 Item 7 follow-on) — the homogeneous-armor
    kernel's post-impact analytics: BFPEN regime label, EX / DF,
    NBL_NF / VMIN reference velocities, VR, and energy density (with
    its cos²(OB) normal component).

Empty-state messaging when no calculation has run yet, or when the
user selected a kernel that doesn't produce post-impact outputs
(De Marre / Krupp / USN Empirical).

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from alpheidae.calc.facehard.damage import PENTYP_LABELS, DamageOutputs


_BFPEN_LABELS: dict[int, str] = {
    0: "0 — nose-first (OB ≤ 45°)",
    1: "1 — base-first (OB > 45°, VS < NBL_NF)",
    -1: "-1 — nose-first (OB > 45°, NBL_NF = NBL)",
    -2: "-2 — nose-first (OB > 45°, VS ≥ NBL_NF)",
}


def _format_velocity(v: float) -> str:
    """BAS uses -1 sentinel for 'not defined'; render as em-dash."""
    if v < 0:
        return "—"
    return f"{v:.0f} fps"


def _format_angle(a: float) -> str:
    if a < 0:
        return "—"
    return f"{a:.2f}°"


def _format_weight(w: float) -> str:
    return f"{w:.1f} lb"


class DamageView(QWidget):
    """Renders post-impact analytics for FACEHARD or M79APCLC.

    Two stacked panes select on the kernel's output shape:
      - `update_damage(outputs, context)` — FACEHARD path; full damage
        state machine. Emitted by CalcView on every successful FACEHARD
        calculation.
      - `update_m79(intermediates, context)` — M79APCLC path; post-impact
        analytics from `Result.intermediates`. Emitted by CalcView on
        every successful M79APCLC calculation.
    """

    # QStackedWidget indices
    _STACK_EMPTY = 0
    _STACK_FACEHARD = 1
    _STACK_M79 = 2

    def __init__(self) -> None:
        super().__init__()
        self._build_ui()
        self.show_empty_state(
            "Run a FACEHARD or M79APCLC calculation on the Calculation tab "
            "to populate the post-impact panel."
        )

    # --- UI construction -----------------------------------------------------

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_empty_pane())     # _STACK_EMPTY = 0
        self.stack.addWidget(self._build_facehard_pane())  # _STACK_FACEHARD = 1
        self.stack.addWidget(self._build_m79_pane())       # _STACK_M79 = 2
        outer.addWidget(self.stack)

    def _build_empty_pane(self) -> QWidget:
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(40, 40, 40, 40)
        self.empty_banner = QLabel("")
        self.empty_banner.setStyleSheet(
            "background:#eef; color:#225; border:1px solid #99c; "
            "padding:12px; font-style:italic;"
        )
        self.empty_banner.setWordWrap(True)
        layout.addWidget(self.empty_banner)
        layout.addStretch()
        return body

    def _build_facehard_pane(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        kernel_tag = QLabel("<b>Kernel:</b> FACEHARD")
        kernel_tag.setStyleSheet("color:#225; padding:4px;")
        kernel_tag.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(kernel_tag)

        # Header / verdict
        header_box = QGroupBox("Penetration Outcome (PENTYP)")
        header_layout = QVBoxLayout(header_box)
        self.pentyp_value = QLabel("—")
        f = self.pentyp_value.font()
        f.setPointSize(f.pointSize() + 6)
        f.setBold(True)
        self.pentyp_value.setFont(f)
        self.pentyp_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(self.pentyp_value)

        self.pentyp_label = QLabel("(no calculation)")
        self.pentyp_label.setWordWrap(True)
        self.pentyp_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(self.pentyp_label)
        layout.addWidget(header_box)

        # Two-column layout for the detail groups
        details_row = QHBoxLayout()
        details_row.setSpacing(12)

        # Left column: angles + plug weights
        left_col = QVBoxLayout()
        left_col.setSpacing(12)
        left_col.addWidget(self._build_angles_group())
        left_col.addWidget(self._build_plug_weights_group())
        left_col.addStretch()

        # Right column: velocities + damage flags
        right_col = QVBoxLayout()
        right_col.setSpacing(12)
        right_col.addWidget(self._build_velocities_group())
        right_col.addWidget(self._build_damage_flags_group())
        right_col.addStretch()

        details_row.addLayout(left_col, 1)
        details_row.addLayout(right_col, 1)

        details_container = QWidget()
        details_container.setLayout(details_row)
        layout.addWidget(details_container)

        # Audit trail
        audit_box = QGroupBox("Damage Chain Audit")
        audit_layout = QVBoxLayout(audit_box)
        self.audit_text = QTextEdit()
        self.audit_text.setReadOnly(True)
        af = QFont("Consolas, Courier New, monospace")
        af.setStyleHint(QFont.StyleHint.Monospace)
        self.audit_text.setFont(af)
        self.audit_text.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding,
        )
        audit_layout.addWidget(self.audit_text)
        copy_btn = QPushButton("Copy audit")
        copy_btn.clicked.connect(
            lambda: self.audit_text.selectAll() or self.audit_text.copy()
        )
        audit_layout.addWidget(copy_btn)
        layout.addWidget(audit_box, stretch=1)

        # Provenance footer
        self.provenance = QLabel("")
        self.provenance.setWordWrap(True)
        self.provenance.setStyleSheet("color:#666; padding:4px;")
        layout.addWidget(self.provenance)

        scroll.setWidget(body)
        return scroll

    def _build_m79_pane(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        kernel_tag = QLabel("<b>Kernel:</b> M79APCLC (homogeneous armor)")
        kernel_tag.setStyleSheet("color:#225; padding:4px;")
        kernel_tag.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(kernel_tag)

        # Header — penetration regime (BFPEN)
        regime_box = QGroupBox("Penetration Regime (BFPEN)")
        regime_layout = QVBoxLayout(regime_box)
        self.m79_bfpen_value = QLabel("—")
        rf = self.m79_bfpen_value.font()
        rf.setPointSize(rf.pointSize() + 4)
        rf.setBold(True)
        self.m79_bfpen_value.setFont(rf)
        self.m79_bfpen_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.m79_bfpen_value.setWordWrap(True)
        regime_layout.addWidget(self.m79_bfpen_value)
        layout.addWidget(regime_box)

        # Detail groups in two columns
        details_row = QHBoxLayout()
        details_row.setSpacing(12)

        # Left: reference velocities (NBL family)
        ref_box = QGroupBox("Reference Velocities")
        ref_form = QFormLayout(ref_box)
        self.m79_nbl_value = QLabel("—")
        self.m79_nbl_nf_value = QLabel("—")
        self.m79_vmin_value = QLabel("—")
        ref_form.addRow("NBL (full-body pen):", self.m79_nbl_value)
        ref_form.addRow("NBL_NF (nose-first):", self.m79_nbl_nf_value)
        ref_form.addRow("VMIN (energy NBL):", self.m79_vmin_value)
        details_row.addWidget(ref_box, 1)

        # Right: post-impact (exit, deflection, residual, energy)
        out_box = QGroupBox("Post-Impact")
        out_form = QFormLayout(out_box)
        self.m79_ex_value = QLabel("—")
        self.m79_df_value = QLabel("—")
        self.m79_vr_value = QLabel("—")
        vrf = self.m79_vr_value.font()
        vrf.setBold(True)
        self.m79_vr_value.setFont(vrf)
        self.m79_energy_value = QLabel("—")
        self.m79_energy_normal_value = QLabel("—")
        self.m79_energy_nf_value = QLabel("—")
        out_form.addRow("EX (exit angle):", self.m79_ex_value)
        out_form.addRow("DF (deflection):", self.m79_df_value)
        out_form.addRow("VR (residual):", self.m79_vr_value)
        out_form.addRow("Energy density:", self.m79_energy_value)
        out_form.addRow("Energy (cos²OB norm):", self.m79_energy_normal_value)
        out_form.addRow("Energy @ NBL_NF:", self.m79_energy_nf_value)
        details_row.addWidget(out_box, 1)

        details_container = QWidget()
        details_container.setLayout(details_row)
        layout.addWidget(details_container)

        # Notes / audit
        audit_box = QGroupBox("Notes")
        audit_layout = QVBoxLayout(audit_box)
        self.m79_audit_text = QTextEdit()
        self.m79_audit_text.setReadOnly(True)
        af = QFont("Consolas, Courier New, monospace")
        af.setStyleHint(QFont.StyleHint.Monospace)
        self.m79_audit_text.setFont(af)
        self.m79_audit_text.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding,
        )
        audit_layout.addWidget(self.m79_audit_text)
        copy_btn = QPushButton("Copy notes")
        copy_btn.clicked.connect(
            lambda: self.m79_audit_text.selectAll() or self.m79_audit_text.copy()
        )
        audit_layout.addWidget(copy_btn)
        layout.addWidget(audit_box, stretch=1)

        # Provenance footer
        self.m79_provenance = QLabel("")
        self.m79_provenance.setWordWrap(True)
        self.m79_provenance.setStyleSheet("color:#666; padding:4px;")
        layout.addWidget(self.m79_provenance)

        scroll.setWidget(body)
        return scroll

    def _build_angles_group(self) -> QGroupBox:
        box = QGroupBox("Penetration Geometry")
        form = QFormLayout(box)
        self.penflg_value = QLabel("—")
        self.ex_value = QLabel("—")
        self.obdf_value = QLabel("—")
        self.ob45_value = QLabel("—")
        form.addRow("PENFLG (regime):", self.penflg_value)
        form.addRow("EX (exit angle):", self.ex_value)
        form.addRow("OB-EX (deflection):", self.obdf_value)
        form.addRow("OB45 fraction:", self.ob45_value)
        return box

    def _build_plug_weights_group(self) -> QGroupBox:
        box = QGroupBox("Ejected Armor Mass (Plug Weights)")
        form = QFormLayout(box)
        self.normplug_value = QLabel("—")
        self.deltaplug_value = QLabel("—")
        self.totplug_value = QLabel("—")
        form.addRow("Normal plug:", self.normplug_value)
        form.addRow("Delta plug:", self.deltaplug_value)
        form.addRow("Total ejected:", self.totplug_value)
        return box

    def _build_velocities_group(self) -> QGroupBox:
        box = QGroupBox("Post-Impact Velocities")
        form = QFormLayout(box)
        self.vnplug_value = QLabel("—")
        self.vdplug_value = QLabel("—")
        self.vr_value = QLabel("—")
        f = self.vr_value.font()
        f.setBold(True)
        self.vr_value.setFont(f)
        form.addRow("Normal plug (VNPLUG):", self.vnplug_value)
        form.addRow("Delta plug (VDPLUG):", self.vdplug_value)
        form.addRow("Projectile residual (VR):", self.vr_value)
        return box

    def _build_damage_flags_group(self) -> QGroupBox:
        box = QGroupBox("Projectile Damage Flags")
        form = QFormLayout(box)
        self.nsbrk_value = QLabel("—")
        self.brk_value = QLabel("—")
        self.bdydm_value = QLabel("—")
        self.crtgd_value = QLabel("—")
        self.ndap_value = QLabel("—")
        self.crtapr_value = QLabel("—")
        form.addRow("NSBRK (nose break):", self.nsbrk_value)
        form.addRow("BRK (body break):", self.brk_value)
        form.addRow("BDYDM (body damage):", self.bdydm_value)
        form.addRow("CRTGD (critical-angle good):", self.crtgd_value)
        form.addRow("NDAP threshold:", self.ndap_value)
        form.addRow("CRTAPR threshold:", self.crtapr_value)
        return box

    # --- Public API ----------------------------------------------------------

    def show_empty_state(self, message: str) -> None:
        """Display a message instead of post-impact data (no calc, or
        a kernel that doesn't produce post-impact outputs)."""
        self.empty_banner.setText(message)
        self.stack.setCurrentIndex(self._STACK_EMPTY)

    def update_damage(
        self,
        outputs: DamageOutputs,
        context: dict,
    ) -> None:
        """Render FACEHARD post-impact damage state.

        `context` carries display metadata: gun_name, shell_id, armor_name,
        plate_thickness_in, vs_fps, ob_deg, kernel_audit (list[str]).
        """
        self.stack.setCurrentIndex(self._STACK_FACEHARD)

        # Header
        self.pentyp_value.setText(f"PENTYP = {outputs.pentyp}")
        label = PENTYP_LABELS.get(outputs.pentyp, "(unknown)")
        self.pentyp_label.setText(label)

        # Geometry
        penflg_text = {
            0: "0 — no penetration (VS < HBL)",
            1: "1 — partial penetration (HBL ≤ VS < NBL)",
            2: "2 — complete penetration (VS ≥ NBL)",
        }.get(outputs.penflg, f"{outputs.penflg}")
        self.penflg_value.setText(penflg_text)
        self.ex_value.setText(_format_angle(outputs.ex_deg))
        self.obdf_value.setText(_format_angle(outputs.obdf_deg))
        self.ob45_value.setText(f"{outputs.ob45:.3f}")

        # Plug weights
        self.normplug_value.setText(_format_weight(outputs.normplugwt_lb))
        self.deltaplug_value.setText(_format_weight(outputs.deltaplugwt_lb))
        self.totplug_value.setText(_format_weight(outputs.totplugwt_lb))

        # Velocities
        self.vnplug_value.setText(_format_velocity(outputs.vnplug_fps))
        self.vdplug_value.setText(_format_velocity(outputs.vdplug_fps))
        self.vr_value.setText(_format_velocity(outputs.vr_fps))

        # Damage flags
        inter = outputs.intermediates
        self.nsbrk_value.setText(str(int(inter.get("NSBRK", 0))))
        self.brk_value.setText(str(int(inter.get("BRK", 0))))
        self.bdydm_value.setText(str(int(inter.get("BDYDM", 0))))
        self.crtgd_value.setText(str(int(inter.get("CRTGD", 0))))
        self.ndap_value.setText(_format_angle(inter.get("NDAP", -1.0)))
        self.crtapr_value.setText(_format_angle(inter.get("CRTAPR", -1.0)))

        # Audit
        kernel_audit = context.get("kernel_audit", [])
        all_lines = list(outputs.audit) + ["", "--- BL pipeline audit ---"] + list(kernel_audit)
        self.audit_text.setPlainText("\n".join(all_lines))

        # Provenance
        prov = (
            f"<b>{context.get('gun_name', '')}</b> firing "
            f"<b>{context.get('shell_id', '')}</b> @ "
            f"<b>{context.get('vs_fps', 0):.0f} fps</b> "
            f"vs <b>{context.get('armor_name', '')}</b> "
            f"({context.get('plate_thickness_in', 0):.1f}\" @ "
            f"{context.get('ob_deg', 0):.2f}° from-normal)"
        )
        self.provenance.setText(prov)
        self.provenance.setTextFormat(Qt.TextFormat.RichText)

    def update_m79(
        self,
        intermediates: dict,
        context: dict,
    ) -> None:
        """Render M79APCLC post-impact analytics from Result.intermediates.

        Expected keys in `intermediates` (populated by M79APCLCKernel.compute):
        NBL_NF, VMIN, BFPEN, EX, DF, VR, EnergyDensity_ft_lbs_in3,
        EnergyNormal_ft_lbs_in3.

        `context` carries display metadata: gun_name, shell_id, armor_name,
        plate_thickness_in, vs_fps, ob_deg, kernel_notes (list[str]),
        nbl_fps (the kernel's own NBL).
        """
        self.stack.setCurrentIndex(self._STACK_M79)

        # Penetration regime header
        bfpen = int(intermediates.get("BFPEN", 0))
        self.m79_bfpen_value.setText(_BFPEN_LABELS.get(bfpen, f"{bfpen}"))

        # Reference velocities
        nbl = float(context.get("nbl_fps", 0.0))
        self.m79_nbl_value.setText(_format_velocity(nbl))
        self.m79_nbl_nf_value.setText(_format_velocity(intermediates.get("NBL_NF", -1.0)))
        self.m79_vmin_value.setText(_format_velocity(intermediates.get("VMIN", -1.0)))

        # Post-impact (sentinel -1 = not defined / VS < NBL)
        self.m79_ex_value.setText(_format_angle(intermediates.get("EX", -1.0)))
        self.m79_df_value.setText(_format_angle(intermediates.get("DF", -1.0)))
        self.m79_vr_value.setText(_format_velocity(intermediates.get("VR", -1.0)))

        ed = intermediates.get("EnergyDensity_ft_lbs_in3", float("nan"))
        en = intermediates.get("EnergyNormal_ft_lbs_in3", float("nan"))
        self.m79_energy_value.setText(f"{ed:,.0f} ft·lbs/in³" if ed == ed else "—")
        self.m79_energy_normal_value.setText(f"{en:,.0f} ft·lbs/in³" if en == en else "—")
        # ENRGNF (M79lprnt.bas table columns): shown as "value (cos²OB value)";
        # collapses to "= NBL columns" when NBL_NF == NBL (outside the
        # base-first region), mirroring the BAS printout's "=ENRGY" behavior.
        enf = intermediates.get("EnergyNF_ft_lbs_in3", float("nan"))
        enfn = intermediates.get("EnergyNFNormal_ft_lbs_in3", float("nan"))
        nbl_nf = intermediates.get("NBL_NF", -1.0)
        if enf != enf:
            self.m79_energy_nf_value.setText("—")
        elif abs(nbl_nf - nbl) <= 0.1:
            self.m79_energy_nf_value.setText("= NBL columns (no base-first region)")
        else:
            self.m79_energy_nf_value.setText(
                f"{enf:,.0f} ft·lbs/in³  (cos²OB: {enfn:,.0f})"
            )

        # Notes block
        notes = context.get("kernel_notes", [])
        self.m79_audit_text.setPlainText("\n".join(notes))

        # Provenance
        prov = (
            f"<b>{context.get('gun_name', '')}</b> firing "
            f"<b>{context.get('shell_id', '')}</b> @ "
            f"<b>{context.get('vs_fps', 0):.0f} fps</b> "
            f"vs <b>{context.get('armor_name', '')}</b> "
            f"({context.get('plate_thickness_in', 0):.1f}\" @ "
            f"{context.get('ob_deg', 0):.2f}° from-normal)"
        )
        self.m79_provenance.setText(prov)
        self.m79_provenance.setTextFormat(Qt.TextFormat.RichText)
