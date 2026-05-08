"""Damage State tab — exposes the FACEHARD post-impact damage state machine
to the historian.

The Calculation tab handles ballistic limits (VLMT/VHOL); this tab handles
what happens AFTER the projectile reaches the plate. Outputs:

- PENTYP — categorical penetration outcome (0 = no holing, 6 = complete pen)
- PENFLG — penetration regime flag (0/1/2)
- EX, OBDF, OB45 — exit angle / post-impact obliquity / OB-45 fraction
- Plug weights — normal / delta / total
- Velocities — VNPLUG, VDPLUG, VR
- Damage flags — NSBRK / BRK / BDYDM / CRTGD with NDAP / CRTAPR thresholds
- Audit trail and applicability notes

Empty-state messaging when no FACEHARD calculation has run yet, or when
the user selected a non-FACEHARD kernel (M79APCLC / De Marre / Krupp /
USN Empirical do not produce damage outputs).

In remembrance of Nathan Okun (d. 2024).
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
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from facehard2.calc.facehard.damage import PENTYP_LABELS, DamageOutputs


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
    """Renders FACEHARD post-impact damage state.

    Receives DamageOutputs + context dict via `update_damage(outputs, context)`.
    The CalcView emits these on every successful FACEHARD calculation.
    """

    def __init__(self) -> None:
        super().__init__()
        self._build_ui()
        self.show_empty_state(
            "Run a FACEHARD calculation on the Calculation tab to populate "
            "the post-impact damage state."
        )

    # --- UI construction -----------------------------------------------------

    def _build_ui(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        # Empty-state banner (visible only before first calc)
        self.empty_banner = QLabel("")
        self.empty_banner.setStyleSheet(
            "background:#eef; color:#225; border:1px solid #99c; "
            "padding:12px; font-style:italic;"
        )
        self.empty_banner.setWordWrap(True)
        self.empty_banner.setVisible(False)
        layout.addWidget(self.empty_banner)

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
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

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
        """Display a message instead of damage data (no FACEHARD calc yet)."""
        self.empty_banner.setText(message)
        self.empty_banner.setVisible(True)
        self.pentyp_value.setText("—")
        self.pentyp_label.setText("(no calculation)")
        for w in (
            self.penflg_value, self.ex_value, self.obdf_value, self.ob45_value,
            self.normplug_value, self.deltaplug_value, self.totplug_value,
            self.vnplug_value, self.vdplug_value, self.vr_value,
            self.nsbrk_value, self.brk_value, self.bdydm_value,
            self.crtgd_value, self.ndap_value, self.crtapr_value,
        ):
            w.setText("—")
        self.audit_text.clear()
        self.provenance.setText("")

    def update_damage(
        self,
        outputs: DamageOutputs,
        context: dict,
    ) -> None:
        """Render the supplied DamageOutputs.

        `context` carries display metadata: gun_name, shell_id, armor_name,
        plate_thickness_in, vs_fps, ob_deg, kernel_audit (list[str]).
        """
        self.empty_banner.setVisible(False)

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
