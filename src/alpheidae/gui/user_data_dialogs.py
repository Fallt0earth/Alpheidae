"""User-data editor dialogs (v1.5 Item 10b).

Two PySide6 form dialogs that let the historian add custom guns and armors
to the local registry without editing YAML by hand. Rules both follow:

  - Nothing is invented. Every numeric field starts "(not set)" and every
    choice starts "(choose…)". A field the data model requires must be
    entered before Save is accepted; an optional field left unset is left
    out of the saved file altogether.
  - Problems are shown inline and the dialog stays open with everything
    typed so far: a missing or out-of-range field, an ID that is already
    taken (also one that differs only in upper/lower case, or that would be
    stored under the same file name), an ID that cannot name a file.
  - Each dialog says which of its fields the calculations actually read.
    Many are descriptive only, and a user-defined face-hardened armor is,
    to FACEHARD, nothing but a pointer to one of Okun's own armor classes.
  - A citation is optional (a blank one is saved as an explicit
    "no source provided" tag), EXCEPT for an armor whose PQF is marked
    "Sourced": a sourced value without a source is refused.

Persistence: by default the dialog only validates, and the caller writes
`result_gun()` / `result_armor()` with `user_data_io.save_user_gun` /
`save_user_armor` after `exec()` returns Accepted. Constructed with
`persist=True`, the dialog writes the entry itself when Save is clicked and
stays open, form intact, if the write fails; `saved_path()` then gives the
file. Either way an existing entry is never replaced (see
`user_data_io.find_user_entry_conflict`).

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import yaml
from pydantic import ValidationError
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from alpheidae import units
from alpheidae.calc.facehard import projectile_menu
from alpheidae.calc.facehard.armor_info import FH80ArmorIndex
from alpheidae.calc.facehard.projectile_data import get_projectile
from alpheidae.data.models import (
    Armor,
    ArmorType,
    CapType,
    Gun,
    ShellType,
)
from alpheidae.data.user_data_io import (
    UserDataPathError,
    UserEntryExistsError,
    find_user_entry_conflict,
    save_user_armor,
    save_user_gun,
)

# Placeholder citation used when the user saves without providing a source.
# Tagged so it's easy to identify (and distinguishable from a real citation)
# in the audit trail / citations panel and via downstream filtering. The
# project rule is "never fabricate", but for user-curated data we trust the
# user — they are the historian who will verify the numbers themselves
# against whatever source they have in hand.
_DUMMY_CITATION = {
    "source": "User-defined entry — no source provided (unverified)",
}

_UNSET_TEXT = "(not set)"
_CHOOSE_TEXT = "(choose…)"

# Item data of the "none of Okun's classes" entry in the FH80 armor picker.
# (The "(choose…)" placeholder carries None: nothing has been decided yet.)
_NO_FH80_ARMOR_CLASS = "none"

# Years the year fields accept; one below the minimum shows as "(not set)".
_YEAR_MIN = 1850
_YEAR_MAX = 2000

# Standard nation codes used across the data layer.
_NATION_CODES = ("US", "UK", "DE", "IT", "JP", "FR", "RU", "AH", "ZZ")
_NATION_DISPLAY = {
    "US": "United States",
    "UK": "United Kingdom",
    "DE": "Germany",
    "IT": "Italy",
    "JP": "Japan",
    "FR": "France",
    "RU": "Russia / Soviet Union",
    "AH": "Austria-Hungary",
    "ZZ": "Multi-nation average",
}

_INTRO_TEXT = (
    "Nothing is filled in for you. Every number starts as "
    f"<b>{_UNSET_TEXT}</b> and every choice as <b>{_CHOOSE_TEXT}</b>. "
    "Fields marked <b>*</b> must be entered; the others are left out of the "
    "saved file when not set."
)

_GUN_KERNEL_NOTE = (
    "<b>What the calculations read from this form</b>"
    "<ul style='margin-top:2px; margin-bottom:2px;'>"
    "<li>Every penetration kernel: <b>Caliber</b> in inches (projectile "
    "diameter D) and <b>Total weight</b> in pounds (W).</li>"
    "<li>FACEHARD also: the <b>FH80 projectile class</b> (all its projectile "
    "parameters come from Okun's own table for that class) and the "
    "<b>Body weight WB</b>.</li>"
    "<li>M79APCLC, De Marre and USN Empirical: nothing else.</li>"
    "<li>Krupp All-Purpose: the <b>Shell ID</b>, to look up its coefficient "
    "in its own table of documented shell/armor pairs; it refuses a pair "
    "that is not in that table.</li>"
    "<li>The KD-table range estimate (used when no range table applies): "
    "caliber in millimetres, total weight in kilograms, the muzzle velocity "
    "selected on the Calculation tab, and the nation.</li>"
    "<li>Descriptive only, read by no calculation: barrel length, year, "
    "ships, shell type, cap type, windscreen.</li>"
    "</ul>"
)

_ARMOR_KERNEL_NOTE_BY_TYPE = {
    None: "Choose the armor type to see which fields the calculations read.",
    ArmorType.FACE_HARDENED.value: (
        "<b>What the calculations read from this form (face-hardened)</b>"
        "<ul style='margin-top:2px; margin-bottom:2px;'>"
        "<li>FACEHARD reads the <b>FH80 armor class</b> and nothing else "
        "about the plate: every plate parameter is Okun's own for that "
        "class, so two armors with the same class give identical results. "
        "It also checks whether the PQF is marked Sourced (see below). "
        "Without a class FACEHARD refuses the armor.</li>"
        "<li>It does <b>not</b> read the BHN values, chill depth, back-layer "
        "thickness, percent elongation, the PQF value or its uncertainty. "
        "They are recorded as description.</li>"
        "<li>M79APCLC and De Marre refuse face-hardened armor. USN Empirical "
        "takes no account of the armor at all. Krupp All-Purpose answers "
        "only for the shell/armor ID pairs in its own table.</li>"
        "</ul>"
    ),
    ArmorType.HOMOGENEOUS.value: (
        "<b>What the calculations read from this form (homogeneous)</b>"
        "<ul style='margin-top:2px; margin-bottom:2px;'>"
        "<li>M79APCLC reads the <b>PQF value</b> (its plate quality factor) "
        "and the <b>percent elongation</b>.</li>"
        "<li>De Marre uses one coefficient for all homogeneous armor and USN "
        "Empirical takes no account of the armor: neither reads anything "
        "entered here. Krupp All-Purpose answers only for the shell/armor ID "
        "pairs in its own table. FACEHARD refuses homogeneous armor.</li>"
        "<li>No kernel reads the BHN, the years or the PQF uncertainty. They "
        "are recorded as description.</li>"
        "</ul>"
    ),
    ArmorType.WROUGHT_IRON.value: (
        "<b>What the calculations read from this form (wrought iron)</b>"
        "<ul style='margin-top:2px; margin-bottom:2px;'>"
        "<li>No kernel models wrought iron. FACEHARD and M79APCLC refuse it. "
        "De Marre and USN Empirical have no wrought-iron coefficient: any "
        "figure they give for this entry is their figure for steel.</li>"
        "<li>Nothing entered here changes a calculation, with one exception: "
        "if you record a PQF and leave it unsourced, every kernel refuses a "
        "single-value answer for this armor.</li>"
        "</ul>"
    ),
}

_PQF_INTRO = (
    "<i>Tick 'Sourced' only if a source documents this armor's plate "
    "quality; the citation at the bottom of the form is then required. "
    "Leave it unticked if the quality is not documented: every kernel then "
    "refuses a single-value answer for this armor and brackets it by the "
    "neighbor armors you list.</i>"
)

_NEIGHBOR_INTRO = (
    "Neighbor armors (only for an unsourced PQF). <b>upper</b>: this armor "
    "is no better than that one; <b>lower</b>: it is no worse. Choose "
    "existing armor IDs."
)

_WB_RULE = (
    "FACEHARD's own input rule: half the total weight ≤ WB ≤ total weight "
    "(FH80SBM2.BAS:359-366)."
)

_WB_UNKNOWN_CONSEQUENCE = (
    "Without a body weight FACEHARD refuses projectile classes with a soft "
    "AP cap or a hood, cannot take a 'cap or windscreen removed' option, and "
    "gives no post-impact results (plug and remaining velocities)."
)


def _populate_nation_combo(combo: QComboBox) -> None:
    combo.addItem(_CHOOSE_TEXT, None)
    for code in _NATION_CODES:
        combo.addItem(f"{code} — {_NATION_DISPLAY[code]}", code)


def _make_validation_text(err: ValidationError) -> list[str]:
    lines = []
    for e in err.errors():
        loc = ".".join(str(p) for p in e["loc"])
        msg = e["msg"].removeprefix("Value error, ")
        lines.append(f"{loc}: {msg}" if loc else msg)
    return lines


def _unset_spin(
    maximum: float, *, decimals: int, suffix: str = "", step: float = 1.0,
) -> QDoubleSpinBox:
    """A spin box that starts "(not set)": its lowest position, 0, means unset."""
    spin = QDoubleSpinBox()
    spin.setRange(0.0, maximum)
    spin.setDecimals(decimals)
    spin.setSingleStep(step)
    if suffix:
        spin.setSuffix(suffix)
    spin.setSpecialValueText(_UNSET_TEXT)
    spin.setValue(0.0)
    return spin


def _unset_year_spin() -> QSpinBox:
    """A year spin box that starts "(not set)" (one below the first year)."""
    spin = QSpinBox()
    spin.setRange(_YEAR_MIN - 1, _YEAR_MAX)
    spin.setSpecialValueText(_UNSET_TEXT)
    spin.setValue(_YEAR_MIN - 1)
    return spin


def _entered(spin: QSpinBox | QDoubleSpinBox) -> float | None:
    """The number typed into a spin box, or None while it shows "(not set)"."""
    value = spin.value()
    return None if value <= spin.minimum() else value


def _set_linked(spin: QDoubleSpinBox, value: float) -> None:
    """Set the converted twin of a unit pair without re-triggering its slot."""
    spin.blockSignals(True)
    spin.setValue(value)
    spin.blockSignals(False)


def _wrapped_label(text: str, *, style: str = "") -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(Qt.TextFormat.RichText)
    if style:
        label.setStyleSheet(style)
    return label


# Both colors are set: with only the background, a dark desktop theme would
# put its light text on this light box.
_NOTE_STYLE = "background:#f4f6f8; color:#1b1f23; border:1px solid #c8d0d8; padding:6px;"
_ERROR_STYLE = (
    "background:#fee; color:#900; border:1px solid #c66; padding:8px; "
    "font-weight:600;"
)


def _make_error_label() -> QLabel:
    label = QLabel("")
    # Plain text: messages quote IDs and file paths typed by the user.
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setStyleSheet(_ERROR_STYLE)
    label.setWordWrap(True)
    label.setVisible(False)
    return label


def _describe_save_error(err: Exception) -> str:
    """An OSError as "what went wrong (which path)", anything else as it reads."""
    if isinstance(err, OSError) and err.strerror:
        return f"{err.strerror} ({err.filename})" if err.filename else err.strerror
    return str(err)


def _sources_payload(text_edit: QLineEdit, url_edit: QLineEdit) -> list[dict[str, str]]:
    """The citation typed into the form, or the explicit "no source" tag."""
    text = text_edit.text().strip()
    if not text:
        return [dict(_DUMMY_CITATION)]
    source = {"source": text}
    url = url_edit.text().strip()
    if url:
        source["url"] = url
    return [source]


# ---------------------------------------------------------------------------
# Add Gun dialog
# ---------------------------------------------------------------------------


class AddGunDialog(QDialog):
    """Dialog for entering a new user-defined gun + one shell.

    `existing_gun_ids` are the gun ids already in the registry (curated and
    user); a new id may not equal one, differ from one only in case, or map
    to the same file name. `user_root` is the user-data directory to check
    (and, with `persist=True`, to write to); None means the platform
    default.

    Returns the validated Gun through `result_gun()` after `exec()` returns
    Accepted. With `persist=False` (default) the caller saves it; with
    `persist=True` the dialog has already written it and `saved_path()`
    gives the file.

    Multi-shell guns require post-save YAML editing for now (documented as
    a v1.5 follow-on if heavy use surfaces).
    """

    def __init__(
        self,
        existing_gun_ids: Iterable[str],
        parent: QWidget | None = None,
        *,
        user_root: Path | None = None,
        persist: bool = False,
    ):
        super().__init__(parent)
        self.setWindowTitle("Add User-Defined Gun")
        self.resize(760, 820)
        self._existing_ids = set(existing_gun_ids)
        self._user_root = user_root
        self._persist = persist
        self._result_gun: Gun | None = None
        self._saved_path: Path | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        layout.addWidget(_wrapped_label(_INTRO_TEXT))
        layout.addWidget(self._build_identity_group())
        layout.addWidget(self._build_shell_group())
        layout.addWidget(self._build_fh80_group())
        layout.addWidget(_wrapped_label(_GUN_KERNEL_NOTE, style=_NOTE_STYLE))
        layout.addWidget(self._build_sources_group())
        layout.addWidget(self._build_notes_group())
        layout.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll, stretch=1)

        # Inline validation error display
        self.error_label = _make_error_label()
        outer.addWidget(self.error_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

        self._refresh_fh80_note()

    def _build_identity_group(self) -> QGroupBox:
        box = QGroupBox("Gun Identity")
        form = QFormLayout(box)
        self.id_edit = QLineEdit()
        self.id_edit.setPlaceholderText("e.g. UK_8in_50_mk8 (unique; letters, digits, _ . -)")
        form.addRow("ID *:", self.id_edit)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText('e.g. \'8"/50 Mark VIII\' (the ID is shown if left blank)')
        form.addRow("Name:", self.name_edit)
        self.nation_combo = QComboBox()
        _populate_nation_combo(self.nation_combo)
        form.addRow("Nation *:", self.nation_combo)
        self.caliber_in_spin = _unset_spin(30.0, decimals=3, suffix=" in", step=0.1)
        self.caliber_in_spin.valueChanged.connect(self._on_caliber_in_changed)
        form.addRow("Caliber *:", self.caliber_in_spin)
        self.caliber_mm_spin = _unset_spin(762.0, decimals=2, suffix=" mm")
        self.caliber_mm_spin.valueChanged.connect(self._on_caliber_mm_changed)
        form.addRow("(metric, converted):", self.caliber_mm_spin)
        self.calibers_spin = _unset_spin(100.0, decimals=1)
        form.addRow("Barrel L (calibers) *:", self.calibers_spin)
        self.year_spin = _unset_year_spin()
        form.addRow("Year introduced:", self.year_spin)
        self.ships_edit = QLineEdit()
        self.ships_edit.setPlaceholderText("comma-separated, e.g. 'County, York, Norfolk'")
        form.addRow("Ships (CSV):", self.ships_edit)
        return box

    # The inch and millimetre boxes (and the pound and kilogram boxes below)
    # show one quantity in two units: typing in either converts into the
    # other with the exact factors of `alpheidae.units`. The small tolerances
    # stop the two boxes from correcting each other's rounding.

    def _on_caliber_in_changed(self, val: float) -> None:
        target = units.mm_from_in(val)
        if abs(self.caliber_mm_spin.value() - target) > 0.01:
            _set_linked(self.caliber_mm_spin, target)

    def _on_caliber_mm_changed(self, val: float) -> None:
        target = units.in_from_mm(val)
        if abs(self.caliber_in_spin.value() - target) > 0.001:
            _set_linked(self.caliber_in_spin, target)

    def _build_shell_group(self) -> QGroupBox:
        box = QGroupBox("Primary Shell")
        form = QFormLayout(box)
        self.shell_id_edit = QLineEdit()
        self.shell_id_edit.setPlaceholderText("e.g. UK_APC_MkVIII")
        form.addRow("Shell ID *:", self.shell_id_edit)
        self.shell_type_combo = QComboBox()
        self.shell_type_combo.addItem(_CHOOSE_TEXT, None)
        for st in ShellType:
            self.shell_type_combo.addItem(st.value, st.value)
        form.addRow("Type *:", self.shell_type_combo)
        self.shell_w_lb_spin = _unset_spin(5000.0, decimals=2, suffix=" lb")
        self.shell_w_lb_spin.valueChanged.connect(self._on_shell_lb_changed)
        form.addRow("Total weight *:", self.shell_w_lb_spin)
        self.shell_w_kg_spin = _unset_spin(2300.0, decimals=2, suffix=" kg")
        self.shell_w_kg_spin.valueChanged.connect(self._on_shell_kg_changed)
        form.addRow("(metric, converted):", self.shell_w_kg_spin)
        self.shell_mv_new_spin = _unset_spin(4000.0, decimals=1, suffix=" fps")
        form.addRow("New-gun MV:", self.shell_mv_new_spin)
        self.shell_mv_avg_spin = _unset_spin(4000.0, decimals=1, suffix=" fps")
        form.addRow("Avg-gun MV:", self.shell_mv_avg_spin)
        self.shell_cap_combo = QComboBox()
        self.shell_cap_combo.addItem("(not stated)", None)
        for c in CapType:
            self.shell_cap_combo.addItem(c.value, c.value)
        form.addRow("Cap type:", self.shell_cap_combo)
        self.shell_windscreen_check = QCheckBox("Has ballistic windscreen")
        form.addRow("", self.shell_windscreen_check)
        return box

    def _on_shell_lb_changed(self, val: float) -> None:
        target = units.kg_from_lb(val)
        if abs(self.shell_w_kg_spin.value() - target) > 0.005:
            _set_linked(self.shell_w_kg_spin, target)

    def _on_shell_kg_changed(self, val: float) -> None:
        target = units.lb_from_kg(val)
        if abs(self.shell_w_lb_spin.value() - target) > 0.01:
            _set_linked(self.shell_w_lb_spin, target)

    def _build_fh80_group(self) -> QGroupBox:
        box = QGroupBox("FACEHARD (FH80) projectile class and body weight")
        layout = QVBoxLayout(box)
        form = QFormLayout()

        self.shell_fh80_nation_combo = QComboBox()
        self.shell_fh80_nation_combo.addItem("(none — FACEHARD will refuse this shell)", None)
        for nation, name in sorted(projectile_menu.NATION_NAMES.items()):
            self.shell_fh80_nation_combo.addItem(f"{nation}. {name}", nation)
        self.shell_fh80_nation_combo.currentIndexChanged.connect(self._refresh_fh80_proj_combo)
        form.addRow("FH80 nation:", self.shell_fh80_nation_combo)

        self.shell_fh80_proj_combo = QComboBox()
        # Okun's menu lines are long; do not let them set the dialog's width.
        self.shell_fh80_proj_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.shell_fh80_proj_combo.setMinimumContentsLength(48)
        self.shell_fh80_proj_combo.addItem("(none)", None)
        self.shell_fh80_proj_combo.currentIndexChanged.connect(self._refresh_fh80_note)
        form.addRow("FH80 projectile class:", self.shell_fh80_proj_combo)

        body_row = QHBoxLayout()
        self.shell_body_w_spin = _unset_spin(5000.0, decimals=2, suffix=" lb")
        body_row.addWidget(self.shell_body_w_spin, stretch=1)
        self.shell_body_unknown_check = QCheckBox("Body weight not known")
        self.shell_body_unknown_check.toggled.connect(self._on_body_unknown_toggled)
        body_row.addWidget(self.shell_body_unknown_check)
        body_row_w = QWidget()
        body_row_w.setLayout(body_row)
        body_row.setContentsMargins(0, 0, 0, 0)
        form.addRow("Body weight (WB):", body_row_w)
        layout.addLayout(form)

        self.fh80_note_label = _wrapped_label("", style=_NOTE_STYLE)
        # Okun's menu text is shown as written, including < > & characters.
        self.fh80_note_label.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.fh80_note_label)
        return box

    def _on_body_unknown_toggled(self, unknown: bool) -> None:
        self.shell_body_w_spin.setEnabled(not unknown)
        self._refresh_fh80_note()

    def _refresh_fh80_proj_combo(self) -> None:
        nation = self.shell_fh80_nation_combo.currentData()
        combo = self.shell_fh80_proj_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("(none)" if nation is None else _CHOOSE_TEXT, None)
        if nation is not None:
            # Okun's own menu text for the nation (FH80SBM1.BAS / FH80SBM2.BAS),
            # as ported in `projectile_menu`; the full two-line entry is the
            # item's tooltip.
            for index, label in projectile_menu.menu_entries(nation):
                combo.addItem(f"{index}. {label}", index)
                combo.setItemData(
                    combo.count() - 1,
                    projectile_menu.menu_text(nation, index),
                    Qt.ItemDataRole.ToolTipRole,
                )
        # The closed box stays narrow; the drop-down list is widened to show
        # the menu lines in full (up to a width that still fits a small
        # screen — the note below the box always has the whole entry).
        view = combo.view()
        metrics = view.fontMetrics()
        widest = max(metrics.horizontalAdvance(combo.itemText(i)) for i in range(combo.count()))
        view.setMinimumWidth(min(widest + 2 * view.frameWidth() + 40, 1000))
        combo.blockSignals(False)
        self._refresh_fh80_note()

    def _refresh_fh80_note(self) -> None:
        nation = self.shell_fh80_nation_combo.currentData()
        proj = self.shell_fh80_proj_combo.currentData()
        lines: list[str] = []
        if nation is None:
            lines.append(
                "No FH80 class: FACEHARD will refuse this shell (it works "
                "only with Okun's own projectile classes). The other kernels "
                "do not use a class."
            )
            lines.append(f"Body weight is optional here. {_WB_RULE}")
        elif proj is None:
            lines.append(
                "Choose the projectile class from Okun's menu for this "
                "nation, or set the FH80 nation back to (none)."
            )
        else:
            lines.append(
                f"Okun's menu entry {proj} "
                f"({projectile_menu.menu_citation(nation)}):"
            )
            lines.append(projectile_menu.menu_label(nation, proj))
            if projectile_menu.is_estimated(nation, proj):
                lines.append("(*) = estimated by Okun from limited data.")
            lines.append("")
            lines.append(
                "With a class chosen, enter the body weight WB or tick "
                f"'Body weight not known'. {_WB_RULE}"
            )
            if abs(get_projectile(nation, proj).apcap) == 1:
                lines.append(
                    "This class has a soft AP cap or a hood: without a body "
                    "weight FACEHARD refuses the shell (the cap weight sets "
                    "its quality limit, FH80SBM2.BAS:370)."
                )
            else:
                lines.append(_WB_UNKNOWN_CONSEQUENCE)
        self.fh80_note_label.setText("\n".join(lines))

    def _build_sources_group(self) -> QGroupBox:
        box = QGroupBox("Citations (optional)")
        layout = QVBoxLayout(box)
        layout.addWidget(_wrapped_label(
            "<i>If you have a primary or rigorous-secondary citation for the "
            "values above, list it here. If you don't, leave it blank — the "
            "entry will be tagged as user-unverified, which the historian "
            "can revisit later.</i>"
        ))
        self.source_text_edit = QLineEdit()
        self.source_text_edit.setPlaceholderText(
            "e.g. NavWeaps WNBR_8-50_mk8.php; Friedman, U.S. Cruisers (1984)"
        )
        layout.addWidget(QLabel("Citation text:"))
        layout.addWidget(self.source_text_edit)
        self.source_url_edit = QLineEdit()
        self.source_url_edit.setPlaceholderText(
            "Optional URL, e.g. http://www.navweaps.com/Weapons/WNBR_8-50_mk8.php"
        )
        layout.addWidget(QLabel("URL (optional):"))
        layout.addWidget(self.source_url_edit)
        return box

    def _build_notes_group(self) -> QGroupBox:
        box = QGroupBox("Notes (optional)")
        layout = QVBoxLayout(box)
        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText(
            "Caveats, mark differences, why values were chosen, deviations from "
            "the simpler conventions, etc."
        )
        self.notes_edit.setMaximumHeight(80)
        layout.addWidget(self.notes_edit)
        return box

    def _on_save(self) -> None:
        payload = self._assemble_payload()
        if payload is None:
            return
        try:
            gun = Gun.model_validate(payload)
        except ValidationError as e:
            self._show_problems(_make_validation_text(e))
            return
        if self._persist:
            try:
                self._saved_path = save_user_gun(gun, root=self._user_root)
            except (UserDataPathError, UserEntryExistsError) as e:
                self._show_problems([str(e)])
                return
            except (OSError, yaml.YAMLError) as e:
                self._show_problems([
                    f"The gun could not be saved: {_describe_save_error(e)}",
                    "Nothing you typed is lost — fix the cause and press Save again.",
                ])
                return
        self._result_gun = gun
        self.error_label.setVisible(False)
        self.accept()

    def _assemble_payload(self) -> dict | None:
        """The gun as a dict for `Gun.model_validate`, or None after showing
        every problem found inline. Only what was entered goes in."""
        problems: list[str] = []

        gun_id = self.id_edit.text().strip()
        if not gun_id:
            problems.append("ID is required.")
        else:
            conflict = find_user_entry_conflict(
                "guns", gun_id, self._existing_ids, self._user_root,
            )
            if conflict:
                problems.append(conflict)

        nation = self.nation_combo.currentData()
        if nation is None:
            problems.append("Nation: choose one.")

        caliber_in = _entered(self.caliber_in_spin)
        caliber_mm = _entered(self.caliber_mm_spin)
        if caliber_in is None or caliber_mm is None:
            problems.append("Caliber is required (type inches or millimetres).")

        barrel_calibers = _entered(self.calibers_spin)
        if barrel_calibers is None:
            problems.append("Barrel length in calibers is required.")

        shell_id = self.shell_id_edit.text().strip()
        if not shell_id:
            problems.append("Shell ID is required.")

        shell_type = self.shell_type_combo.currentData()
        if shell_type is None:
            problems.append("Shell type: choose one.")

        weight_lb = _entered(self.shell_w_lb_spin)
        weight_kg = _entered(self.shell_w_kg_spin)
        if weight_lb is None or weight_kg is None:
            problems.append("Total shell weight is required (type pounds or kilograms).")

        fh80_nation = self.shell_fh80_nation_combo.currentData()
        fh80_proj = self.shell_fh80_proj_combo.currentData()
        if fh80_nation is not None and fh80_proj is None:
            problems.append(
                "FH80 projectile class: choose the class from Okun's menu, or "
                "set the FH80 nation back to (none)."
            )

        body_unknown = self.shell_body_unknown_check.isChecked()
        body_weight = None if body_unknown else _entered(self.shell_body_w_spin)
        if fh80_proj is not None and body_weight is None and not body_unknown:
            problems.append(
                "Body weight (WB): an FH80 projectile class is chosen, so "
                "enter the body weight, or tick 'Body weight not known'. "
                + _WB_UNKNOWN_CONSEQUENCE
            )
        if (
            body_weight is not None and weight_lb is not None
            and not weight_lb / 2.0 <= body_weight <= weight_lb
        ):
            problems.append(
                f"Body weight {body_weight:g} lb is outside FACEHARD's limits "
                f"for a {weight_lb:g} lb projectile: it must lie between half "
                f"the total weight ({weight_lb / 2.0:g} lb) and the total "
                "weight (FH80SBM2.BAS:359-366)."
            )

        if problems:
            self._show_problems(problems)
            return None
        self.error_label.setVisible(False)

        # Source field is optional. If empty, attach a dummy citation so any
        # downstream code that iterates _sources keeps working and the entry
        # is clearly tagged as user-unverified in the audit trail.
        sources = _sources_payload(self.source_text_edit, self.source_url_edit)

        shell: dict = {
            "id": shell_id,
            "type": shell_type,
            "weight_lb": weight_lb,
            "weight_kg": weight_kg,
            "_sources": sources,
        }
        if body_weight is not None:
            shell["body_weight_lb"] = body_weight
        if (mv_new := _entered(self.shell_mv_new_spin)) is not None:
            shell["new_gun_mv_fps"] = mv_new
        if (mv_avg := _entered(self.shell_mv_avg_spin)) is not None:
            shell["avg_gun_mv_fps"] = mv_avg
        if (cap := self.shell_cap_combo.currentData()) is not None:
            shell["cap_type"] = cap
        if self.shell_windscreen_check.isChecked():
            shell["windscreen"] = True
        if fh80_nation is not None:
            shell["fh80_nation_index"] = fh80_nation
            shell["fh80_projectile_index"] = fh80_proj

        payload: dict = {
            "id": gun_id,
            "nation": nation,
            "name": self.name_edit.text().strip() or gun_id,
            "caliber_mm": caliber_mm,
            "caliber_in": caliber_in,
            "barrel_calibers": barrel_calibers,
            "shells": [shell],
            "_sources": sources,
        }
        if (year := _entered(self.year_spin)) is not None:
            payload["year_introduced"] = int(year)
        ships = [s.strip() for s in self.ships_edit.text().split(",") if s.strip()]
        if ships:
            payload["ships"] = ships
        if notes := self.notes_edit.toPlainText().strip():
            payload["notes"] = notes
        return payload

    def _show_problems(self, problems: list[str]) -> None:
        self.error_label.setText("\n".join(f"• {p}" for p in problems))
        self.error_label.setVisible(True)

    def result_gun(self) -> Gun | None:
        return self._result_gun

    def saved_path(self) -> Path | None:
        """The file the gun was written to, when `persist=True` and Save succeeded."""
        return self._saved_path


# ---------------------------------------------------------------------------
# Add Armor dialog
# ---------------------------------------------------------------------------


class AddArmorDialog(QDialog):
    """Dialog for entering a new user-defined armor.

    `existing_armor_ids` are the armor ids already in the registry (curated
    and user). They serve two purposes: a new id may not collide with one
    (see `AddGunDialog`), and the neighbor armors of an unsourced PQF are
    chosen from them. `user_root` and `persist` are as for `AddGunDialog`.
    """

    # Pages of `metallurgy_stack`.
    _PAGE_NO_TYPE = 0
    _PAGE_FACE_HARDENED = 1
    _PAGE_SINGLE_BHN = 2

    def __init__(
        self,
        existing_armor_ids: Iterable[str],
        parent: QWidget | None = None,
        *,
        user_root: Path | None = None,
        persist: bool = False,
    ):
        super().__init__(parent)
        self.setWindowTitle("Add User-Defined Armor")
        self.resize(760, 860)
        self._existing_ids = set(existing_armor_ids)
        self._user_root = user_root
        self._persist = persist
        self._result_armor: Armor | None = None
        self._saved_path: Path | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        layout.addWidget(_wrapped_label(_INTRO_TEXT))
        layout.addWidget(self._build_identity_group())
        layout.addWidget(self._build_metallurgy_group())
        self.kernel_note_label = _wrapped_label("", style=_NOTE_STYLE)
        layout.addWidget(self.kernel_note_label)
        layout.addWidget(self._build_pqf_group())
        layout.addWidget(self._build_sources_group())
        layout.addWidget(self._build_notes_group())
        layout.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll, stretch=1)

        self.error_label = _make_error_label()
        outer.addWidget(self.error_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

        # Bring every dependent widget into line with the initial choices.
        self._on_type_changed()

    def _build_identity_group(self) -> QGroupBox:
        box = QGroupBox("Armor Identity")
        form = QFormLayout(box)
        self.id_edit = QLineEdit()
        self.id_edit.setPlaceholderText("e.g. UK_KC_1925 (unique; letters, digits, _ . -)")
        form.addRow("ID *:", self.id_edit)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(
            "e.g. 'British KC interwar' (the ID is shown if left blank)"
        )
        form.addRow("Name:", self.name_edit)
        self.nation_combo = QComboBox()
        _populate_nation_combo(self.nation_combo)
        form.addRow("Nation *:", self.nation_combo)
        self.type_combo = QComboBox()
        self.type_combo.addItem(_CHOOSE_TEXT, None)
        for at in ArmorType:
            self.type_combo.addItem(at.value, at.value)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        form.addRow("Type *:", self.type_combo)
        self.year_lo_spin = _unset_year_spin()
        self.year_hi_spin = _unset_year_spin()
        year_row = QHBoxLayout()
        year_row.setContentsMargins(0, 0, 0, 0)
        year_row.addWidget(self.year_lo_spin)
        year_row.addWidget(QLabel("to"))
        year_row.addWidget(self.year_hi_spin)
        year_row_w = QWidget()
        year_row_w.setLayout(year_row)
        form.addRow("Years *:", year_row_w)
        return box

    def _build_metallurgy_group(self) -> QGroupBox:
        box = QGroupBox("Metallurgy")
        # A stacked widget that flips between the face-hardened fields and the
        # single-BHN fields (homogeneous, wrought iron).
        layout = QVBoxLayout(box)
        self.metallurgy_stack = QStackedWidget()

        self.metallurgy_stack.addWidget(QLabel("Choose the armor type first."))

        # Face-hardened pane
        fh = QWidget()
        fh_form = QFormLayout(fh)
        self.bhn_face_spin = _unset_spin(1000.0, decimals=0)
        fh_form.addRow("BHN (face) *:", self.bhn_face_spin)
        self.bhn_back_spin = _unset_spin(1000.0, decimals=0)
        fh_form.addRow("BHN (back) *:", self.bhn_back_spin)
        self.chill_depth_spin = _unset_spin(1.0, decimals=2, step=0.05)
        fh_form.addRow("Chill depth (fraction of thickness):", self.chill_depth_spin)
        self.blt_spin = _unset_spin(1.0, decimals=2, step=0.05)
        fh_form.addRow("Back-layer thickness (fraction):", self.blt_spin)
        self.fh80_index_combo = QComboBox()
        self.fh80_index_combo.addItem(_CHOOSE_TEXT, None)
        self.fh80_index_combo.addItem(
            "None of Okun's 25 classes — FACEHARD will refuse this armor",
            _NO_FH80_ARMOR_CLASS,
        )
        for idx in FH80ArmorIndex:
            self.fh80_index_combo.addItem(f"#{int(idx)} — {idx.name}", int(idx))
        fh_form.addRow("FH80 armor class *:", self.fh80_index_combo)
        self.metallurgy_stack.addWidget(fh)

        # Homogeneous / wrought-iron pane
        hg = QWidget()
        hg_form = QFormLayout(hg)
        self.bhn_spin = _unset_spin(1000.0, decimals=0)
        self.bhn_label = QLabel("BHN *:")
        hg_form.addRow(self.bhn_label, self.bhn_spin)
        self.metallurgy_stack.addWidget(hg)

        layout.addWidget(self.metallurgy_stack)

        # Always-visible fields
        common_form = QFormLayout()
        self.pe_spin = _unset_spin(1.0, decimals=3, step=0.01)
        self.pe_spin.setToolTip(
            "As a fraction: 0.25 means 25 %. M79APCLC asks for 10 % or more "
            "(M79apclc.bas:59-61); it changes the result only below 25 % and "
            "for projectiles over 8 inches (M79apclc.bas:56-58, 68)."
        )
        common_form.addRow("Percent elongation * (fraction, 0.25 = 25 %):", self.pe_spin)
        layout.addLayout(common_form)
        return box

    def _build_pqf_group(self) -> QGroupBox:
        box = QGroupBox("Plate Quality Factor (PQF)")
        layout = QVBoxLayout(box)
        layout.addWidget(_wrapped_label(_PQF_INTRO))

        # Wrought iron only: no kernel models it, so a PQF block is optional
        # (the data model requires one for the other two types).
        self.pqf_record_check = QCheckBox(
            "Record a PQF for this armor (optional for wrought iron: no kernel reads it)"
        )
        self.pqf_record_check.toggled.connect(self._sync_pqf_widgets)
        layout.addWidget(self.pqf_record_check)

        self.pqf_sourced_check = QCheckBox("Sourced (PQF value documented — citation required)")
        self.pqf_sourced_check.setChecked(False)
        self.pqf_sourced_check.toggled.connect(self._sync_pqf_widgets)
        layout.addWidget(self.pqf_sourced_check)

        self.pqf_form = QFormLayout()
        self.pqf_value_spin = _unset_spin(2.0, decimals=3, step=0.01)
        self.pqf_form.addRow("PQF value * (when sourced):", self.pqf_value_spin)
        self.pqf_unc_low_spin = _unset_spin(2.0, decimals=3, step=0.01)
        self.pqf_form.addRow("Uncertainty low:", self.pqf_unc_low_spin)
        self.pqf_unc_high_spin = _unset_spin(2.0, decimals=3, step=0.01)
        self.pqf_form.addRow("Uncertainty high:", self.pqf_unc_high_spin)
        layout.addLayout(self.pqf_form)

        layout.addWidget(_wrapped_label(_NEIGHBOR_INTRO))
        neighbor_row = QHBoxLayout()
        # Editable so an ID can be typed (with completion); only IDs that
        # exist are accepted by Add.
        self.neighbor_combo = QComboBox()
        self.neighbor_combo.setEditable(True)
        self.neighbor_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.neighbor_combo.addItems(sorted(self._existing_ids))
        completer = self.neighbor_combo.completer()
        if completer is not None:
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.neighbor_combo.setCurrentIndex(-1)
        self.neighbor_combo.setEditText("")
        # The combo's own line edit, under the name the first version of
        # this dialog gave its free-text neighbor field.
        self.neighbor_id_edit = self.neighbor_combo.lineEdit()
        self.neighbor_id_edit.setPlaceholderText("existing armor ID — type to search")
        neighbor_row.addWidget(self.neighbor_combo, stretch=2)
        self.neighbor_rel_combo = QComboBox()
        self.neighbor_rel_combo.addItem("upper", "upper")
        self.neighbor_rel_combo.addItem("lower", "lower")
        neighbor_row.addWidget(self.neighbor_rel_combo)
        self.neighbor_add_button = QPushButton("Add")
        self.neighbor_add_button.setAutoDefault(False)
        self.neighbor_add_button.clicked.connect(self._add_neighbor)
        neighbor_row.addWidget(self.neighbor_add_button)
        layout.addLayout(neighbor_row)

        list_row = QHBoxLayout()
        self.neighbor_list = QListWidget()
        self.neighbor_list.setMaximumHeight(80)
        list_row.addWidget(self.neighbor_list, stretch=1)
        self.neighbor_remove_button = QPushButton("Remove selected")
        self.neighbor_remove_button.setAutoDefault(False)
        self.neighbor_remove_button.clicked.connect(self._remove_selected_neighbor)
        list_row.addWidget(self.neighbor_remove_button, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(list_row)
        return box

    def _neighbors(self) -> list[dict[str, str]]:
        out: list[dict[str, str]] = []
        for i in range(self.neighbor_list.count()):
            data = self.neighbor_list.item(i).data(Qt.ItemDataRole.UserRole)
            if isinstance(data, dict):
                out.append(dict(data))
        return out

    def _add_neighbor(self) -> None:
        name = self.neighbor_combo.currentText().strip()
        if not name:
            return
        if name not in self._existing_ids:
            near = sorted(i for i in self._existing_ids if i.casefold() == name.casefold())
            hint = f" Did you mean {near[0]!r}?" if near else ""
            self._show_problems([
                f"Neighbor {name!r} is not an existing armor ID.{hint} "
                "Choose one from the list."
            ])
            return
        for listed in self._neighbors():
            if listed["id"] == name:
                self._show_problems([
                    f"Neighbor {name!r} is already listed "
                    f"(as {listed['relationship']}). Remove it first to change it."
                ])
                return
        rel = self.neighbor_rel_combo.currentData()
        item = QListWidgetItem(f"{name}  ({rel})")
        item.setData(Qt.ItemDataRole.UserRole, {"id": name, "relationship": rel})
        self.neighbor_list.addItem(item)
        self.neighbor_combo.setCurrentIndex(-1)
        self.neighbor_combo.setEditText("")
        self.error_label.setVisible(False)

    def _remove_selected_neighbor(self) -> None:
        row = self.neighbor_list.currentRow()
        if row >= 0:
            self.neighbor_list.takeItem(row)

    def _pqf_is_recorded(self) -> bool:
        """False only for a wrought-iron armor whose PQF box is unticked."""
        if self.type_combo.currentData() == ArmorType.WROUGHT_IRON.value:
            return self.pqf_record_check.isChecked()
        return True

    def _sync_pqf_widgets(self) -> None:
        recorded = self._pqf_is_recorded()
        sourced = self.pqf_sourced_check.isChecked()
        self.pqf_sourced_check.setEnabled(recorded)
        for spin in (self.pqf_value_spin, self.pqf_unc_low_spin, self.pqf_unc_high_spin):
            spin.setEnabled(recorded and sourced)
        for widget in (self.neighbor_combo, self.neighbor_rel_combo, self.neighbor_add_button):
            widget.setEnabled(recorded and not sourced)
        # The list and its Remove button stay usable whenever a PQF is
        # recorded, so neighbors listed before 'Sourced' was ticked can
        # still be taken out (Save refuses to drop them silently).
        self.neighbor_list.setEnabled(recorded)
        self.neighbor_remove_button.setEnabled(recorded)

    def _build_sources_group(self) -> QGroupBox:
        box = QGroupBox("Citations (optional, unless the PQF is marked Sourced)")
        layout = QVBoxLayout(box)
        layout.addWidget(_wrapped_label(
            "<i>Leave blank if you don't have a citation; the entry will be "
            "tagged user-unverified. A PQF marked 'Sourced' needs its "
            "source here.</i>"
        ))
        self.source_text_edit = QLineEdit()
        self.source_text_edit.setPlaceholderText(
            "e.g. Robertson 1957; NavWeaps tech-040.php"
        )
        layout.addWidget(QLabel("Citation text:"))
        layout.addWidget(self.source_text_edit)
        self.source_url_edit = QLineEdit()
        self.source_url_edit.setPlaceholderText("Optional URL")
        layout.addWidget(QLabel("URL (optional):"))
        layout.addWidget(self.source_url_edit)
        return box

    def _build_notes_group(self) -> QGroupBox:
        box = QGroupBox("Notes (optional)")
        layout = QVBoxLayout(box)
        self.notes_edit = QTextEdit()
        self.notes_edit.setMaximumHeight(80)
        layout.addWidget(self.notes_edit)
        return box

    def _on_type_changed(self) -> None:
        armor_type = self.type_combo.currentData()
        if armor_type is None:
            page = self._PAGE_NO_TYPE
        elif armor_type == ArmorType.FACE_HARDENED.value:
            page = self._PAGE_FACE_HARDENED
        else:
            page = self._PAGE_SINGLE_BHN
        self.metallurgy_stack.setCurrentIndex(page)
        is_wrought_iron = armor_type == ArmorType.WROUGHT_IRON.value
        self.bhn_label.setText("BHN:" if is_wrought_iron else "BHN *:")
        self.pqf_record_check.setVisible(is_wrought_iron)
        self.kernel_note_label.setText(_ARMOR_KERNEL_NOTE_BY_TYPE[armor_type])
        self._sync_pqf_widgets()

    def _on_save(self) -> None:
        payload = self._assemble_payload()
        if payload is None:
            return
        try:
            armor = Armor.model_validate(payload)
        except ValidationError as e:
            self._show_problems(_make_validation_text(e))
            return
        if self._persist:
            try:
                self._saved_path = save_user_armor(armor, root=self._user_root)
            except (UserDataPathError, UserEntryExistsError) as e:
                self._show_problems([str(e)])
                return
            except (OSError, yaml.YAMLError) as e:
                self._show_problems([
                    f"The armor could not be saved: {_describe_save_error(e)}",
                    "Nothing you typed is lost — fix the cause and press Save again.",
                ])
                return
        self._result_armor = armor
        self.error_label.setVisible(False)
        self.accept()

    def _assemble_pqf_block(
        self, sources: list[dict[str, str]], problems: list[str],
    ) -> dict | None:
        """The PQF block as a dict; problems found are appended to `problems`."""
        is_sourced = self.pqf_sourced_check.isChecked()
        neighbors = self._neighbors()
        pending = self.neighbor_combo.currentText().strip()
        block: dict = {"is_sourced": is_sourced, "_sources": sources}

        if is_sourced:
            value = _entered(self.pqf_value_spin)
            if value is None:
                problems.append("PQF value is required when the PQF is marked Sourced.")
            if not self.source_text_edit.text().strip():
                problems.append(
                    "A PQF marked 'Sourced' needs its source: enter it under "
                    "'Citation text', or untick 'Sourced' and bracket the "
                    "armor by neighbor armors instead."
                )
            if neighbors or pending:
                problems.append(
                    "Neighbor armors are listed (or typed in) but the PQF is "
                    "marked 'Sourced', which does not use neighbors. Remove "
                    "them, or untick 'Sourced' — they are not dropped for you."
                )
            low = _entered(self.pqf_unc_low_spin)
            high = _entered(self.pqf_unc_high_spin)
            if value is not None and low is not None and low > value:
                problems.append("PQF uncertainty low is above the PQF value.")
            if value is not None and high is not None and high < value:
                problems.append("PQF uncertainty high is below the PQF value.")
            if value is not None:
                block["value"] = value
            if low is not None:
                block["uncertainty_low"] = low
            if high is not None:
                block["uncertainty_high"] = high
        else:
            if pending:
                problems.append(
                    f"Neighbor {pending!r} is typed in but was not added: "
                    "click Add, or clear the field."
                )
            if not neighbors:
                problems.append(
                    "An unsourced PQF needs at least one neighbor armor "
                    "(choose an existing armor ID and click Add), or tick "
                    "'Sourced' and give the value and its source."
                )
            block["pqf_neighbors"] = neighbors
        return block

    def _assemble_payload(self) -> dict | None:
        """The armor as a dict for `Armor.model_validate`, or None after
        showing every problem found inline. Only what was entered goes in."""
        problems: list[str] = []

        armor_id = self.id_edit.text().strip()
        if not armor_id:
            problems.append("ID is required.")
        else:
            conflict = find_user_entry_conflict(
                "armors", armor_id, self._existing_ids, self._user_root,
            )
            if conflict:
                problems.append(conflict)

        nation = self.nation_combo.currentData()
        if nation is None:
            problems.append("Nation: choose one.")

        armor_type = self.type_combo.currentData()
        if armor_type is None:
            problems.append("Type: choose one.")

        year_lo = _entered(self.year_lo_spin)
        year_hi = _entered(self.year_hi_spin)
        if year_lo is None or year_hi is None:
            problems.append("Years: enter the first and the last year.")
        elif year_lo > year_hi:
            problems.append("Years: the first year is after the last year.")

        pct_elongation = _entered(self.pe_spin)
        if pct_elongation is None:
            problems.append(
                "Percent elongation is required (as a fraction: 0.25 means 25 %)."
            )

        # Source field is optional. If empty, attach a dummy citation so the
        # entry is clearly tagged as user-unverified in the audit trail
        # rather than silently presenting fabricated-looking data.
        sources = _sources_payload(self.source_text_edit, self.source_url_edit)

        payload: dict = {
            "id": armor_id,
            "nation": nation,
            "name": self.name_edit.text().strip() or armor_id,
            "type": armor_type,
            "years": [year_lo, year_hi],
            "pct_elongation": pct_elongation,
            "_sources": sources,
        }
        if notes := self.notes_edit.toPlainText().strip():
            payload["notes"] = notes

        if armor_type == ArmorType.FACE_HARDENED.value:
            bhn_face = _entered(self.bhn_face_spin)
            bhn_back = _entered(self.bhn_back_spin)
            if bhn_face is None or bhn_back is None:
                problems.append("BHN (face) and BHN (back) are required for face-hardened armor.")
            payload["bhn_face"] = bhn_face
            payload["bhn_back"] = bhn_back
            if (chill := _entered(self.chill_depth_spin)) is not None:
                payload["chill_depth_pct"] = chill
            if (blt := _entered(self.blt_spin)) is not None:
                payload["blt"] = blt
            fh80_class = self.fh80_index_combo.currentData()
            if fh80_class is None:
                problems.append(
                    "FH80 armor class: choose which of Okun's 25 classes this "
                    "armor is, or 'None of Okun's 25 classes' (FACEHARD will "
                    "then refuse this armor)."
                )
            elif fh80_class != _NO_FH80_ARMOR_CLASS:
                payload["fh80_armor_index"] = fh80_class
            payload["pqf_facehard"] = self._assemble_pqf_block(sources, problems)
        elif armor_type is not None:
            bhn = _entered(self.bhn_spin)
            if bhn is None and armor_type == ArmorType.HOMOGENEOUS.value:
                problems.append("BHN is required for homogeneous armor.")
            if bhn is not None:
                payload["bhn"] = bhn
            if self._pqf_is_recorded():
                payload["pqf_m79apclc"] = self._assemble_pqf_block(sources, problems)
            elif self._neighbors() or self.neighbor_combo.currentText().strip():
                problems.append(
                    "Neighbor armors are listed (or typed in) but 'Record a "
                    "PQF for this armor' is not ticked. Remove them, or tick "
                    "it — they are not dropped for you."
                )

        if problems:
            self._show_problems(problems)
            return None
        self.error_label.setVisible(False)
        return payload

    def _show_problems(self, problems: list[str]) -> None:
        self.error_label.setText("\n".join(f"• {p}" for p in problems))
        self.error_label.setVisible(True)

    def result_armor(self) -> Armor | None:
        return self._result_armor

    def saved_path(self) -> Path | None:
        """The file the armor was written to, when `persist=True` and Save succeeded."""
        return self._saved_path
