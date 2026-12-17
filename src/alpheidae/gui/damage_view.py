"""Damage State tab — the post-impact output of whichever kernel was last run.

Two modes drive a `QStackedWidget`:

  - **FACEHARD mode** — FACEHD80.EXE's own two results screens for the shot,
    line for line ("USUAL RESULTS" and "CALCULATED HOLING, NAVY, AND
    EFFECTIVE BALLISTIC LIMITS", from `calc.facehard.report`), and under them
    the same values as fields: the eight Navy / Holing limits with their row
    markers, the 'Effective' ballistic limit line and notes, PENTYP with the
    program's description, exit angle, plug weights and velocities, and the
    damage flags.

  - **M79APCLC mode** — the numbers M79apclc.exe prints after its Navy
    Ballistic Limit, as that program rounds them, with its own sentences.

Empty-state messaging when no calculation has run yet, when the selected
kernel has no post-impact output (De Marre / Krupp / USN Empirical), or when
the calculation was refused.

Wording. Text the original programs print comes from the calc layer wherever
it exposes it: FACEHD80's screens (`report.report_lines`), the PENTYP
descriptions (`damage.PENTYP_LINES`), the effective-limit line and notes
(`DamageOutputs.ebl_line` / `ebl_notes`), M79APCLC's sentences
(`M79PostImpact.regime_text` / `outcome_text`). The limits table repeats the
row strings of SUB LMTSTRINGS (FH80SBM1.BAS:950-975) so that it can be shown
when the screens cannot (no body weight); tests/test_gui_damage.py holds
them equal to what `report.limits_page` prints. FACEHD80 names the pieces
its two remaining velocities belong to by damage state (SUB REMVELPRNT); the
screens carry that wording, and the fields give the two numbers under the
program's variable names (VDPLUG, VR).

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from alpheidae.calc.facehard.damage import PENTYP_LINES
from alpheidae.calc.facehard.report import LIMIT_ROWS, report_lines
from alpheidae.gui.view_common import (
    BANNER_INFO_STYLE,
    BANNER_REFUSAL_STYLE,
    BANNER_WARNING_STYLE,
    bulleted,
    fmt_fh80_velocity,
    fmt_thickness,
    secondary,
    whole,
)

# ---------------------------------------------------------------------------
# FACEHD80's own text
# ---------------------------------------------------------------------------

# SUB LMTSTRINGS, FH80SBM1.BAS:954 (printed first on page 2 by SCPGPRNT).
FH80_LIMITS_LEGEND = (
    "BL USED FOR PENETRATION MARKED BY '-!-'/BL USED FOR POST-IMPACT LOGIC BY '-#-'"
)
# FH80MAIN.BAS:1653 (CALC$), the heading of page 2.
FH80_LIMITS_HEADING = "CALCULATED HOLING, NAVY, AND EFFECTIVE BALLISTIC LIMITS"

# Shown under the limits table when the post-impact chain did not run.
_MARKERS_BEFORE_POST_IMPACT = (
    "Markers as set by the ballistic-limit dispatch. FACEHD80's post-impact "
    "logic can move them (SUB DOCRTGOOD); it did not run for this shot."
)

# Page-2 rows in print order with their strings: the port's own table
# (calc.facehard.report.LIMIT_ROWS; SUB SCPGPRNT / SUB LMTSTRINGS).
FH80_LIMIT_ROWS = LIMIT_ROWS

# FH80SBM2.BAS:976 (REMVELPRNT, VDPLUG < 0) and FH80SBM2.BAS:417 (IMPACTPRNT, EX < 0).
FH80_REMVEL_NOT_DEFINED = "Projectile Remaining Velocity NOT DEFINED"
FH80_NOT_DEFINED = "NOT DEFINED"
# FH80MAIN.BAS:1631 (NORMPLUGWT <= .05).
FH80_NO_PLUGS = "No plugs ejected from plate."

_PENFLG_TEXT = {
    0: "0 — plate not holed (VS below the holing limit used)",
    1: "1 — plate holed, no complete penetration",
    2: "2 — complete penetration (VS at or above the Navy limit used)",
}

# M79apclc.bas:134 — what the program says instead of EX / VR.
M79_UNDEFINED = "UNDEFINED"


def _fh80_angle(a: float) -> str:
    """EX / OB-EX: FACEHD80 prints "NOT DEFINED" for a negative exit angle."""
    if a is None or not math.isfinite(a) or a < 0:
        return FH80_NOT_DEFINED
    return f"{a:.2f}°"


def _threshold_angle(a: float) -> str:
    if a is None or not math.isfinite(a) or a < 0:
        return "—"
    return f"{a:.2f}°"


def _fh80_piece_velocity(v: float) -> str:
    """VDPLUG / VR. Below 25 ft/sec FACEHD80 prints words, not the number
    (REMVELPRNT, FH80SBM2.BAS:1117-1129)."""
    if v is None or not math.isfinite(v) or v < 0:
        return FH80_NOT_DEFINED
    if v < 25:
        return f"{whole(v)} ft/sec — FACEHD80 prints \"ARE VERY SLOW\""
    return f"{whole(v)} ft/sec"


class DamageView(QWidget):
    """Renders post-impact output for FACEHARD or M79APCLC.

      - `update_facehard(shot, context)` — a `FacehardShot` from
        `FacehardKernel.compute_shot`: limits, markers and (when the body
        weight is known and FACEHD80 itself would get that far) the damage
        outputs; otherwise the reason they are unavailable.
      - `update_m79(run, context)` — an `M79Run` from `M79APCLCKernel.run`.
      - `show_empty_state(message)` — nothing to show, and why.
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
        self.empty_banner.setStyleSheet(BANNER_INFO_STYLE)
        self.empty_banner.setWordWrap(True)
        layout.addWidget(self.empty_banner)
        layout.addStretch()
        return body

    @staticmethod
    def _mono() -> QFont:
        f = QFont("Consolas, Courier New, monospace")
        f.setStyleHint(QFont.StyleHint.Monospace)
        return f

    @staticmethod
    def _make_warning_banner() -> QLabel:
        """Amber banner for the kernel's own WARN-level statement about the
        result shown (M79APCLC's scope statement for a capped naval shell is
        some 700 characters): word-wrapped and selectable."""
        banner = QLabel("")
        banner.setWordWrap(True)
        banner.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        banner.setStyleSheet(BANNER_WARNING_STYLE)
        banner.setVisible(False)
        return banner

    @staticmethod
    def _show_warning(banner: QLabel, context: dict) -> None:
        warning = context.get("warning") or ""
        banner.setText(bulleted([warning]) if warning else "")
        banner.setVisible(bool(warning))

    def _build_facehard_pane(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        kernel_tag = QLabel("<b>Kernel:</b> FACEHARD")
        kernel_tag.setStyleSheet("padding:4px;")
        kernel_tag.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(kernel_tag)

        self.provenance = QLabel("")
        self.provenance.setWordWrap(True)
        self.provenance.setTextFormat(Qt.TextFormat.RichText)
        self.provenance.setStyleSheet("padding:4px;")
        layout.addWidget(self.provenance)

        self.warning_banner = self._make_warning_banner()
        layout.addWidget(self.warning_banner)

        # Shown instead of the damage outputs when they cannot be computed.
        self.damage_unavailable_banner = QLabel("")
        self.damage_unavailable_banner.setStyleSheet(BANNER_REFUSAL_STYLE)
        self.damage_unavailable_banner.setWordWrap(True)
        self.damage_unavailable_banner.setVisible(False)
        layout.addWidget(self.damage_unavailable_banner)

        layout.addWidget(self._build_screens_group())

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

        layout.addWidget(self._build_limits_group())

        # Two-column layout for the detail groups
        details_row = QHBoxLayout()
        details_row.setSpacing(12)

        left_col = QVBoxLayout()
        left_col.setSpacing(12)
        left_col.addWidget(self._build_angles_group())
        left_col.addWidget(self._build_plug_weights_group())
        left_col.addStretch()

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
        self.audit_text.setFont(self._mono())
        self.audit_text.setMinimumHeight(180)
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

        scroll.setWidget(body)
        return scroll

    def _build_screens_group(self) -> QGroupBox:
        """FACEHD80's two results screens for the shot, exactly as printed."""
        box = QGroupBox("FACEHD80.EXE results screens for this shot (verbatim)")
        self.screens_box = box
        layout = QVBoxLayout(box)
        caption = QLabel(
            "What FACEHD80.EXE prints for these inputs, line for line: its "
            "\"USUAL RESULTS\" screen, the question that follows it, and the "
            "ballistic-limits screen. One fresh run of the program — values "
            "FACEHD80 carries over between runs of one session are not "
            "reproduced."
        )
        caption.setWordWrap(True)
        secondary(caption)
        layout.addWidget(caption)
        self.fh80_report_text = QPlainTextEdit()
        self.fh80_report_text.setReadOnly(True)
        self.fh80_report_text.setFont(self._mono())
        self.fh80_report_text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.fh80_report_text.setMinimumHeight(420)
        layout.addWidget(self.fh80_report_text)
        copy_btn = QPushButton("Copy screens")
        copy_btn.clicked.connect(
            lambda: self.fh80_report_text.selectAll() or self.fh80_report_text.copy()
        )
        layout.addWidget(copy_btn)
        return box

    def _build_limits_group(self) -> QGroupBox:
        box = QGroupBox(FH80_LIMITS_HEADING)
        layout = QVBoxLayout(box)

        self.limits_legend = QLabel(FH80_LIMITS_LEGEND)
        self.limits_legend.setFont(self._mono())
        self.limits_legend.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.limits_legend)

        self.limits_table = QTableWidget(len(FH80_LIMIT_ROWS), 3)
        self.limits_table.setHorizontalHeaderLabels(
            ["Ballistic limit (FACEHD80 page 2)", "Velocity", "Marker"])
        self.limits_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.limits_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.limits_table.verticalHeader().setVisible(False)
        self.limits_table.setWordWrap(True)
        self.limits_table.setFont(self._mono())
        header = self.limits_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.limits_table.setMinimumHeight(330)
        layout.addWidget(self.limits_table)

        self.limits_marker_note = QLabel(_MARKERS_BEFORE_POST_IMPACT)
        self.limits_marker_note.setWordWrap(True)
        self.limits_marker_note.setStyleSheet(BANNER_WARNING_STYLE)
        self.limits_marker_note.setVisible(False)
        layout.addWidget(self.limits_marker_note)

        # "'Effective' Ballistic Limit = ..." and the notes under it, as
        # FACEHD80 prints them (DamageOutputs.ebl_line / ebl_notes).
        self.ebl_label = QLabel("—")
        self.ebl_label.setFont(self._mono())
        self.ebl_label.setWordWrap(True)
        self.ebl_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.ebl_label)
        return box

    def _build_m79_pane(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        kernel_tag = QLabel("<b>Kernel:</b> M79APCLC (homogeneous armor)")
        kernel_tag.setStyleSheet("padding:4px;")
        kernel_tag.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(kernel_tag)

        self.m79_provenance = QLabel("")
        self.m79_provenance.setWordWrap(True)
        self.m79_provenance.setTextFormat(Qt.TextFormat.RichText)
        self.m79_provenance.setStyleSheet("padding:4px;")
        layout.addWidget(self.m79_provenance)

        self.m79_warning_banner = self._make_warning_banner()
        layout.addWidget(self.m79_warning_banner)

        # Header — the program's own sentences for regime and outcome.
        regime_box = QGroupBox("Penetration regime and outcome (M79APCLC's own sentences)")
        regime_layout = QVBoxLayout(regime_box)
        self.m79_bfpen_value = QLabel("—")
        rf = self.m79_bfpen_value.font()
        rf.setBold(True)
        self.m79_bfpen_value.setFont(rf)
        self.m79_bfpen_value.setWordWrap(True)
        regime_layout.addWidget(self.m79_bfpen_value)
        self.m79_outcome_value = QLabel("—")
        of = self.m79_outcome_value.font()
        of.setPointSize(of.pointSize() + 2)
        of.setBold(True)
        self.m79_outcome_value.setFont(of)
        self.m79_outcome_value.setWordWrap(True)
        regime_layout.addWidget(self.m79_outcome_value)
        layout.addWidget(regime_box)

        details_row = QHBoxLayout()
        details_row.setSpacing(12)

        # Left: limits, labelled with the program's print text.
        ref_box = QGroupBox("Limits")
        ref_form = QFormLayout(ref_box)
        self.m79_nbl_value = QLabel("—")
        self.m79_nbl_nf_value = QLabel("—")
        self.m79_ratio_value = QLabel("—")
        self.m79_vmin_value = QLabel("—")
        self.m79_energy_value = QLabel("—")
        self.m79_energy_normal_value = QLabel("—")
        self.m79_energy_nf_value = QLabel("—")
        ref_form.addRow("Navy Ballistic Limit:", self.m79_nbl_value)
        ref_form.addRow("Navy B.L. (Nose-First Penetration):", self.m79_nbl_nf_value)
        ref_form.addRow("NBL(N.F.)/TRUE NBL RATIO --- VS/TRUE NBL RATIO:", self.m79_ratio_value)
        ref_form.addRow("ENERGY NBL:", self.m79_vmin_value)
        ref_form.addRow("Energy/Unit Hole Volume:", self.m79_energy_value)
        ref_form.addRow("Energy Density X COS(OB)^2:", self.m79_energy_normal_value)
        ref_form.addRow("M79LPRNT row — NBLNF / ENRGNF / ECSOB^2:", self.m79_energy_nf_value)
        details_row.addWidget(ref_box, 1)

        # Right: the shot and what came out.
        out_box = QGroupBox("Impact and post-impact")
        out_form = QFormLayout(out_box)
        self.m79_vs_value = QLabel("—")
        self.m79_ob_value = QLabel("—")
        self.m79_ex_value = QLabel("—")
        self.m79_df_value = QLabel("—")
        self.m79_vr_value = QLabel("—")
        vrf = self.m79_vr_value.font()
        vrf.setBold(True)
        self.m79_vr_value.setFont(vrf)
        out_form.addRow("Striking Velocity (VS):", self.m79_vs_value)
        out_form.addRow("Obliquity Angle (OB):", self.m79_ob_value)
        out_form.addRow("Exit Angle (EX) (assumed to be in same plane as OB):", self.m79_ex_value)
        out_form.addRow("Deflection Angle (OB - EX):", self.m79_df_value)
        out_form.addRow("Remaining Velocity (VR):", self.m79_vr_value)
        details_row.addWidget(out_box, 1)

        details_container = QWidget()
        details_container.setLayout(details_row)
        layout.addWidget(details_container)

        # Notes / audit
        audit_box = QGroupBox("Notes")
        audit_layout = QVBoxLayout(audit_box)
        self.m79_audit_text = QTextEdit()
        self.m79_audit_text.setReadOnly(True)
        self.m79_audit_text.setFont(self._mono())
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

        scroll.setWidget(body)
        return scroll

    def _build_angles_group(self) -> QGroupBox:
        box = QGroupBox("Penetration Geometry")
        form = QFormLayout(box)
        self.penflg_value = QLabel("—")
        self.penflg_value.setWordWrap(True)
        self.ex_value = QLabel("—")
        self.obdf_value = QLabel("—")
        self.ob45_value = QLabel("—")
        form.addRow("PENFLG:", self.penflg_value)
        form.addRow("Exit angle (EX):", self.ex_value)
        form.addRow("OB - EX:", self.obdf_value)
        form.addRow("OB45:", self.ob45_value)
        return box

    def _build_plug_weights_group(self) -> QGroupBox:
        box = QGroupBox("Plug Weights, pounds")
        form = QFormLayout(box)
        self.normplug_value = QLabel("—")
        self.deltaplug_value = QLabel("—")
        self.totplug_value = QLabel("—")
        form.addRow("Normal:", self.normplug_value)
        form.addRow("Delta:", self.deltaplug_value)
        form.addRow("Normal + Delta:", self.totplug_value)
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
        piece_tip = (
            "FACEHD80 prints VDPLUG and VR as the remaining velocities of the "
            "pieces it names by damage state — \"Entire Projectile\", \"Nose "
            "Pieces & Upper Body\", \"Lower Body\", with \"& Delta Plug\" where "
            "one exists (SUB REMVELPRNT, FH80SBM2.BAS:972-1152). Which piece "
            "each number belongs to for this shot is said in the \"Proj "
            "Remaining Velocity\" lines of the results screen above."
        )
        self.vdplug_value.setToolTip(piece_tip)
        self.vr_value.setToolTip(piece_tip)
        self.remvel_note = secondary(QLabel(""))
        self.remvel_note.setWordWrap(True)
        form.addRow("Normal Plug Velocity (VNPLUG):", self.vnplug_value)
        form.addRow("Proj Remaining Velocity, VDPLUG:", self.vdplug_value)
        form.addRow("Proj Remaining Velocity, VR:", self.vr_value)
        form.addRow(self.remvel_note)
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
        final_tip = (
            "Final value, as FACEHD80 uses it for its printed damage "
            "description (set to BRK = 10, BDYDM = 1 when the plate is not "
            "holed and the projectile would break anyway, FH80MAIN.BAS:"
            "1569-1571). The DAMAGECALC value is what the velocity "
            "calculation used."
        )
        self.brk_value.setToolTip(final_tip)
        self.bdydm_value.setToolTip(final_tip)
        form.addRow("NSBRK:", self.nsbrk_value)
        form.addRow("BRK (final):", self.brk_value)
        form.addRow("BDYDM (final):", self.bdydm_value)
        form.addRow("CRTGD:", self.crtgd_value)
        form.addRow("NDAP:", self.ndap_value)
        form.addRow("CRTAPR:", self.crtapr_value)
        return box

    # --- Public API ----------------------------------------------------------

    def show_empty_state(self, message: str) -> None:
        """Display a message instead of post-impact data (no calc, a kernel
        without post-impact outputs, or a refused calculation)."""
        self.empty_banner.setText(message)
        self.stack.setCurrentIndex(self._STACK_EMPTY)

    @staticmethod
    def _provenance_html(context: dict) -> str:
        return (
            f"<b>{context.get('gun_name', '')}</b> firing "
            f"<b>{context.get('shell_id', '')}</b> @ "
            f"<b>{whole(context.get('vs_fps', 0))} fps</b> "
            f"vs <b>{context.get('armor_name', '')}</b> "
            f"({fmt_thickness(context.get('plate_thickness_in', 0))} @ "
            f"{context.get('ob_deg', 0):.2f}° from-normal)"
        )

    def update_facehard(self, shot, context: dict) -> None:  # FacehardShot
        """Render one FACEHARD shot (`FacehardKernel.compute_shot`).

        `context` carries display metadata: gun_name, shell_id, armor_name,
        plate_thickness_in, vs_fps, ob_deg.
        """
        limits = shot.limits
        damage = shot.damage
        if limits is None:
            # The kernel refused the shot: there are no limits to tabulate.
            self.show_empty_state(
                "FACEHARD refused this shot: "
                + (shot.result.applicability.message or "no reason given")
            )
            return
        self.stack.setCurrentIndex(self._STACK_FACEHARD)
        self.provenance.setText(self._provenance_html(context))
        self._show_warning(self.warning_banner, context)

        # --- Limits table (always available with `limits`) ---
        final_markers = damage is not None and bool(damage.limit_markers)
        markers = damage.limit_markers if final_markers else limits.markers
        for r, (key, var, text, explain) in enumerate(FH80_LIMIT_ROWS):
            label = QTableWidgetItem("\n".join((text, *explain)))
            self.limits_table.setItem(r, 0, label)
            self.limits_table.setItem(
                r, 1, QTableWidgetItem(fmt_fh80_velocity(limits.intermediates.get(var))))
            self.limits_table.setItem(r, 2, QTableWidgetItem(markers.get(key, "")))
        self.limits_table.resizeRowsToContents()
        self.limits_marker_note.setVisible(not final_markers)

        audit_lines: list[str] = []
        if damage is None:
            reason = shot.damage_unavailable or "post-impact results unavailable"
            how = ""
            if context.get("body_weight_lb") is None:
                # The usual case: the shell record has no body weight.
                weight = context.get("weight_lb")
                how = (
                    "\n\nTo get them, enter the projectile body weight (WB) under "
                    "\"FACEHARD inputs\" on the Calculation tab and calculate "
                    "again. WB is the projectile's weight WITHOUT AP cap, hood "
                    "and windscreen (FH80SBM2.BAS:359-366); FACEHD80 accepts "
                    "WT/2 <= WB <= WT"
                    + (f", and the weight as fired is WT = {weight:g} lb."
                       if weight is not None else ".")
                )
            self.damage_unavailable_banner.setText(
                "Post-impact results unavailable: " + reason + how)
            self.damage_unavailable_banner.setVisible(True)
            # No screens to show: the box makes way for the limits table,
            # which does not need the body weight.
            self.fh80_report_text.setPlainText(
                "FACEHD80's results screens are not shown: " + reason)
            self.screens_box.setVisible(False)
            self.pentyp_value.setText("PENTYP: not available")
            self.pentyp_label.setText(reason)
            self.ebl_label.setText(
                "'Effective' Ballistic Limit: not available (it is worked out "
                "with the post-impact results)")
            for lbl in (
                self.penflg_value, self.ex_value, self.obdf_value, self.ob45_value,
                self.normplug_value, self.deltaplug_value, self.totplug_value,
                self.vnplug_value, self.vdplug_value, self.vr_value,
                self.nsbrk_value, self.brk_value, self.bdydm_value,
                self.crtgd_value, self.ndap_value, self.crtapr_value,
            ):
                lbl.setText("not available")
            self.remvel_note.setText("")
            audit_lines = ["Post-impact results unavailable: " + reason, ""]
        else:
            self.damage_unavailable_banner.setVisible(False)
            try:
                screens = "\n".join(report_lines(limits, damage))
            except (ValueError, KeyError) as exc:
                # The report needs values a normal FACEHARD shot always has;
                # say what was missing instead of showing an older shot's text.
                screens = f"FACEHD80's results screens could not be reproduced: {exc}"
            self.fh80_report_text.setPlainText(screens)
            self.screens_box.setVisible(True)
            self._render_damage(damage)
            audit_lines = [*damage.audit, ""]

        audit_lines += ["--- Ballistic-limit pipeline audit ---", *limits.audit]
        self.audit_text.setPlainText("\n".join(audit_lines))

    def _render_damage(self, damage) -> None:  # DamageOutputs
        # Header: PENTYP and the program's own description of it.
        self.pentyp_value.setText(f"PENTYP = {damage.pentyp}")
        lines = PENTYP_LINES.get(damage.pentyp)
        self.pentyp_label.setText(
            "\n".join(s.strip() for s in lines) if lines
            else "(FACEHD80 has no description for this value)"
        )

        # 'Effective' ballistic limit line + notes, verbatim.
        self.ebl_label.setText("\n".join([damage.ebl_line, *damage.ebl_notes]))

        # Geometry
        self.penflg_value.setText(_PENFLG_TEXT.get(damage.penflg, f"{damage.penflg}"))
        self.ex_value.setText(_fh80_angle(damage.ex_deg))
        self.obdf_value.setText(_fh80_angle(damage.obdf_deg))
        self.ob45_value.setText(f"{damage.ob45:.3f}")

        # Plug weights: FACEHD80 prints tenths of a pound, or one sentence
        # when no plug is ejected (FH80MAIN.BAS:1629-1634).
        has_plug = damage.normplugwt_lb > 0.05
        if has_plug:
            self.normplug_value.setText(f"{damage.normplugwt_lb:.1f}")
            self.deltaplug_value.setText(f"{damage.deltaplugwt_lb:.1f}")
            self.totplug_value.setText(f"{damage.totplugwt_lb:.1f}")
        else:
            self.normplug_value.setText(FH80_NO_PLUGS)
            self.deltaplug_value.setText("—")
            self.totplug_value.setText("—")

        # Velocities. "Normal Plug Velocity" is printed only when there is a
        # plug (FH80MAIN.BAS:1640); a negative VDPLUG is FACEHD80's
        # "Projectile Remaining Velocity NOT DEFINED".
        if has_plug and damage.vnplug_fps >= 0:
            self.vnplug_value.setText(f"{whole(damage.vnplug_fps)} ft/sec")
        else:
            self.vnplug_value.setText("—")
        if damage.vdplug_fps < 0 or not math.isfinite(damage.vdplug_fps):
            self.vdplug_value.setText(FH80_NOT_DEFINED)
            self.vr_value.setText(FH80_NOT_DEFINED)
            self.remvel_note.setText(FH80_REMVEL_NOT_DEFINED)
        else:
            self.vdplug_value.setText(_fh80_piece_velocity(damage.vdplug_fps))
            self.vr_value.setText(_fh80_piece_velocity(damage.vr_fps))
            self.remvel_note.setText(
                "Which pieces these two velocities belong to is said in the "
                "\"Proj Remaining Velocity\" lines of the results screen above."
            )

        # Damage flags
        inter = damage.intermediates

        def flag(name: str) -> str:
            value = inter.get(name)
            return "—" if value is None else str(int(value))

        self.nsbrk_value.setText(flag("NSBRK"))
        self.brk_value.setText(
            f"{flag('BRK')}   (DAMAGECALC value: {flag('BRK_DAMAGECALC')})")
        self.bdydm_value.setText(
            f"{flag('BDYDM')}   (DAMAGECALC value: {flag('BDYDM_DAMAGECALC')})")
        self.crtgd_value.setText(flag("CRTGD"))
        self.ndap_value.setText(_threshold_angle(inter.get("NDAP", -1.0)))
        self.crtapr_value.setText(_threshold_angle(inter.get("CRTAPR", -1.0)))

    def update_m79(self, run, context: dict) -> None:  # M79Run
        """Render one M79APCLC run (`M79APCLCKernel.run`).

        Every number is the one M79apclc.exe prints (`M79PostImpact.*_printed`),
        with the program's own sentences. `context` carries display metadata
        plus `table_row` (the M79lprnt.bas row, or None) and `kernel_notes`.
        """
        self.stack.setCurrentIndex(self._STACK_M79)
        self._show_warning(self.m79_warning_banner, context)
        post = run.post

        self.m79_bfpen_value.setText(post.regime_text)
        self.m79_outcome_value.setText(post.outcome_text)

        self.m79_nbl_value.setText(f"{post.nbl_printed_fps} feet/second")
        if post.nbl_nf_printed_fps is None:
            self.m79_nbl_nf_value.setText("NAVY B.L. (Always Nose-First)")
        else:
            self.m79_nbl_nf_value.setText(f"{post.nbl_nf_printed_fps} feet/second")
        self.m79_ratio_value.setText(
            f"{post.nbl_nf_ratio_printed:g} --- {post.vs_nbl_ratio_printed:g}")
        if post.energy_nbl_printed_fps is None:
            self.m79_vmin_value.setText("= TRUE NBL")
        else:
            self.m79_vmin_value.setText(
                f"{post.energy_nbl_printed_fps} feet/second -- ENERGY NBL/TRUE NBL "
                f"RATIO = {post.energy_nbl_ratio_printed:g}"
            )
        self.m79_energy_value.setText(
            f"{post.energy_density_printed} ft-lbs/in^3 (Actual Energy Density)")
        self.m79_energy_normal_value.setText(
            f"{post.energy_normal_printed} ft-lbs/in^3 (Normal Energy Density)")

        row = context.get("table_row")
        if row is None:
            self.m79_energy_nf_value.setText("— (M79LPRNT does not take these inputs)")
        elif not row.nf_columns_printed:
            # M79lprnt.bas:108-109 prints these words in place of the numbers.
            self.m79_energy_nf_value.setText("=NBL / =ENRGY / =ECSOB^2")
        else:
            self.m79_energy_nf_value.setText(
                f"{row.nbl_nf_printed_fps} / {row.energy_nf_printed} / "
                f"{row.energy_nf_normal_printed}"
            )

        self.m79_vs_value.setText(f"{post.vs_printed_fps} feet/second")
        self.m79_ob_value.setText(f"{post.ob_printed_deg:g} degrees")
        if post.penetrated:
            self.m79_ex_value.setText(f"{post.ex_printed_deg:g} degrees")
            self.m79_df_value.setText(f"{post.df_printed_deg:g} degrees")
            self.m79_vr_value.setText(f"{post.vr_printed_fps} feet/second")
        else:
            self.m79_ex_value.setText(M79_UNDEFINED)
            self.m79_df_value.setText(M79_UNDEFINED)
            self.m79_vr_value.setText(M79_UNDEFINED)

        self.m79_audit_text.setPlainText("\n".join(context.get("kernel_notes", [])))
        self.m79_provenance.setText(self._provenance_html(context))
