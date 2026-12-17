"""Calculation tab — inputs on the left, result + audit + citations on the right.

Inputs:
  - Gun & shell selectors (populated from the registry)
  - Muzzle velocity radio (new gun / avg gun / supercharge / manual)
  - Range with V_strike + AoF from the range table; KD-table estimator
    fallback; manual override
  - Armor selector + plate thickness
  - Compound-angle inputs: detailed or expert (raw θ_v / θ_h)
  - Kernel selector (FACEHARD / M79APCLC / De Marre / Krupp / USN Empirical),
    the Krupp row, and the questions FACEHD80.EXE itself asks: projectile
    class, body weight, nose coverings lost before impact, the 15-20 degree
    soft-cap answer, curved plate, backing

Result:
  - Naval Limit + bracket, Holing Limit + bracket (or "not modelled by this
    formula"), V_strike, verdict
  - Red banner for a refusal / undocumented plate quality; amber banner for
    a kernel warning or an incomplete bracket

Every audit starts with an "Inputs" block that identifies the shot (gun,
shell, armor, weights, thickness, each angle component, the options and
which of them the selected kernel does not use), and the Citations panel
lists the sources of the data records as well as of the formula.

This module does no ballistics. Every number shown comes from
`uncertainty.compute_shot`, `FacehardKernel.compute_shot`,
`M79APCLCKernel.run`, the compound-angle reducer, the range-table lookup
(`RegistryBundle.range_tables_for` chooses the table by muzzle velocity) or
`ballistics.kd.estimate_at_range`.
"""

from __future__ import annotations

import math
import textwrap
from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from alpheidae import __version__ as _ALPHEIDAE_VERSION
from alpheidae.ballistics.kd import (
    DEFAULT_DRAG_TABLE,
    DEFAULT_FORM_FACTOR,
    KdOutOfRange,
    estimate_at_range,
)
from alpheidae.ballistics.range_table import BallisticLookup, lookup
from alpheidae.calc.facehard import projectile_menu
from alpheidae.calc.facehard.armor_info import FH80ArmorIndex
from alpheidae.calc.facehard.nbl_pipeline import (
    body_weight_problem,
    caphd_for,
    resolve_nose_coverings,
)
from alpheidae.calc.facehard.projectile_data import get_projectile
from alpheidae.calc.facehard.qb import f32
from alpheidae.calc.kernels import ShotInputs
from alpheidae.calc.result import BoundedResult, Result
from alpheidae.calc.uncertainty import compute_shot
from alpheidae.data.models import Armor, Gun, RangeTable, Shell
from alpheidae.data.registry import RegistryBundle
from alpheidae.geometry.compound_angle import (
    DetailedAngleInputs,
    ObliquityBreakdown,
    TargetClass,
    expert_obliquity,
    reduce_to_net_obliquity,
)
from alpheidae.gui.bearing_view import BearingSweepRequest
from alpheidae.gui.chart_view import PlotRequest
from alpheidae.gui.view_common import (
    BACKING_METAL_TYPES,
    BANNER_REFUSAL_STYLE,
    BANNER_WARNING_STYLE,
    FH80_ABOVE_CEILING,
    HBL_NOT_MODELLED,
    KERNEL_NAMES,
    KRUPP_ROWS,
    KernelChoice,
    above_fh80_ceiling,
    applicability_warning,
    bulleted,
    citations_html,
    data_provenance,
    facehard_class_text,
    facehard_option_lines,
    fmt_bound,
    fmt_bounded_hbl,
    fmt_bracket,
    fmt_fps,
    fmt_nbl,
    fmt_pct_of_limit,
    fmt_signed_deg,
    is_facehard_result,
    krupp_row_label,
    refusal_reason,
    secondary,
    verdict_text,
    warning_lines,
    whole,
)

__all__ = ["KERNEL_NAMES", "CalcView"]


# FACEHD80's own prompts (FH80MAIN.BAS / FH80SBM1.BAS / FH80SBM2.BAS), used
# as the labels of the fields that answer them.
_Q_BODY_WEIGHT = (
    "Projectile body weight (WB), pounds (Maximum=WT & Minimum=WT/2):"
)                                                               # SBM2:360
_Q_CAP_REMOVED = "Has the AP Cap (and all other nose coverings) been removed?"  # MAIN:318
_Q_HOOD_REMOVED = "Have both Hood, if any, and Windscreen been removed?"        # MAIN:361
_Q_CAPHD_REMOVED = "Have the Windscreen and Cap Head been removed?"             # MAIN:329
_Q_CAPHD_WEIGHT = "Combined Windscreen and Cap Head Weights (WCH), pounds:"     # MAIN:345
_Q_WINDSCREEN_REMOVED = "Has only the Windscreen, if any, been removed?"        # MAIN:367
_Q_WINDSCREEN_WEIGHT = "Windscreen Weight (WW), pounds:"                        # MAIN:375
_Q_ZOMR_HEAD = "INSIDE SOFT AP CAP & HOOD 15-20 DEGREE SHATTER ZONE OF MIXED RESULTS."  # MAIN:538
_Q_ZOMR = "Do you wish the projectile's SOFT AP cap or HOOD to work?"           # MAIN:540
_Q_CURVED = "Is plate strongly curved (part of dome, cylinder, ellipse, etc.)?"  # MAIN:229
_Q_BACKING = "Is there any backing material behind the face-hardened plate?"    # MAIN:231
_Q_WOOD = "Thickness of wood backing, inches (0 = NONE):"                       # SBM1:521
_Q_CEMENT = "Thickness of cement-type backing, inches (0 = NONE):"              # SBM1:532
_Q_METAL = "Total thickness of all metal backing, inches (0 = NONE):"           # SBM1:543
_Q_METAL_TYPE = "Select general type of backing plate from the following table:"  # SBM2:47
_Q_PLATES = "Number of (laminated) metal backing plates:"                       # MAIN:252

_CLASS_NOT_MAPPED = "(not mapped — choose)"

# What the tab shows when the program starts (see _select_reference_case).
_REFERENCE_GUN = "US_16in_50_Mk7"
_REFERENCE_SHELL = "US_AP_Mk8"
_REFERENCE_ARMOR = "US_ClassA_WWII"


def _on_lines(text: str, width: int = 46) -> str:
    """A caption for a check box, broken at spaces into lines of at most
    `width` characters. A check box cannot word-wrap, and FACEHD80's
    questions are long enough to force the input pane to scroll sideways;
    the wording itself is not touched."""
    return "\n".join(textwrap.wrap(text, width))


def _wrapped(text: str) -> QLabel:
    """A word-wrapped label for a form row (FACEHD80's prompts are long)."""
    label = QLabel(text)
    label.setWordWrap(True)
    # Wide enough that a prompt is not broken after two or three words,
    # narrow enough for the input pane at the default window size.
    label.setMinimumWidth(300)
    return label


def _compact(combo: QComboBox, chars: int = 26) -> QComboBox:
    """Keep a combo box from being as wide as its longest entry (the full
    text is in the drop-down list); it still stretches with the pane."""
    combo.setSizeAdjustPolicy(
        QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(chars)
    return combo


def _audit_header_lines() -> list[str]:
    """Banner stamped at the top of every audit dump: the running version,
    so a copied audit says which build produced it."""
    return [
        f"Alpheidae v{_ALPHEIDAE_VERSION}",
        "=" * 50,
    ]


def _class_code(nation: int, index: int) -> int:
    """(nation, projectile) packed into one int for combo item data — Qt's
    QVariant does not round-trip a tuple reliably."""
    return int(nation) * 100 + int(index)


def _decode_class(code: object) -> tuple[int, int] | None:
    if not code:
        return None
    nation, index = divmod(int(code), 100)
    return nation, index


@dataclass(frozen=True, slots=True)
class _Ballistics:
    """Striking velocity and angle of fall for the current inputs, with
    where they came from. `ok` False means neither could be resolved."""

    ok: bool
    v_fps: float = math.nan
    aof_deg: float = math.nan
    source: str = ""                       # short label for the result pane
    range_yd: float | None = None          # None for the manual override
    range_table: RangeTable | None = None
    audit: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()            # shown next to the result (amber)
    failure: str = ""                      # why unresolved (ok False)


@dataclass(frozen=True, slots=True)
class _PostImpact:
    """What goes to the Damage tab for one shot: FACEHARD's or M79APCLC's own
    post-impact output, or nothing — with the reason. For a FACEHARD shot
    whose damage outputs are unavailable (no body weight), `reason` says why
    while the limits still go to the tab."""

    kind: str                      # "facehard" | "m79" | "none"
    payload: object | None = None  # FacehardShot | M79Run
    context: dict | None = None
    reason: str = ""


@dataclass(frozen=True, slots=True)
class _Shot:
    """One assembled shot: what the audit's Inputs block describes."""

    gun: Gun
    shell: Shell
    armor: Armor
    ballistics: _Ballistics
    angle_inputs: DetailedAngleInputs | None   # None in expert mode
    breakdown: ObliquityBreakdown
    inputs: ShotInputs
    choice: KernelChoice
    fh_class: tuple[int, int] | None
    body_weight_origin: str
    mv_text: str


class CalcView(QWidget):
    plot_requested = Signal(object)
    """Arg: chart_view.PlotRequest."""

    bearing_sweep_requested = Signal(object)
    """Arg: bearing_view.BearingSweepRequest."""

    damage_computed = Signal(object, object)
    """FACEHARD shot computed. Args: (FacehardShot, context_dict). The shot
    always carries the limits; its damage outputs may be unavailable (no body
    weight, or FACEHD80 itself stops), which the Damage tab then says."""

    m79_post_impact_computed = Signal(object, object)
    """M79APCLC shot computed. Args: (M79Run, context_dict)."""

    damage_unavailable = Signal(str)
    """No post-impact output: a kernel without one, a refusal, bounds only,
    or no result at all. Carries the reason."""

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
        self._select_reference_case()
        self._on_kernel_changed()

    def _select_reference_case(self) -> None:
        """Start on the reference case — 16"/50 Mk 7, AP Mk 8, Class A — for
        which the registry holds the BuOrd range table, so that the first
        Calculate gives a result. Any of the three that the registry does not
        have is left at the first entry of its list."""
        for combo, wanted in (
            (self.gun_combo, _REFERENCE_GUN),       # fills the shell list
            (self.shell_combo, _REFERENCE_SHELL),
            (self.armor_combo, _REFERENCE_ARMOR),
        ):
            index = combo.findData(wanted)
            if index >= 0:
                combo.setCurrentIndex(index)

    # --- Registry hot-reload (Item 10c) -------------------------------------

    def _fill_gun_combo(self) -> None:
        for gun_id, gun in sorted(self.registry.guns.items()):
            label = f"{gun.nation} — {gun.name} ({gun.year_introduced or '?'})"
            if self.registry.is_user_gun(gun_id):
                label += "  (user)"
            self.gun_combo.addItem(label, gun_id)

    def _fill_armor_combo(self) -> None:
        for armor_id, armor in sorted(self.registry.armors.items()):
            label = f"{armor.nation} — {armor.name}"
            if any(
                block is not None and not block.is_sourced
                for block in (armor.pqf_facehard, armor.pqf_m79apclc)
            ):
                label = "⚠ " + label + " (PQF unsourced)"
            if self.registry.is_user_armor(armor_id):
                label += "  (user)"
            self.armor_combo.addItem(label, armor_id)

    def replace_registry(self, registry: RegistryBundle) -> None:
        """Rebuild gun + armor dropdowns from a new registry.

        Called by MainWindow after Add Gun / Add Armor / Reload Data so user
        entries appear in the dropdowns without an app restart. User-origin
        entries are flagged with a `(user)` suffix.

        The form is kept: the selections, and — when the same gun and shell
        are still there — what the user entered for FACEHARD (a body weight
        typed in, a projectile class chosen, the nose-covering answers). A
        field the user had not touched follows the reloaded record.
        """
        # What is entered now, and what the OLD record prefilled, so that
        # after the reload "edited by the user" can be told from "still the
        # record's default".
        old_shell = self._current_shell()
        entered = {
            "key": (self.gun_combo.currentData(), self.shell_combo.currentData()),
            "wb": self.body_weight_spin.value(),
            "wb_was_record": self._body_weight_origin(old_shell).startswith(
                ("shell record", "unknown — the shell record gives none"))
            if old_shell is not None else True,
            "class": self.fh_class_combo.currentData(),
            "class_was_record": self._fh_class() == self._record_class(old_shell),
            "cap": self.cap_removed_check.isChecked(),
            "caphd": self.caphd_removed_check.isChecked(),
            "caphd_weight": self.caphd_weight_spin.value(),
            "windscreen": self.windscreen_removed_check.isChecked(),
            "windscreen_weight": self.windscreen_weight_spin.value(),
        }

        self.registry = registry
        # Preserve current selections so a save/reload doesn't reset the form.
        prev_gun = self.gun_combo.currentData()
        prev_armor = self.armor_combo.currentData()
        self.gun_combo.blockSignals(True)
        self.gun_combo.clear()
        self._fill_gun_combo()
        if prev_gun:
            idx = self.gun_combo.findData(prev_gun)
            if idx >= 0:
                self.gun_combo.setCurrentIndex(idx)
        self.gun_combo.blockSignals(False)

        self.armor_combo.blockSignals(True)
        self.armor_combo.clear()
        self._fill_armor_combo()
        if prev_armor:
            idx = self.armor_combo.findData(prev_armor)
            if idx >= 0:
                self.armor_combo.setCurrentIndex(idx)
        self.armor_combo.blockSignals(False)

        self._refresh_shell_choices()      # the reloaded record's defaults
        if (self.gun_combo.currentData(), self.shell_combo.currentData()) == entered["key"]:
            self._restore_facehard_entries(entered)

    def _restore_facehard_entries(self, entered: dict) -> None:
        """Put back what the user had entered for FACEHARD before a reload."""
        if not entered["wb_was_record"]:
            self.body_weight_spin.setValue(entered["wb"])
        if not entered["class_was_record"]:
            index = self.fh_class_combo.findData(entered["class"])
            if index >= 0:
                self.fh_class_combo.setCurrentIndex(index)
        for check, key in (
            (self.cap_removed_check, "cap"),
            (self.caphd_removed_check, "caphd"),
            (self.windscreen_removed_check, "windscreen"),
        ):
            check.setChecked(entered[key])
        self.caphd_weight_spin.setValue(entered["caphd_weight"])
        self.windscreen_weight_spin.setValue(entered["windscreen_weight"])
        self._refresh_nose_controls()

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
        self.gun_combo = _compact(QComboBox())
        self._fill_gun_combo()
        self.gun_combo.currentIndexChanged.connect(self._refresh_shell_choices)
        gun_form.addRow("Gun:", self.gun_combo)

        self.shell_combo = _compact(QComboBox())
        self.shell_combo.currentIndexChanged.connect(self._on_shell_changed)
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
        self.mv_group = QButtonGroup(self)
        for rb in (self.mv_radio_new, self.mv_radio_avg,
                   self.mv_radio_super, self.mv_radio_manual):
            self.mv_group.addButton(rb)
        self.mv_group.buttonClicked.connect(self._refresh_range_table_lookup)
        self.mv_manual.valueChanged.connect(self._refresh_range_table_lookup)
        mv_row.setToolTip(
            "Muzzle velocity of the shot. A range table is used only if it was "
            "computed for this muzzle velocity (its striking velocities and "
            "angles of fall belong to that velocity alone); the KD-table "
            "estimator flies the shot at it. \"manual\" lets a table for "
            "another muzzle velocity be selected by entering that velocity."
        )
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
        self.vstrike_label.setWordWrap(True)
        range_form.addRow("V_strike (auto):", self.vstrike_label)
        self.aof_label = QLabel("(no range table)")
        self.aof_label.setWordWrap(True)
        range_form.addRow("AoF (auto):", self.aof_label)

        # KD-table fallback estimator: active only when no range table gives
        # a value at the requested range AND this box is on.
        self.kd_estimate_check = QCheckBox(_on_lines(
            "Estimate AoF + V_strike via KD-table when range table absent"
        ))
        self.kd_estimate_check.setToolTip(
            f"Falls back to a trajectory computed with Jurens's 1984 "
            f"{DEFAULT_DRAG_TABLE} drag table (form factor "
            f"{DEFAULT_FORM_FACTOR:g}, not fitted to this shell) when no range "
            "table for the selected muzzle velocity covers the requested "
            "range. It is an "
            "ESTIMATE: against the published range tables the project holds, "
            "an unfitted form factor gave errors of several percent in "
            "striking velocity and of the order of 1° in angle of fall "
            "(validation report in the project repository, "
            "Docs/v1.7-kd-validation-report.txt)."
        )
        self.kd_estimate_check.toggled.connect(self._refresh_range_table_lookup)
        range_form.addRow(self.kd_estimate_check)

        # "&&": a single "&" in a check-box caption is a keyboard-shortcut mark.
        self.override_check = QCheckBox("Override V_strike && AoF (manual entry)")
        self.override_check.toggled.connect(self._on_override_toggled)
        range_form.addRow(self.override_check)

        self.vstrike_manual = QDoubleSpinBox()
        self.vstrike_manual.setRange(1.0, 4000.0)
        self.vstrike_manual.setSuffix(" fps")
        self.vstrike_manual.setValue(1740.0)
        self.vstrike_manual.setEnabled(False)
        self.vstrike_manual.setToolTip(
            "FACEHARD takes a whole number of ft/sec from 1 to 4000 and "
            "rounds what is entered here; the rounding is reported in the audit."
        )
        range_form.addRow("V_strike (manual):", self.vstrike_manual)

        self.aof_manual = QDoubleSpinBox()
        self.aof_manual.setRange(0.0, 89.0)
        self.aof_manual.setSuffix(" °")
        self.aof_manual.setSingleStep(0.5)
        self.aof_manual.setValue(14.92)
        self.aof_manual.setEnabled(False)
        self.aof_manual.valueChanged.connect(self._refresh_range_table_lookup)
        range_form.addRow("AoF (manual):", self.aof_manual)
        layout.addWidget(range_box)

        # --- Armor / thickness ---------------------------------------------
        armor_box = QGroupBox("Armor")
        armor_form = QFormLayout(armor_box)
        self.armor_combo = _compact(QComboBox())
        self._fill_armor_combo()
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
        self.detailed_radio = QRadioButton("Detailed (plate + ship attitude)")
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

        # --- Kernel selector -------------------------------------------------
        kernel_box = QGroupBox("Calculation")
        kernel_form = QFormLayout(kernel_box)
        self.kernel_combo = QComboBox()
        for k in KERNEL_NAMES:
            self.kernel_combo.addItem(k)
        self.kernel_combo.currentIndexChanged.connect(self._on_kernel_changed)
        kernel_form.addRow("Kernel:", self.kernel_combo)

        self.krupp_row_combo = _compact(QComboBox())
        for text, state in KRUPP_ROWS:
            self.krupp_row_combo.addItem(text, state.value)
        self.krupp_row_combo.setToolTip(
            "Krupp All-Purpose only. G.Kdos. 100 gives two coefficients "
            "against face-hardened KC n/A: one for the projectile coming "
            "through INTACT, one for it coming through BROKEN. A homogeneous "
            "plate (Wh) has a single row, used whichever is selected. The row "
            "used is named in the audit."
        )
        kernel_form.addRow("Krupp row:", self.krupp_row_combo)
        layout.addWidget(kernel_box)

        layout.addWidget(self._build_facehard_box())

        # --- Buttons ---------------------------------------------------------
        self.calc_button = QPushButton("Calculate")
        self.calc_button.clicked.connect(self.calculate)
        bf = self.calc_button.font()
        bf.setBold(True)
        self.calc_button.setFont(bf)
        layout.addWidget(self.calc_button)

        self.plot_button = QPushButton("Plot vs Range →")
        self.plot_button.clicked.connect(self._on_plot_clicked)
        layout.addWidget(self.plot_button)

        self.sweep_button = QPushButton("Sweep all bearings →")
        self.sweep_button.setToolTip(
            "Run the kernel across all relative bearings 0..360° and display "
            "as a polar wind-rose chart with a per-bearing table. Uses the "
            "detailed angle inputs; in expert mode it sweeps a vertical plate "
            "and says so."
        )
        self.sweep_button.clicked.connect(self._on_sweep_clicked)
        layout.addWidget(self.sweep_button)

        layout.addStretch()

        scroll.setWidget(body)
        return scroll

    def _build_facehard_box(self) -> QGroupBox:
        """The questions FACEHD80.EXE asks beyond gun, plate and impact."""
        self.facehard_box = QGroupBox("FACEHARD inputs (the program's own questions)")
        form = QFormLayout(self.facehard_box)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)

        # Projectile class: Okun's own menu text per nation.
        self.fh_class_combo = _compact(QComboBox())
        self.fh_class_combo.setToolTip(
            "FACEHARD's projectile parameters belong to one of the classes "
            "its menus list (text is Okun's own). The default is the class "
            "the shell record names; where the record names none, choose one "
            "here — FACEHARD refuses rather than guess."
        )
        self.fh_class_combo.currentIndexChanged.connect(self._on_fh_class_changed)
        form.addRow(_wrapped("FACEHARD projectile class:"), self.fh_class_combo)
        self.fh_class_text = QLabel("")
        self.fh_class_text.setWordWrap(True)
        form.addRow(self.fh_class_text)
        # The shell record's own notes: which Mods / Marks the default class
        # stands for, and the candidate classes where none is claimed.
        # (They can run to many lines, so they get a small scrolling box.)
        self.fh_class_notes = QPlainTextEdit()
        self.fh_class_notes.setReadOnly(True)
        self.fh_class_notes.setMaximumHeight(120)
        self.fh_class_notes.setVisible(False)
        form.addRow(self.fh_class_notes)

        # Body weight.
        self.body_weight_spin = QDoubleSpinBox()
        self.body_weight_spin.setRange(0.0, 100000.0)
        self.body_weight_spin.setDecimals(3)
        self.body_weight_spin.setSuffix(" lb")
        self.body_weight_spin.setSpecialValueText("unknown")
        self.body_weight_spin.setToolTip(
            "WB: the projectile without AP cap, hood or windscreen. Prefilled "
            "from the shell record; \"unknown\" (0) when the record has none. "
            "FACEHD80 accepts WT/2 <= WB <= WT, and WB = WT means the shell "
            "has no nose coverings. Without WB, FACEHARD refuses a soft-capped "
            "or hooded class and the post-impact results are unavailable."
        )
        self.body_weight_spin.valueChanged.connect(self._on_body_weight_changed)
        form.addRow(_wrapped(_Q_BODY_WEIGHT), self.body_weight_spin)
        # Says what WB is whenever it is missing (amber) or outside FACEHD80's
        # gate (red): without it most of the Damage tab cannot be worked out.
        self.body_weight_hint = QLabel("")
        self.body_weight_hint.setWordWrap(True)
        self.body_weight_hint.setVisible(False)
        form.addRow(self.body_weight_hint)

        # Nose coverings lost before impact (FH80MAIN.BAS:286-402).
        self.nose_box = QGroupBox("Nose coverings lost before impact")
        nose_form = QFormLayout(self.nose_box)
        nose_form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.cap_removed_check = QCheckBox(_on_lines(_Q_CAP_REMOVED))
        self.cap_removed_check.toggled.connect(self._refresh_nose_controls)
        nose_form.addRow(self.cap_removed_check)

        self.caphd_removed_check = QCheckBox(_on_lines(_Q_CAPHD_REMOVED))
        self.caphd_removed_check.setToolTip(
            "Japanese 'diving' Type 88 / 91 / 1 AP projectiles only (FACEHARD "
            "Japan 8-10). They had a removable nose tip, the cap head, held on "
            "by the windscreen: loss of the windscreen always caused loss of "
            "the cap head (FH80MAIN.BAS:293-297). For the capped types "
            "(CAPHD = 2, Japan 8 and 9) most of the AP cap stays on and "
            "FACEHD80 asks the combined weight lost; the uncapped 15.5 / "
            "20.3 cm Type 91 (CAPHD = 1, Japan 10) is left as its flat-nosed "
            "body."
        )
        self.caphd_removed_check.toggled.connect(self._refresh_nose_controls)
        nose_form.addRow(self.caphd_removed_check)
        self.caphd_weight_spin = QDoubleSpinBox()
        self.caphd_weight_spin.setRange(0.0, 100000.0)
        self.caphd_weight_spin.setDecimals(2)
        self.caphd_weight_spin.setSuffix(" lb")
        self.caphd_weight_spin.setToolTip(
            "FACEHD80 accepts 0 <= WCH < WT - WB (FH80MAIN.BAS:345-351).")
        nose_form.addRow(_wrapped(_Q_CAPHD_WEIGHT), self.caphd_weight_spin)

        self.windscreen_removed_check = QCheckBox(_on_lines(_Q_WINDSCREEN_REMOVED))
        self.windscreen_removed_check.toggled.connect(self._refresh_nose_controls)
        nose_form.addRow(self.windscreen_removed_check)
        self.windscreen_weight_spin = QDoubleSpinBox()
        self.windscreen_weight_spin.setRange(0.0, 100000.0)
        self.windscreen_weight_spin.setDecimals(2)
        self.windscreen_weight_spin.setSuffix(" lb")
        self.windscreen_weight_spin.setToolTip(
            "FACEHD80 accepts 0 <= WW <= WT - WB, and less than that for a "
            "capped or hooded shell (FH80MAIN.BAS:375-383).")
        nose_form.addRow(_wrapped(_Q_WINDSCREEN_WEIGHT), self.windscreen_weight_spin)

        self.nose_hint = secondary(QLabel(""))
        self.nose_hint.setWordWrap(True)
        nose_form.addRow(self.nose_hint)
        form.addRow(self.nose_box)

        # The 15-20 degree soft-cap question (FH80MAIN.BAS:536-545).
        self.softcap_works_check = QCheckBox(_on_lines(_Q_ZOMR))
        self.softcap_works_check.setChecked(True)
        self.softcap_works_check.setEnabled(False)
        self.softcap_works_check.toggled.connect(self._on_zomr_toggled)
        form.addRow(self.softcap_works_check)
        self.zomr_note = secondary(QLabel(""))
        self.zomr_note.setWordWrap(True)
        form.addRow(self.zomr_note)
        self._set_zomr_applicable(False)

        # Curved plate (FH80MAIN.BAS:226-230).
        self.curved_plate_check = QCheckBox(_on_lines(_Q_CURVED))
        self.curved_plate_check.setToolTip(
            "FACEHARD's curved-plate rule (FH80MAIN.BAS:226-230, 978-979): a "
            "curved face-hardened plate eliminates body damage to steel "
            "projectiles at OB > 45° when the striking velocity is between "
            "the holing and Navy limits; if shatter occurs it is nose-only."
        )
        form.addRow(self.curved_plate_check)

        # Backing (FH80MAIN.BAS:231-263, SUB ARMORBACK).
        # A group-box title cannot wrap: the question goes inside, and the
        # box's own tick is the answer.
        self.backing_group = QGroupBox("Backing material (tick = yes)")
        self.backing_group.setCheckable(True)
        self.backing_group.setChecked(False)
        self.backing_group.setToolTip(
            "Wood, cement and metal layers behind the plate add to the "
            "effective thickness only; they do not change projectile damage "
            "(FH80MAIN.BAS:239-263). FACEHD80 accepts any thickness from 0 up "
            "and any whole number of plates from 1 up."
        )
        backing_form = QFormLayout(self.backing_group)
        backing_form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.backing_question = _wrapped(_Q_BACKING)
        backing_form.addRow(self.backing_question)
        self.backing_wood_spin = QDoubleSpinBox()
        self.backing_wood_spin.setRange(0.0, 1000.0)
        self.backing_wood_spin.setSingleStep(0.5)
        self.backing_wood_spin.setSuffix(" in")
        backing_form.addRow(_wrapped(_Q_WOOD), self.backing_wood_spin)
        self.backing_cement_spin = QDoubleSpinBox()
        self.backing_cement_spin.setRange(0.0, 1000.0)
        self.backing_cement_spin.setSingleStep(0.5)
        self.backing_cement_spin.setSuffix(" in")
        backing_form.addRow(_wrapped(_Q_CEMENT), self.backing_cement_spin)
        self.backing_metal_spin = QDoubleSpinBox()
        self.backing_metal_spin.setRange(0.0, 1000.0)
        self.backing_metal_spin.setSingleStep(0.25)
        self.backing_metal_spin.setSuffix(" in")
        backing_form.addRow(_wrapped(_Q_METAL), self.backing_metal_spin)
        self.backing_metal_type_combo = _compact(QComboBox())
        for i, text in enumerate(BACKING_METAL_TYPES, start=1):
            self.backing_metal_type_combo.addItem(f"{i}. {text}")
        self.backing_metal_type_combo.setCurrentIndex(4)  # 5. Special Treatment steels
        backing_form.addRow(_wrapped(_Q_METAL_TYPE), self.backing_metal_type_combo)
        self.backing_num_plates_spin = QSpinBox()
        self.backing_num_plates_spin.setRange(1, 99)
        self.backing_num_plates_spin.setValue(1)
        backing_form.addRow(_wrapped(_Q_PLATES), self.backing_num_plates_spin)
        form.addRow(self.backing_group)

        return self.facehard_box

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

        # The angle of fall has ONE source: the range table, the KD estimate
        # or the manual override above. It is shown here, never entered here.
        self.aof_used_label = QLabel("—")
        self.aof_used_label.setWordWrap(True)
        self.aof_used_label.setToolTip(
            "Angle of fall used for the reduction: below the horizontal, "
            "descending. It comes from the range table, the KD estimate or "
            "the manual override in the box above — to change it, use the "
            "override."
        )
        form.addRow("Angle of fall (used):", self.aof_used_label)

        self.target_class_combo = QComboBox()
        for tc in TargetClass:
            self.target_class_combo.addItem(tc.value, tc.value)
        self.target_class_combo.setToolTip(
            "belt, turret_face, barbette, conning_tower and bulkhead are all "
            "side plates built the same way (bulkhead = a LONGITUDINAL "
            "bulkhead, parallel to the belt). transverse_bulkhead is a plate "
            "across the ship, facing the bow when the firer is forward of the "
            "beam and the stern otherwise. deck is a horizontal plate."
        )
        form.addRow("Target plate class:", self.target_class_combo)

        self.target_angle = _spin(0.0, 180.0, 90.0, 5.0)
        self.target_angle.setToolTip(
            "US Navy convention: the relative bearing of the firer from the "
            "target's bow. 0° = target bow-on to the firer, 90° = perfect "
            "broadside, 180° = stern-on."
        )
        form.addRow("Target angle:", self.target_angle)

        self.belt_inc = _spin(-30.0, 30.0, 0.0, 1.0)
        self.belt_inc.setToolTip(
            "Tilt of the plate from the vertical. + = top edge toward the "
            "firer (for a side plate: top edge OUTBOARD), so the face looks "
            "slightly down: the WWII inclined belt (Iowa +19°, Yamato +20°). "
            "It ADDS to the angle of fall at broadside. A plate whose top "
            "leans away from the firer (a sloped-back turret face) takes a "
            "negative value. Used for side plates and transverse bulkheads; "
            "not used for a deck."
        )
        form.addRow("Plate inclination:", self.belt_inc)

        self.deck_inc = _spin(-30.0, 30.0, 0.0, 1.0)
        self.deck_inc.setToolTip(
            "Athwartships slope of a deck. + = sloped down toward outboard on "
            "the struck side (camber), which turns the deck toward a firer on "
            "the beam. Used only for the deck class."
        )
        form.addRow("Deck inclination:", self.deck_inc)

        self.target_heel = _spin(-30.0, 30.0, 0.0, 0.5)
        self.target_heel.setToolTip(
            "+ = the ship heels TOWARD the firer (struck side down, top of "
            "the struck side leaning out). For a side plate this acts exactly "
            "like plate inclination; for a deck it turns the deck toward the "
            "firer; a transverse bulkhead is not affected."
        )
        form.addRow("Target heel:", self.target_heel)

        self.target_pitch = _spin(-15.0, 15.0, 0.0, 0.5)
        self.target_pitch.setToolTip(
            "+ = bow up. No effect on a vertical side plate; on an inclined "
            "plate a small one at broadside and a larger one off the beam "
            "(about a degree for 5° of pitch on a 19° belt at a 60° target "
            "angle); a deck is tilted away "
            "from a firer ahead and toward a firer astern; a bow-facing "
            "transverse bulkhead has its face turned upward."
        )
        form.addRow("Target pitch:", self.target_pitch)

        self.flare_spin = _spin(-30.0, 30.0, 0.0, 1.0)
        self.flare_spin.setToolTip(
            "Plan-view angle of a side plate's normal from the ship's beam. "
            "+ = the plate faces toward the BOW (plating on the forward "
            "taper), - = toward the stern. θ_h = (90° - target angle) - hull "
            "flare (+ ½·yaw): at broadside either sign adds |flare| of "
            "horizontal obliquity; off the beam it adds on one side and "
            "subtracts on the other. Not used for a deck or a transverse "
            "bulkhead."
        )
        form.addRow("Hull flare:", self.flare_spin)

        self.yaw_spin = _spin(-15.0, 15.0, 0.0, 0.5)
        self.yaw_spin.setToolTip(
            "Projectile yaw (axis not along the line of flight), horizontal "
            "plane only. Per Okun's half-magnitude rule a small yaw shifts "
            "the effective direction of approach by HALF its magnitude; + = "
            "toward the target's bow. The rule is stated for yaw up to 10°; "
            "beyond that the audit carries a warning."
        )
        form.addRow("Yaw:", self.yaw_spin)
        return w

    def _build_expert_angle_panel(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setContentsMargins(0, 0, 0, 0)
        tip = (
            "Expert mode: θ_v and θ_h are entered already reduced to "
            "from-normal form (0° = square-on) and combined by Okun's cosine "
            "product, cos θ_net = cos θ_v · cos θ_h. The angle of fall and "
            "the detailed inputs are not used."
        )
        self.theta_v_spin = QDoubleSpinBox()
        self.theta_v_spin.setRange(0.0, 89.0)
        self.theta_v_spin.setSuffix(" ° from-normal")
        self.theta_v_spin.setToolTip(tip)
        form.addRow("θ_v:", self.theta_v_spin)
        self.theta_h_spin = QDoubleSpinBox()
        self.theta_h_spin.setRange(0.0, 89.0)
        self.theta_h_spin.setSuffix(" ° from-normal")
        self.theta_h_spin.setToolTip(tip)
        form.addRow("θ_h:", self.theta_h_spin)
        return w

    def _on_angle_mode_toggled(self, _checked: bool) -> None:
        self.angle_stack.setCurrentIndex(0 if self.detailed_radio.isChecked() else 1)

    # --- Result pane ---------------------------------------------------------

    def _build_result_pane(self) -> QWidget:
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 8, 8, 8)

        # Red: there is no single-value answer (refusal, undocumented plate
        # quality, or no result at all).
        self.banner = QLabel("")
        self.banner.setStyleSheet(BANNER_REFUSAL_STYLE)
        self.banner.setWordWrap(True)
        self.banner.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.banner.setVisible(False)
        layout.addWidget(self.banner)

        # Amber: there is an answer, with something the reader must know. A
        # kernel's own statement can be long (M79APCLC's is some 700
        # characters): word-wrapped, one note per line, selectable.
        self.warn_banner = QLabel("")
        self.warn_banner.setStyleSheet(BANNER_WARNING_STYLE)
        self.warn_banner.setWordWrap(True)
        self.warn_banner.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        self.warn_banner.setVisible(False)
        layout.addWidget(self.warn_banner)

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
        for lbl in (self.result_nbl_bracket, self.result_hbl_bracket,
                    self.result_vstrike, self.result_verdict):
            lbl.setWordWrap(True)
        font_bold = self.result_verdict.font()
        font_bold.setBold(True)
        self.result_verdict.setFont(font_bold)
        rform.addRow("Naval Limit (NBL):", self.result_nbl)
        rform.addRow("  bracket:", self.result_nbl_bracket)
        rform.addRow("Holing Limit (HBL):", self.result_hbl)
        rform.addRow("  bracket:", self.result_hbl_bracket)
        rform.addRow("V_strike:", self.result_vstrike)
        rform.addRow("V_strike as % of limit:", self.result_pct)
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
        cite_scroll = QScrollArea()
        cite_scroll.setWidgetResizable(True)
        cite_scroll.setWidget(self.citations_label)
        cite_scroll.setMaximumHeight(170)
        cite_layout.addWidget(cite_scroll)
        layout.addWidget(cite_box)

        return body

    # --- Selection helpers ---------------------------------------------------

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
        self.shell_combo.blockSignals(True)
        self.shell_combo.clear()
        if gun is not None:
            for s in gun.shells:
                label = f"{s.id} — {s.type.value} {s.weight_lb:.0f} lb"
                self.shell_combo.addItem(label, s.id)
            # Preserve the selected shell across registry reloads (F5).
            if prev_shell:
                idx = self.shell_combo.findData(prev_shell)
                if idx >= 0:
                    self.shell_combo.setCurrentIndex(idx)
        self.shell_combo.blockSignals(False)
        self._on_shell_changed()

    def _on_shell_changed(self) -> None:
        """A different shell: its record's body weight and FACEHARD class
        become the defaults, and the nose-covering answers start again."""
        shell = self._current_shell()
        self.body_weight_spin.blockSignals(True)
        self.body_weight_spin.setValue(
            float(shell.body_weight_lb) if shell and shell.body_weight_lb else 0.0)
        self.body_weight_spin.blockSignals(False)
        for check in (self.cap_removed_check, self.caphd_removed_check,
                      self.windscreen_removed_check):
            check.blockSignals(True)
            check.setChecked(False)
            check.blockSignals(False)
        self.caphd_weight_spin.setValue(0.0)
        self.windscreen_weight_spin.setValue(0.0)
        self._set_zomr_applicable(False)
        notes = (shell.notes or "").strip() if shell is not None else ""
        self.fh_class_notes.setPlainText("Shell record notes: " + notes if notes else "")
        self.fh_class_notes.setVisible(bool(notes))
        self._fill_fh_class_combo(shell)
        self._on_fh_class_changed()
        self._refresh_range_table_lookup()

    # --- FACEHARD projectile class ---------------------------------------------

    def _fill_fh_class_combo(self, shell: Shell | None) -> None:
        combo = self.fh_class_combo
        combo.blockSignals(True)
        combo.clear()
        if shell is not None:
            nation = shell.fh80_nation_index
            index = shell.fh80_projectile_index
            nations = (
                [nation] if nation in projectile_menu.MENU_LINES
                else sorted(projectile_menu.MENU_LINES)
            )
            record_code = (
                _class_code(nation, index)
                if nation is not None and index is not None
                and (nation, index) in projectile_menu.PROJECTILE_MENU
                else 0
            )
            if not record_code:
                combo.addItem(_CLASS_NOT_MAPPED, 0)
                combo.setItemData(
                    0,
                    "The shell record names no FACEHARD projectile class. "
                    "Choose the class from Okun's menu; until then FACEHARD "
                    "refuses this shell.",
                    Qt.ItemDataRole.ToolTipRole,
                )
            for n in nations:
                prefix = "" if len(nations) == 1 else f"{projectile_menu.nation_name(n)} "
                for idx, label in projectile_menu.menu_entries(n):
                    combo.addItem(f"{prefix}{idx}. {label}", _class_code(n, idx))
                    combo.setItemData(
                        combo.count() - 1,
                        f"{projectile_menu.nation_name(n)}\n"
                        f"{projectile_menu.menu_text(n, idx)}",
                        Qt.ItemDataRole.ToolTipRole,
                    )
            pos = combo.findData(record_code)
            combo.setCurrentIndex(pos if pos >= 0 else 0)
        combo.blockSignals(False)

    def _fh_class(self) -> tuple[int, int] | None:
        """The FACEHARD (nation, projectile) class selected, or None."""
        return _decode_class(self.fh_class_combo.currentData())

    def _record_class(self, shell: Shell | None) -> tuple[int, int] | None:
        if shell is None or shell.fh80_nation_index is None \
                or shell.fh80_projectile_index is None:
            return None
        return shell.fh80_nation_index, shell.fh80_projectile_index

    def _on_fh_class_changed(self) -> None:
        cls = self._fh_class()
        shell = self._current_shell()
        if shell is None:
            self.fh_class_text.setText("")
        elif cls is None:
            self.fh_class_text.setText(
                "No FACEHARD class is set for this shell. FACEHARD refuses it "
                "until one is chosen above."
            )
        else:
            nation, index = cls
            origin = "shell record" if cls == self._record_class(shell) else "chosen here"
            # FACEHD80's own legend under its menus (e.g. FH80SBM2.BAS:1361).
            estimated = (
                "  * = ESTIMATED FROM LIMITED DATA"
                if projectile_menu.is_estimated(nation, index) else ""
            )
            self.fh_class_text.setText(
                f"{projectile_menu.nation_name(nation)} — {index}. "
                f"{projectile_menu.menu_label(nation, index)}{estimated}  "
                f"[{origin}; {projectile_menu.menu_entry_citation(nation, index)}]"
            )
        self._refresh_nose_controls()

    # --- Body weight and nose coverings ---------------------------------------

    def _body_weight(self) -> float | None:
        """WB as entered; None when the field says "unknown". While the field
        still shows the shell record's value, the record's own number is
        returned (not the field's three-decimal rendering of it)."""
        value = float(self.body_weight_spin.value())
        if value <= 0.0:
            return None
        shell = self._current_shell()
        if shell is not None and shell.body_weight_lb is not None:
            record = float(shell.body_weight_lb)
            if f"{record:.3f}" == f"{value:.3f}":
                return record
        return value

    def _body_weight_origin(self, shell: Shell) -> str:
        wb = self._body_weight()
        if wb is None:
            return (
                "unknown — the shell record gives none"
                if shell.body_weight_lb is None
                else "set to unknown on the Calculation tab (the shell record "
                     f"gives {shell.body_weight_lb:g} lb)"
            )
        if shell.body_weight_lb is not None and wb == float(shell.body_weight_lb):
            return "shell record"
        return "entered on the Calculation tab"

    def _on_body_weight_changed(self) -> None:
        self._refresh_nose_controls()

    def _refresh_nose_controls(self) -> None:
        """Enable exactly the nose-covering questions FACEHD80 would put for
        this projectile class, weights and the answers given so far
        (`nbl_pipeline.resolve_nose_coverings(...).asked`)."""
        shell = self._current_shell()
        cls = self._fh_class()
        wb = self._body_weight()
        facehard = self.kernel_combo.currentText() == "FACEHARD"

        # FACEHD80's own gate on WB (FH80SBM2.BAS:359-366), shown at the
        # field: the port's test, the one the kernel refuses with.
        out_of_gate = (
            shell is not None and wb is not None
            and body_weight_problem(shell.weight_lb, wb) is not None
        )
        what_wb_is = (
            "WB is the projectile's weight WITHOUT AP cap, hood and windscreen "
            "(FH80SBM2.BAS:359-366); FACEHD80 accepts WT/2 <= WB <= WT"
            + (f", and the weight as fired is WT = {shell.weight_lb:g} lb."
               if shell is not None else ".")
        )
        if out_of_gate:
            self.body_weight_hint.setText(
                f"{what_wb_is} FACEHARD will refuse the body weight entered.")
            self.body_weight_hint.setStyleSheet(BANNER_REFUSAL_STYLE)
        elif shell is not None and wb is None:
            origin = (
                "The shell record gives no body weight"
                if shell.body_weight_lb is None else "Body weight set to unknown"
            )
            self.body_weight_hint.setText(
                f"⚠ {origin}. Without it FACEHARD's post-impact results "
                "(Damage State tab) are unavailable, and a soft-capped or "
                f"hooded projectile class is refused. Enter it here if you "
                f"have it: {what_wb_is}"
            )
            self.body_weight_hint.setStyleSheet(BANNER_WARNING_STYLE)
        self.body_weight_hint.setVisible(
            facehard and shell is not None and (out_of_gate or wb is None))

        asked_first: tuple[str, ...] = ()
        asked: tuple[str, ...] = ()
        apcap = 0
        caphd = 0
        hint = ""
        if not facehard:
            hint = "Used by FACEHARD only."
        elif shell is None or cls is None:
            hint = "Choose a FACEHARD projectile class first."
        elif wb is None:
            hint = (
                "Body weight unknown: FACEHD80 can put these questions only "
                "when it knows what would be left (WB)."
            )
        elif out_of_gate:
            hint = "Body weight outside FACEHD80's range."
        else:
            try:
                apcap = get_projectile(*cls).apcap
                caphd = caphd_for(*cls)
                wt = f32(shell.weight_lb)
                wb32 = f32(wb)
                # Which questions are put at all, then which remain once the
                # first one is answered as it stands.
                asked_first = resolve_nose_coverings(apcap, caphd, wt, wb32).asked
                asked = resolve_nose_coverings(
                    apcap, caphd, wt, wb32,
                    cap_removed=(
                        "cap_removed" in asked_first
                        and self.cap_removed_check.isChecked()
                    ),
                ).asked
            except (ValueError, LookupError) as exc:
                hint = f"FACEHARD does not take this class / weight: {exc}"
            else:
                if not asked_first:
                    hint = (
                        "WT = WB: the shell has no nose coverings, and "
                        "FACEHD80 asks none of these questions."
                    )

        self.cap_removed_check.setText(_on_lines(
            _Q_CAP_REMOVED if (apcap > 0 and caphd != 1) else _Q_HOOD_REMOVED))
        self.cap_removed_check.setEnabled("cap_removed" in asked_first)
        caphd_on = "caphd_removed" in asked
        self.caphd_removed_check.setEnabled(caphd_on)
        self.caphd_weight_spin.setEnabled(
            caphd_on and caphd == 2 and self.caphd_removed_check.isChecked())
        wind_on = "windscreen_removed" in asked
        self.windscreen_removed_check.setEnabled(wind_on)
        self.windscreen_weight_spin.setEnabled(
            wind_on and self.windscreen_removed_check.isChecked())
        self.nose_hint.setText(hint)
        self.nose_hint.setVisible(bool(hint))

    def _nose_answers(self) -> dict[str, object]:
        """The nose-covering answers as ShotInputs fields. A question that is
        not put (control disabled) is answered "no"."""
        cap = self.cap_removed_check.isEnabled() and self.cap_removed_check.isChecked()
        caphd = (
            self.caphd_removed_check.isEnabled()
            and self.caphd_removed_check.isChecked()
        )
        wind = (
            self.windscreen_removed_check.isEnabled()
            and self.windscreen_removed_check.isChecked()
        )
        return {
            "cap_removed": cap,
            "caphd_removed": caphd,
            "caphd_windscreen_weight_lb": (
                float(self.caphd_weight_spin.value())
                if caphd and self.caphd_weight_spin.isEnabled() else 0.0
            ),
            "windscreen_removed": wind,
            "windscreen_weight_lb": (
                float(self.windscreen_weight_spin.value()) if wind else 0.0
            ),
        }

    # --- 15-20 degree soft-cap question ----------------------------------------

    def _set_zomr_applicable(self, applicable: bool) -> None:
        """Enable the soft-cap answer only for a shot FACEHD80 asks it for
        (`ZOMR_ASKED` in the result); otherwise put it back to "yes"."""
        self.softcap_works_check.blockSignals(True)
        if not applicable:
            self.softcap_works_check.setChecked(True)
        self.softcap_works_check.setEnabled(applicable)
        self.softcap_works_check.blockSignals(False)
        if applicable:
            self.zomr_note.setText(
                f"FACEHD80 asks this for the shot just calculated — \"{_Q_ZOMR_HEAD}\" "
                "Ticked = yes (the cap works); untick to answer no. Changing "
                "the answer recalculates."
            )
        else:
            self.zomr_note.setText(
                "FACEHD80 asks this only for a soft AP cap or hood at "
                "15° < OB <= 20°. A calculation shows whether it applies."
            )

    def _on_zomr_toggled(self, _checked: bool) -> None:
        # Only the user can toggle it (it is enabled only after a shot the
        # question applies to); the answer changes the result, so recompute.
        self.calculate()

    # --- Kernel ----------------------------------------------------------------

    def _on_kernel_changed(self) -> None:
        name = self.kernel_combo.currentText()
        self.krupp_row_combo.setEnabled(name == "Krupp All-Purpose")
        self.facehard_box.setEnabled(name == "FACEHARD")
        self._refresh_nose_controls()

    def _kernel_choice(self, shell: Shell | None) -> KernelChoice:
        name = self.kernel_combo.currentText()
        nation = index = None
        cls = self._fh_class()
        if name == "FACEHARD" and cls is not None and cls != self._record_class(shell):
            nation, index = cls          # the user overrode the record's class
        row = next(
            (state for _text, state in KRUPP_ROWS
             if state.value == self.krupp_row_combo.currentData()),
            KRUPP_ROWS[0][1],
        )
        return KernelChoice(
            name=name, fh80_nation_index=nation, fh80_projectile_index=index,
            krupp_row=row,
        )

    # --- Striking velocity and angle of fall -----------------------------------

    def _on_override_toggled(self, on: bool) -> None:
        self.vstrike_manual.setEnabled(on)
        self.aof_manual.setEnabled(on)
        self._refresh_range_table_lookup()

    def _selected_mv(self) -> tuple[float | None, str]:
        """(muzzle velocity in ft/s or None, the name of the MV mode)."""
        shell = self._current_shell()
        if self.mv_radio_manual.isChecked():
            return float(self.mv_manual.value()), "manual"
        if shell is None:
            return None, "none"
        if self.mv_radio_new.isChecked():
            return shell.new_gun_mv_fps, "new gun"
        if self.mv_radio_avg.isChecked():
            return shell.avg_gun_mv_fps, "avg gun"
        return shell.supercharge_mv_fps, "supercharge"

    def _mv_text(self) -> str:
        mv, mode = self._selected_mv()
        return (
            f"{mode}: {whole(mv)} fps" if mv is not None
            else f"{mode}: not in the shell record"
        )

    def _matching_range_tables(self, gun: Gun, shell: Shell) -> list[RangeTable]:
        """The range tables for this gun and shell computed for the SELECTED
        muzzle velocity, in the order to try them. A table for another muzzle
        velocity is never used: its values belong to a different shot."""
        mv, _mode = self._selected_mv()
        if mv is None:
            return []
        return self.registry.range_tables_for(gun.id, shell.id, mv)

    def _how_to_select(self, gun: Gun, shell: Shell, table: RangeTable) -> str:
        """What to choose under "MV" so that this range table is used: the
        mode whose muzzle velocity the table was computed for (the registry
        decides what matches), or the velocity to enter by hand."""
        for mode, mv in (
            ("new gun", shell.new_gun_mv_fps),
            ("avg gun", shell.avg_gun_mv_fps),
            ("supercharge", shell.supercharge_mv_fps),
        ):
            if mv is not None and any(
                    rt.id == table.id
                    for rt in self.registry.range_tables_for(gun.id, shell.id, mv)):
                return f'select MV "{mode}"'
        return f'enter {whole(table.mv_fps)} fps as the "manual" MV'

    def _resolve_ballistics(self, gun: Gun, shell: Shell) -> _Ballistics:
        """V_strike and angle of fall for the current inputs — the ONE place
        they are resolved, for the preview labels, Calculate, the sweep and
        the chart request alike.

        Order: manual override; a range table for the selected muzzle
        velocity that covers the range; the KD estimator (if its box is
        ticked); otherwise unresolved, with the reason.
        """
        if self.override_check.isChecked():
            v = float(self.vstrike_manual.value())
            aof = float(self.aof_manual.value())
            return _Ballistics(
                ok=True, v_fps=v, aof_deg=aof, source="manual override",
                audit=(f"Manual override: V_strike = {v:g} fps, angle of fall = {aof:.2f}°",),
            )

        range_yd = float(self.range_spin.value())
        mv, mv_mode = self._selected_mv()
        audit: list[str] = []
        if mv is None:
            # No muzzle velocity, no shot: a range table cannot be matched to
            # it and the estimator has nothing to fly.
            failure = (
                f"the shell record gives no {mv_mode} muzzle velocity — select "
                "another MV, enter one (manual), or use the manual override"
            )
            return _Ballistics(
                ok=False, audit=(failure,), range_yd=range_yd, failure=failure)

        matching = self.registry.range_tables_for(gun.id, shell.id, mv)
        # Tables that exist for this gun and shell but for another muzzle
        # velocity: named, with their MV and the reason, and not used.
        others = self.registry.range_tables_for_other_mv(gun.id, shell.id, mv)
        not_used = [
            f"Range table {rt.id!r} is for MV {whole(rt.mv_fps)} fps, not the MV "
            f"selected ({mv_mode}: {whole(mv)} fps) — not used."
            for rt in others
        ]
        for rt in matching:
            res = lookup(rt, range_yd)
            if isinstance(res, BallisticLookup):
                audit.append(
                    f"Range table {rt.id!r} (computed for MV {whole(rt.mv_fps)} fps; "
                    f"MV selected: {mv_mode}, {whole(mv)} fps) "
                    f"@ {res.range_yd:.0f} yd ({res.interpolation}): "
                    f"V_strike = {res.vstrike_fps:.1f} fps, "
                    f"angle of fall = {res.aof_deg:.2f}°"
                )
                audit.extend(res.audit)
                notes = [
                    f"Data-file note on range table {rt.id}: {w}"
                    for w in self.registry.data_warnings_for(rt.id)
                ]
                audit.extend(notes)
                audit.extend(
                    f"Range table {other.id!r} (also MV {whole(other.mv_fps)} fps) comes "
                    f"after {rt.id!r} in the gun's list — not used."
                    for other in matching if other is not rt
                    and isinstance(lookup(other, range_yd), BallisticLookup)
                )
                audit.extend(not_used)
                return _Ballistics(
                    ok=True, v_fps=res.vstrike_fps, aof_deg=res.aof_deg,
                    source=f"range table {rt.id}, {res.interpolation}",
                    range_yd=range_yd, range_table=rt,
                    audit=tuple(audit), notes=tuple(notes),
                )
            audit.append(
                f"Range table {rt.id!r} gives no value at {range_yd:.0f} yd "
                f"({res.reason}; it covers {res.table_min:.0f} to {res.table_max:.0f} yd)."
            )

        audit.extend(not_used)
        if matching:
            failure = f"no range table for MV {whole(mv)} fps covers {range_yd:.0f} yd"
        elif others:
            failure = (
                f"no range table for MV {whole(mv)} fps ({mv_mode}); "
                + "; ".join(
                    f"{rt.id} is for MV {whole(rt.mv_fps)} fps — "
                    f"{self._how_to_select(gun, shell, rt)} to use it"
                    for rt in others)
            )
        else:
            failure = "no range table for this gun/shell"
            audit.append(f"No range table for {gun.id} / {shell.id}.")

        if not self.kd_estimate_check.isChecked():
            return _Ballistics(
                ok=False, audit=tuple(audit), range_yd=range_yd,
                failure=failure + " — tick the KD-estimator box, or enable the manual override",
            )
        return self._estimate_via_kd(gun, shell, range_yd, mv, mv_mode, audit)

    def _estimate_via_kd(
        self, gun: Gun, shell: Shell, range_yd: float,
        mv: float, mv_mode: str, audit: list[str],
    ) -> _Ballistics:
        """V_strike and angle of fall from the KD-table estimator
        (`ballistics.kd.estimate_at_range`, which holds the estimator's
        modelling choices: drag table, form factor, density law by nation)."""
        try:
            est = estimate_at_range(
                caliber_mm=gun.caliber_mm, mass_kg=shell.weight_kg,
                mv_fps=mv, range_yd=range_yd, nation=gun.nation,
            )
        except KdOutOfRange as exc:
            reason = f"KD estimator refused: {exc}"
            return _Ballistics(
                ok=False, audit=(*audit, reason), range_yd=range_yd, failure=reason)

        audit.append(
            f"KD-table ESTIMATE: drag table {est.drag_table}, form factor "
            f"{est.form_factor:.2f} (not fitted to this shell), atmosphere "
            f"{est.atmosphere.value}, MV {whole(est.mv_fps)} fps ({mv_mode})."
        )
        audit.append(
            f"  Solved elevation = {est.elevation_deg:.2f}°  → "
            f"range {est.trajectory.range_yd:.0f} yd, "
            f"V_strike {est.vstrike_fps:.1f} fps, "
            f"angle of fall {est.aof_deg:.2f}°, "
            f"time of flight {est.time_of_flight_s:.1f} s, "
            f"max ordinate {est.max_ord_ft:.0f} ft."
        )
        audit.append(
            "  This is an estimate, not a range-table value. Against the "
            "published range tables the project holds, an unfitted form "
            "factor gave errors of several percent in striking velocity and "
            "of the order of 1° in angle of fall (project repository: "
            "Docs/v1.7-kd-validation-report.txt; tools/fit_form_factor.py "
            "fits a form factor where a published table exists)."
        )
        return _Ballistics(
            ok=True, v_fps=est.vstrike_fps, aof_deg=est.aof_deg,
            source=f"{est.drag_table} estimate", range_yd=range_yd,
            audit=tuple(audit),
            notes=(
                f"V_strike and angle of fall are a {est.drag_table} trajectory "
                "ESTIMATE (form factor not fitted), not range-table values.",
            ),
        )

    def _refresh_range_table_lookup(self, *_args: object) -> None:
        """Show what V_strike and angle of fall WOULD be used right now.
        Uses `_resolve_ballistics`, the same code Calculate uses."""
        gun = self._current_gun()
        shell = self._current_shell()
        if gun is None or shell is None:
            self.vstrike_label.setText("—")
            self.aof_label.setText("—")
            self.aof_used_label.setText("—")
            return
        try:
            b = self._resolve_ballistics(gun, shell)
        except Exception as exc:  # a preview must not take the tab down
            b = _Ballistics(ok=False, failure=f"{type(exc).__name__}: {exc}")
        self._show_ballistics(b)

    def _show_ballistics(self, b: _Ballistics) -> None:
        """Put a resolved (or unresolved) V_strike / angle of fall on the
        preview labels and on the detailed panel's "Angle of fall (used)"."""
        tip = "\n".join(b.notes) if b.ok else b.failure
        self.vstrike_label.setToolTip(tip)
        self.aof_label.setToolTip(tip)
        if not b.ok:
            if b.failure.startswith("no range table for this gun/shell"):
                self.vstrike_label.setText("(no range table for this gun/shell)")
                self.aof_label.setText("(use Override above, or the KD estimator)")
            else:
                self.vstrike_label.setText(f"({b.failure})")
                self.aof_label.setText("—")
            self.aof_used_label.setText("— (unresolved; see above)")
            return
        if b.source == "manual override":
            self.vstrike_label.setText("(manual override)")
            self.aof_label.setText("(manual override)")
        else:
            self.vstrike_label.setText(f"{whole(b.v_fps)} fps  ({b.source})")
            self.aof_label.setText(f"{b.aof_deg:.2f}°  ({b.source})")
        self.aof_used_label.setText(f"{b.aof_deg:.2f}°  — {b.source}")

    # --- Shot assembly ---------------------------------------------------------

    def _detailed_angle_inputs(self, aof_deg: float) -> DetailedAngleInputs:
        return DetailedAngleInputs(
            angle_of_fall_deg=aof_deg,
            belt_inclination_deg=float(self.belt_inc.value()),
            deck_inclination_deg=float(self.deck_inc.value()),
            target_pitch_deg=float(self.target_pitch.value()),
            target_heel_deg=float(self.target_heel.value()),
            target_angle_deg=float(self.target_angle.value()),
            yaw_deg=float(self.yaw_spin.value()),
            hull_flare_deg=float(self.flare_spin.value()),
            target_class=TargetClass(self.target_class_combo.currentData()),
        )

    def _shot_inputs(
        self, gun: Gun, shell: Shell, armor: Armor, *,
        v_fps: float, obliquity_deg: float,
        breakdown: ObliquityBreakdown | None,
    ) -> ShotInputs:
        """The shot as the fields stand. FACEHARD-only answers are read from
        the FACEHARD box; the other kernels do not look at them."""
        backing = self.backing_group.isChecked()
        return ShotInputs(
            projectile_diameter_in=gun.caliber_in,
            projectile_weight_lb=shell.weight_lb,          # always as fired
            projectile_body_weight_lb=self._body_weight(),
            striking_velocity_fps=v_fps,
            obliquity_deg=obliquity_deg,
            plate_thickness_in=float(self.thickness_spin.value()),
            armor=armor,
            shell=shell,
            obliquity_breakdown=breakdown,
            softcap_works_in_zomr=self.softcap_works_check.isChecked(),
            curved_plate=self.curved_plate_check.isChecked(),
            backing_wood_in=float(self.backing_wood_spin.value()) if backing else 0.0,
            backing_cement_in=float(self.backing_cement_spin.value()) if backing else 0.0,
            backing_metal_total_in=(
                float(self.backing_metal_spin.value()) if backing else 0.0),
            backing_metal_type=self.backing_metal_type_combo.currentIndex() + 1,
            backing_num_plates=int(self.backing_num_plates_spin.value()),
            **self._nose_answers(),
        )

    def _assemble_shot(self, gun: Gun, shell: Shell, armor: Armor, b: _Ballistics) -> _Shot:
        if self.detailed_radio.isChecked():
            angle_inputs: DetailedAngleInputs | None = self._detailed_angle_inputs(b.aof_deg)
            breakdown = reduce_to_net_obliquity(angle_inputs)
        else:
            angle_inputs = None
            breakdown = expert_obliquity(
                float(self.theta_v_spin.value()),
                float(self.theta_h_spin.value()),
            )
        inputs = self._shot_inputs(
            gun, shell, armor,
            v_fps=b.v_fps, obliquity_deg=breakdown.theta_net_deg, breakdown=breakdown,
        )
        return _Shot(
            gun=gun, shell=shell, armor=armor, ballistics=b,
            angle_inputs=angle_inputs, breakdown=breakdown, inputs=inputs,
            choice=self._kernel_choice(shell), fh_class=self._fh_class(),
            body_weight_origin=self._body_weight_origin(shell),
            mv_text=self._mv_text(),
        )

    # --- Calculate ---------------------------------------------------------------

    def calculate(self) -> None:
        """Compute the shot and show it. Whatever happens, the pane ends up
        describing THIS request: a result, a refusal with its reason, or "no
        result" with its reason — never the previous shot's numbers."""
        try:
            self._calculate()
        except Exception as exc:  # last line of defence against a stale pane
            self._clear_result(
                f"the calculation failed ({type(exc).__name__}: {exc})",
                ["This is a program error, not a property of the shot."],
            )

    def _calculate(self) -> None:
        gun = self._current_gun()
        shell = self._current_shell()
        armor = self._current_armor()
        if not (gun and shell and armor):
            missing = [name for name, obj in (
                ("gun", gun), ("shell", shell), ("armor", armor)) if obj is None]
            self._clear_result(
                "Select gun, shell, and armor first (no " + " / ".join(missing)
                + " selected)."
            )
            return

        # 1) Striking velocity and angle of fall
        b = self._resolve_ballistics(gun, shell)
        if not b.ok:
            self._clear_result(
                "striking velocity and angle of fall are unresolved — " + b.failure,
                list(b.audit),
            )
            return
        self._show_ballistics(b)   # the preview shows exactly what is used

        # 2) Compound angle + 3) the shot
        shot = self._assemble_shot(gun, shell, armor, b)

        # 4) Compute: the one entry point every view uses.
        kernel = shot.choice.build()
        result = compute_shot(kernel, shot.inputs, self.registry)

        # 5) The kernel's own post-impact output for the Damage tab — or the
        # reason there is none. A failure here must not take the limits off
        # the screen, nor leave an earlier shot's damage state on the other tab.
        try:
            post = self._post_impact(kernel, result, shot)
        except Exception as exc:
            post = _PostImpact(
                "none", reason=(
                    f"Post-impact results could not be produced "
                    f"({type(exc).__name__}: {exc})."),
            )

        # 6) Render, then hand the Damage tab its part.
        self._render_result(result, shot, post)
        if post.kind == "facehard":
            self.damage_computed.emit(post.payload, post.context)
        elif post.kind == "m79":
            self.m79_post_impact_computed.emit(post.payload, post.context)
        else:
            self.damage_unavailable.emit(post.reason)

    def invalidate_results(self, reason: str) -> None:
        """Take a displayed result (and the Damage tab's) off the screen
        because what it was computed from has changed — the registry was
        reloaded. Does nothing when no result is displayed."""
        if self.result_verdict.text() != "—":
            self._clear_result(reason)

    def _clear_result(self, reason: str, audit_lines: list[str] | None = None) -> None:
        """No result for this request: empty every result field, say why, and
        tell the Damage tab. Used on every early return and on an exception."""
        for lbl in (self.result_nbl, self.result_nbl_bracket, self.result_hbl,
                    self.result_hbl_bracket, self.result_vstrike, self.result_pct):
            lbl.setText("—")
        self.result_verdict.setText(f"NO RESULT — {reason}")
        self.banner.setText(f"⚠ No result: {reason}")
        self.banner.setVisible(True)
        self.warn_banner.setVisible(False)
        self.citations_label.setText("(no calculation)")
        self.audit_text.setPlainText("\n".join([
            *_audit_header_lines(), f"NO RESULT: {reason}", "",
            *self._selection_lines(), "", *(audit_lines or []),
        ]))
        self._set_zomr_applicable(False)
        self.damage_unavailable.emit(f"No result on the Calculation tab: {reason}")

    # --- Audit -------------------------------------------------------------------

    def _selection_lines(self) -> list[str]:
        """What is selected, for the audit of a request that got no result."""
        mv_text = self._mv_text() if self._current_shell() is not None else "—"
        return [
            "--- Selection ---",
            f"Gun:    {self.gun_combo.currentData() or '(none)'}",
            f"Shell:  {self.shell_combo.currentData() or '(none)'}",
            f"Armor:  {self.armor_combo.currentData() or '(none)'}",
            f"Plate thickness T = {self.thickness_spin.value():g} in",
            f"Kernel: {self._kernel_choice(self._current_shell()).label()}",
            f"Range {self.range_spin.value():.0f} yd; muzzle velocity selected: {mv_text}; "
            + ("manual override of V_strike / angle of fall ON"
               if self.override_check.isChecked() else
               "KD estimator " + ("ON" if self.kd_estimate_check.isChecked() else "off")),
        ]

    def _inputs_block(self, shot: _Shot, zomr_asked: bool | None = None) -> list[str]:
        """The "Inputs" block that opens every audit: enough to identify the
        shot from a copied audit alone."""
        gun, shell, armor, inp, b = shot.gun, shot.shell, shot.armor, shot.inputs, shot.ballistics
        user_gun = "  [USER ENTRY]" if self.registry.is_user_gun(gun.id) else ""
        user_armor = "  [USER ENTRY]" if self.registry.is_user_armor(armor.id) else ""
        kernel = shot.choice.name
        lines = [
            "--- Inputs ---",
            f"Gun:    {gun.id} — {gun.name} ({gun.nation}){user_gun}",
            f"Shell:  {shell.id} — {shell.type.value}; diameter D = "
            f"{inp.projectile_diameter_in:g} in; weight as fired WT = "
            f"{inp.projectile_weight_lb:g} lb{user_gun}",
            f"Armor:  {armor.id} — {armor.name} [{armor.type.value}]{user_armor}",
            f"Plate thickness T = {inp.plate_thickness_in:g} in",
            f"Kernel: {shot.choice.label()}",
            f"Striking velocity: {b.v_fps:g} fps — {b.source}"
            + (f" at {b.range_yd:.0f} yd" if b.range_yd is not None else ""),
            f"Muzzle velocity selected: {shot.mv_text}"
            + ("" if b.range_yd is not None
               else " (not used: striking velocity and angle of fall were entered by hand)"),
        ]

        # Geometry: each input and each component the reducer formed.
        br = shot.breakdown
        if shot.angle_inputs is not None:
            a = shot.angle_inputs
            lines += [
                f"Angle mode: detailed — target plate class {a.target_class.value}",
                f"  angle of fall {a.angle_of_fall_deg:.2f}° ({b.source}); "
                f"target angle {a.target_angle_deg:.2f}°",
                f"  plate inclination {fmt_signed_deg(a.belt_inclination_deg)}; "
                f"deck inclination {fmt_signed_deg(a.deck_inclination_deg)}; "
                f"target heel {fmt_signed_deg(a.target_heel_deg)}; "
                f"target pitch {fmt_signed_deg(a.target_pitch_deg)}; "
                f"hull flare {fmt_signed_deg(a.hull_flare_deg)}; "
                f"yaw {fmt_signed_deg(a.yaw_deg)}",
            ]
        else:
            lines += [
                "Angle mode: expert — θ_v and θ_h entered directly (from-normal); "
                "angle of fall and the detailed inputs are NOT used",
            ]
        for name, comps in (("θ_v", br.theta_v_components), ("θ_h", br.theta_h_components)):
            for label, value in comps:
                lines.append(f"  {name} component: {label} = {fmt_signed_deg(value)}")
        lines.append(
            f"  θ_v = {br.theta_v_deg:.2f}°, θ_h = {br.theta_h_deg:.2f}°  →  "
            f"net obliquity = {br.theta_net_deg:.2f}° from the normal"
            + (" (exact plate-normal geometry)" if br.used_vector_path else " (cosine product)")
        )
        if math.isfinite(br.theta_net_cosine_product_deg) and br.used_vector_path:
            lines.append(
                "  Okun's cosine-product short form on the same components: "
                f"{br.theta_net_cosine_product_deg:.2f}°"
            )
        if not br.can_strike:
            lines.append("  The shell's line of flight does not meet this plate's outer face.")

        # FACEHARD-only inputs: used, or named as not used.
        option_lines = facehard_option_lines(inp, zomr_asked=zomr_asked)
        if shot.choice.is_facehard:
            record = self._record_class(shell)
            cls = shot.fh_class
            if cls is None:
                lines.append("FACEHARD projectile class: not mapped (none chosen)")
            else:
                origin = "shell record" if cls == record else (
                    "chosen on the Calculation tab"
                    + (f"; the shell record names {facehard_class_text(*record)}"
                       if record else "; the shell record names none")
                )
                lines.append(
                    f"FACEHARD projectile class: {facehard_class_text(*cls)} "
                    f"[{origin}; {projectile_menu.menu_entry_citation(*cls)}]"
                )
                if projectile_menu.is_estimated(*cls):
                    lines.append("  * = ESTIMATED FROM LIMITED DATA (FACEHD80's menu legend)")
            idx = armor.fh80_armor_index
            if idx is None:
                lines.append("FACEHARD armor class: none set in the armor record")
            else:
                try:
                    lines.append(
                        f"FACEHARD armor class: {idx} ({FH80ArmorIndex(idx).name}) "
                        "[armor record]")
                except ValueError:
                    lines.append(
                        f"FACEHARD armor class: {idx} (not one of FACEHD80's 25) "
                        "[armor record]")
            lines.append(option_lines[0] + f"  [{shot.body_weight_origin}]")
            lines += option_lines[1:]
        else:
            lines.append(
                f"NOT used by {kernel}: the FACEHARD projectile class, body "
                "weight, nose-covering answers, the 15-20 degree soft-cap "
                "answer, the curved-plate answer and backing (FACEHARD inputs)."
            )
        if kernel == "Krupp All-Purpose":
            lines.append(f"Krupp row asked for: {krupp_row_label(shot.choice.krupp_row)}")
        elif kernel in ("De Marre", "USN Empirical"):
            lines.append(
                f"{kernel} takes diameter, total weight, thickness and obliquity "
                "only; it has no plate-quality input."
            )
        return lines

    @staticmethod
    def _intermediate_lines(intermediates: dict) -> list[str]:
        lines = []
        for k, v in intermediates.items():
            if isinstance(v, bool):
                lines.append(f"  {k} = {v}")
            elif isinstance(v, (int, float)):
                lines.append(
                    f"  {k} = {v:.6g}" if math.isfinite(v)
                    else f"  {k} = (no value)"
                )
            else:
                lines.append(f"  {k} = {v}")
        return lines

    # --- Rendering -----------------------------------------------------------------

    def _render_result(
        self, result: Result | BoundedResult, shot: _Shot, post: _PostImpact,
    ) -> None:
        fh = is_facehard_result(result)
        b = shot.ballistics
        provenance = data_provenance(
            self.registry, shot.gun, shot.shell, shot.armor, b.range_table)

        # Whether FACEHD80 puts its 15-20 degree soft-cap question for this
        # shot is known once the kernel has answered.
        answered = isinstance(result, Result) and not result.is_refused
        zomr_asked = result.intermediates.get("ZOMR_ASKED") == 1 if answered else None
        audit: list[str] = _audit_header_lines() + self._inputs_block(shot, zomr_asked)
        audit += ["", "--- Striking velocity and angle of fall ---", *b.audit]
        if shot.breakdown.audit_notes:
            audit += ["", "--- Compound-angle notes ---", *shot.breakdown.audit_notes]
        audit += ["", "--- Result ---", f"Kernel: {result.kernel}"]

        self.result_vstrike.setText(
            f"{whole(result.striking_velocity_fps)} fps  ({b.source})")
        refusal = refusal_reason(result)
        notes = list(b.notes)
        # What the loader found about the gun and armor records this shot
        # draws on (the range table's notes come with the ballistics above).
        record_notes = [
            f"Data-file note on {shot.gun.id} / {shot.armor.id}: {w}"
            for w in self.registry.data_warnings_for(shot.gun.id, shot.armor.id)
        ]
        notes.extend(record_notes)

        if isinstance(result, BoundedResult):
            # Plate quality undocumented: bounds from the neighbor armors the
            # record names, or nothing — never a central value.
            self.banner.setText("⚠ " + result.reason)
            self.banner.setVisible(True)
            self.result_nbl.setText("n/a (plate quality undocumented)")
            self.result_nbl_bracket.setText(fmt_bound(
                result.nbl_low_fps, result.nbl_high_fps,
                facehard=is_facehard_result(result)))
            self.result_hbl.setText("n/a (plate quality undocumented)")
            self.result_hbl_bracket.setText(fmt_bounded_hbl(result))
            self.result_pct.setText("n/a")
            audit += [
                "Bounds on the Navy limit: " + fmt_bound(
                    result.nbl_low_fps, result.nbl_high_fps,
                    facehard=is_facehard_result(result)),
                f"Bounds on the holing limit: {fmt_bounded_hbl(result)}",
                *result.notes,
                result.reason,
            ]
        elif refusal is not None:
            self.banner.setText(f"⚠ Kernel refused this calculation: {refusal}")
            self.banner.setVisible(True)
            for lbl in (self.result_nbl, self.result_nbl_bracket, self.result_hbl,
                        self.result_hbl_bracket, self.result_pct):
                lbl.setText("—")
            audit += [f"REFUSED: {refusal}"]
            audit += [n for n in result.notes if n != refusal]
        else:
            self.banner.setText("")
            self.banner.setVisible(False)
            br = result.bracket
            incomplete = (
                f"  — INCOMPLETE: {br.incomplete_reason}" if br.incomplete_reason else "")
            self.result_nbl.setText(fmt_nbl(result))
            self.result_nbl_bracket.setText(
                fmt_bracket(br.nbl_low_fps, br.nbl_high_fps, facehard=fh)
                + f"   ({', '.join(br.perturbations)})" + incomplete
            )
            pct = fmt_pct_of_limit(
                result.pct_nbl_of_strike, result.naval_limit_fps, "NBL", facehard=fh)
            if result.models_holing_limit:
                self.result_hbl.setText(fmt_fps(result.holing_limit_fps, facehard=fh))
                self.result_hbl_bracket.setText(
                    fmt_bracket(br.hbl_low_fps, br.hbl_high_fps, facehard=fh) + incomplete)
                pct += "  /  " + fmt_pct_of_limit(
                    result.pct_hbl_of_strike, result.holing_limit_fps, "HBL", facehard=fh)
            else:
                self.result_hbl.setText(HBL_NOT_MODELLED)
                self.result_hbl_bracket.setText("—")
            self.result_pct.setText(pct)
            notes.extend(warning_lines(result))
            audit += [
                f"Formula: {result.formula_used}",
                f"Applicability ({result.applicability.level.value})"
                + (f": {result.applicability.message}"
                   if result.applicability.message else ""),
                f"Navy limit (NBL): {self.result_nbl.text()}   bracket "
                f"{self.result_nbl_bracket.text()}",
                f"Holing limit (HBL): {self.result_hbl.text()}"
                + (f"   bracket {self.result_hbl_bracket.text()}"
                   if result.models_holing_limit else ""),
                f"V_strike as % of limit: {pct}",
            ]
            if shot.choice.name == "Krupp All-Purpose":
                audit.append(
                    "Krupp row used by the kernel: plate_state = "
                    f"{result.intermediates.get('plate_state', '?')}, "
                    f"C = {result.intermediates.get('C_krupp', '?')}"
                    + ("  (a homogeneous plate has a single row, whichever is asked for)"
                       if shot.armor.type.value == "homogeneous" else "")
                )
            audit += ["", "--- Intermediate values ---"]
            if fh and (above_fh80_ceiling(result.naval_limit_fps, facehard=True)
                       or above_fh80_ceiling(result.holing_limit_fps, facehard=True)):
                audit.append(
                    f"  (FACEHD80 prints a limit above 4000 ft/sec as "
                    f"\"{FH80_ABOVE_CEILING}\" and gives no number; the values "
                    "below are the port's internal variables.)"
                )
            audit += self._intermediate_lines(result.intermediates)
            audit += ["", "--- Kernel notes ---", *result.notes]

        verdict = verdict_text(result)
        self.result_verdict.setText(verdict)
        audit.insert(audit.index("--- Result ---") + 1, f"Penetration: {verdict}")

        if post.kind == "facehard" and post.reason:
            # The limits stand; the Damage tab is (mostly) empty. Say so here,
            # where the user is looking, and what would fill it.
            note = "Damage State tab: post-impact results unavailable — " + post.reason
            if shot.inputs.projectile_body_weight_lb is None:
                note += (
                    " Enter the projectile body weight (WB) under \"FACEHARD "
                    "inputs\" to get them."
                )
            notes.append(note)
            audit += ["", "--- Post-impact results ---", note]
        self.warn_banner.setText(bulleted(notes))
        self.warn_banner.setVisible(bool(notes))

        audit += ["", "--- Data sources ---", *(line.text() for line in provenance)]
        audit += record_notes
        shell_notes = (shot.shell.notes or "").strip()
        if shell_notes:
            audit += [f"Notes in the record of shell {shot.shell.id}:"]
            audit += ["  " + line for line in shell_notes.splitlines()]
        self.audit_text.setPlainText("\n".join(audit))
        self.citations_label.setText(citations_html(result.citations, provenance))

        # The soft-cap question applies only where FACEHD80 would put it.
        self._set_zomr_applicable(bool(zomr_asked))

    # --- Damage tab ------------------------------------------------------------------

    def _context(self, shot: _Shot, result: Result | BoundedResult) -> dict:
        return {
            "gun_name": shot.gun.name,
            "shell_id": shot.shell.id,
            "armor_name": shot.armor.name,
            "plate_thickness_in": shot.inputs.plate_thickness_in,
            "vs_fps": shot.inputs.striking_velocity_fps,
            "ob_deg": shot.inputs.obliquity_deg,
            "weight_lb": shot.inputs.projectile_weight_lb,
            "body_weight_lb": shot.inputs.projectile_body_weight_lb,
            "warning": applicability_warning(result),
            "kernel_notes": list(getattr(result, "notes", [])),
        }

    def _post_impact(
        self, kernel, result: Result | BoundedResult, shot: _Shot,
    ) -> _PostImpact:
        """The kernel's own post-impact output for the Damage tab — or the
        reason there is none. Nothing is recomputed or substituted here."""
        name = shot.choice.name
        if isinstance(result, BoundedResult):
            return _PostImpact("none", reason=(
                "No post-impact results: this armor's plate quality is "
                "undocumented, so there is no single shot to work them out for."
            ))
        if result.is_refused:
            return _PostImpact("none", reason=(
                f"{name} refused this shot: "
                + (result.applicability.message or "no reason given")
            ))
        context = self._context(shot, result)
        if name == "FACEHARD":
            fh_shot = kernel.compute_shot(shot.inputs)
            return _PostImpact(
                "facehard", payload=fh_shot, context=context,
                reason=(fh_shot.damage_unavailable or "") if fh_shot.damage is None else "",
            )
        if name == "M79APCLC":
            context["table_row"] = kernel.table_row(shot.inputs)
            return _PostImpact("m79", payload=kernel.run(shot.inputs), context=context)
        return _PostImpact("none", reason=(
            f"{name} is a limit-velocity formula; it produces no post-impact results."
        ))

    # --- Chart and sweep requests -------------------------------------------------------

    def _on_plot_clicked(self) -> None:
        gun = self._current_gun()
        shell = self._current_shell()
        armor = self._current_armor()
        if not (gun and shell and armor):
            self._clear_result("Select gun, shell, and armor before plotting.")
            return
        # The table this tab would read (the one covering the current range,
        # else the first for the gun/shell at the selected muzzle velocity),
        # so both tabs use the same one.
        b = self._resolve_ballistics(gun, shell)
        rt = b.range_table
        if rt is None:
            rt = next(iter(self._matching_range_tables(gun, shell)), None)
        mv, mv_mode = self._selected_mv()
        self.plot_requested.emit(PlotRequest(
            gun_id=gun.id, shell_id=shell.id, armor_id=armor.id,
            kernel=self._kernel_choice(shell),
            # Striking velocity and obliquity are filled in per range.
            shot_inputs=self._shot_inputs(
                gun, shell, armor, v_fps=math.nan, obliquity_deg=0.0, breakdown=None),
            angle_inputs=(
                self._detailed_angle_inputs(0.0)   # angle of fall filled in per range
                if self.detailed_radio.isChecked() else None
            ),
            mv_fps=mv, mv_mode=mv_mode,
            use_kd_estimator=self.kd_estimate_check.isChecked(),
            range_table_id=None if rt is None else rt.id,
        ))

    def _on_sweep_clicked(self) -> None:
        """Build a BearingSweepRequest from the current inputs and emit it:
        the same shot Calculate computes, swept over the target angle."""
        gun = self._current_gun()
        shell = self._current_shell()
        armor = self._current_armor()
        if not (gun and shell and armor):
            self._clear_result("Select gun, shell, and armor before running a bearing sweep.")
            return
        b = self._resolve_ballistics(gun, shell)
        if not b.ok:
            self._clear_result(
                "cannot sweep bearings: striking velocity and angle of fall "
                "are unresolved — " + b.failure,
                list(b.audit),
            )
            return

        if self.detailed_radio.isChecked():
            base_angles = self._detailed_angle_inputs(b.aof_deg)
            geometry_note = ""
        else:
            # Raw θ_v / θ_h describe one bearing only; they cannot be swept.
            base_angles = DetailedAngleInputs(angle_of_fall_deg=b.aof_deg)
            geometry_note = (
                "Expert angle mode: the θ_v / θ_h entered on the Calculation tab "
                "describe a single bearing and are NOT used here. This sweep is "
                "for a vertical side plate (no inclination, heel, pitch, flare "
                f"or yaw) at angle of fall {b.aof_deg:.2f}° — not the shot the "
                "Calculation tab shows. Switch to detailed mode to sweep the "
                "real plate."
            )
        self.bearing_sweep_requested.emit(BearingSweepRequest(
            gun_id=gun.id, shell_id=shell.id, armor_id=armor.id,
            kernel=self._kernel_choice(shell),
            shot_inputs=self._shot_inputs(
                gun, shell, armor, v_fps=b.v_fps, obliquity_deg=0.0, breakdown=None),
            base_angle_inputs=base_angles,
            range_yd=b.range_yd,
            velocity_source=b.source,
            geometry_note=geometry_note,
        ))
