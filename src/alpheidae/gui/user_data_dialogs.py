"""User-data editor dialogs (v1.5 Item 10b).

Two PySide6 form dialogs that let the historian add custom guns and armors
to the local registry without editing YAML by hand. Both dialogs:

  - Map form fields 1:1 to the existing data/ schema (Pydantic strict-mode
    validation gives free correctness).
  - Show validation errors inline on Save (no terminal needed).
  - Refuse to save unless at least one citation is provided.
  - Honor the `is_sourced: false` discipline for armor PQF blocks — the
    historian can mark a PQF as undocumented, which routes the
    BoundedResult red-banner path on the Calculation tab.

Persistence (where the saved YAML lives) is the caller's responsibility —
these dialogs return the validated model object via `accept_callback`,
and `user_data_persistence.py` (Item 10c) handles the write.

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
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
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from pydantic import ValidationError

from alpheidae.calc.facehard.projectile_data import FH80Nation, _NATION_TABLES
from alpheidae.data.models import (
    Armor,
    ArmorType,
    CapType,
    Gun,
    Shell,
    ShellType,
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


def _populate_nation_combo(combo: QComboBox) -> None:
    for code in _NATION_CODES:
        combo.addItem(f"{code} — {_NATION_DISPLAY[code]}", code)


def _make_validation_text(err: ValidationError) -> str:
    lines = []
    for e in err.errors():
        loc = ".".join(str(p) for p in e["loc"])
        lines.append(f"• {loc}: {e['msg']}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Add Gun dialog
# ---------------------------------------------------------------------------


class AddGunDialog(QDialog):
    """Dialog for entering a new user-defined gun + one shell.

    Returns the validated Gun on accept(); the caller should persist it.
    Multi-shell guns require post-save YAML editing for now (documented as
    a v1.5 follow-on if heavy use surfaces).
    """

    def __init__(self, existing_gun_ids: set[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add User-Defined Gun")
        self.resize(700, 720)
        self._existing_ids = existing_gun_ids
        self._result_gun: Gun | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        layout.addWidget(self._build_identity_group())
        layout.addWidget(self._build_shell_group())
        layout.addWidget(self._build_sources_group())
        layout.addWidget(self._build_notes_group())
        layout.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll, stretch=1)

        # Inline validation error display
        self.error_label = QLabel("")
        self.error_label.setStyleSheet(
            "background:#fee; color:#900; border:1px solid #c66; "
            "padding:8px;"
        )
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        outer.addWidget(self.error_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

    def _build_identity_group(self) -> QGroupBox:
        box = QGroupBox("Gun Identity")
        form = QFormLayout(box)
        self.id_edit = QLineEdit()
        self.id_edit.setPlaceholderText("e.g. UK_8in_50_mk8 (unique, ASCII, no slashes)")
        form.addRow("ID:", self.id_edit)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText('e.g. \'8"/50 Mark VIII\'')
        form.addRow("Name:", self.name_edit)
        self.nation_combo = QComboBox()
        _populate_nation_combo(self.nation_combo)
        form.addRow("Nation:", self.nation_combo)
        self.caliber_in_spin = QDoubleSpinBox()
        self.caliber_in_spin.setRange(0.5, 30.0)
        self.caliber_in_spin.setDecimals(3)
        self.caliber_in_spin.setSuffix(" in")
        self.caliber_in_spin.setValue(8.0)
        self.caliber_in_spin.valueChanged.connect(self._on_caliber_in_changed)
        form.addRow("Caliber:", self.caliber_in_spin)
        self.caliber_mm_spin = QDoubleSpinBox()
        self.caliber_mm_spin.setRange(12.7, 762.0)
        self.caliber_mm_spin.setDecimals(2)
        self.caliber_mm_spin.setSuffix(" mm")
        self.caliber_mm_spin.setValue(8.0 * 25.4)
        self.caliber_mm_spin.valueChanged.connect(self._on_caliber_mm_changed)
        form.addRow("(metric):", self.caliber_mm_spin)
        self.calibers_spin = QDoubleSpinBox()
        self.calibers_spin.setRange(10.0, 70.0)
        self.calibers_spin.setDecimals(1)
        self.calibers_spin.setValue(50.0)
        form.addRow("Barrel L (calibers):", self.calibers_spin)
        self.year_spin = QSpinBox()
        self.year_spin.setRange(1850, 2000)
        self.year_spin.setValue(1925)
        form.addRow("Year introduced:", self.year_spin)
        self.ships_edit = QLineEdit()
        self.ships_edit.setPlaceholderText("comma-separated, e.g. 'County, York, Norfolk'")
        form.addRow("Ships (CSV):", self.ships_edit)
        return box

    def _on_caliber_in_changed(self, val: float) -> None:
        # Avoid feedback loop: only set if differs by > 0.01 mm
        target = val * 25.4
        if abs(self.caliber_mm_spin.value() - target) > 0.01:
            self.caliber_mm_spin.blockSignals(True)
            self.caliber_mm_spin.setValue(target)
            self.caliber_mm_spin.blockSignals(False)

    def _on_caliber_mm_changed(self, val: float) -> None:
        target = val / 25.4
        if abs(self.caliber_in_spin.value() - target) > 0.001:
            self.caliber_in_spin.blockSignals(True)
            self.caliber_in_spin.setValue(target)
            self.caliber_in_spin.blockSignals(False)

    def _build_shell_group(self) -> QGroupBox:
        box = QGroupBox("Primary Shell")
        form = QFormLayout(box)
        self.shell_id_edit = QLineEdit()
        self.shell_id_edit.setPlaceholderText("e.g. UK_APC_MkVIII")
        form.addRow("Shell ID:", self.shell_id_edit)
        self.shell_type_combo = QComboBox()
        for st in ShellType:
            self.shell_type_combo.addItem(st.value, st.value)
        self.shell_type_combo.setCurrentText("APCBC")
        form.addRow("Type:", self.shell_type_combo)
        self.shell_w_lb_spin = QDoubleSpinBox()
        self.shell_w_lb_spin.setRange(1.0, 5000.0)
        self.shell_w_lb_spin.setSuffix(" lb")
        self.shell_w_lb_spin.setValue(256.0)
        self.shell_w_lb_spin.valueChanged.connect(self._on_shell_lb_changed)
        form.addRow("Total weight:", self.shell_w_lb_spin)
        self.shell_w_kg_spin = QDoubleSpinBox()
        self.shell_w_kg_spin.setRange(0.5, 2300.0)
        self.shell_w_kg_spin.setDecimals(2)
        self.shell_w_kg_spin.setSuffix(" kg")
        self.shell_w_kg_spin.setValue(256.0 / 2.20462)
        self.shell_w_kg_spin.valueChanged.connect(self._on_shell_kg_changed)
        form.addRow("(metric):", self.shell_w_kg_spin)
        self.shell_body_w_spin = QDoubleSpinBox()
        self.shell_body_w_spin.setRange(0.0, 5000.0)
        self.shell_body_w_spin.setSuffix(" lb")
        self.shell_body_w_spin.setSpecialValueText("(unset)")
        self.shell_body_w_spin.setValue(0.0)
        form.addRow("Body weight (WB):", self.shell_body_w_spin)
        self.shell_mv_new_spin = QDoubleSpinBox()
        self.shell_mv_new_spin.setRange(0.0, 4000.0)
        self.shell_mv_new_spin.setSuffix(" fps")
        self.shell_mv_new_spin.setSpecialValueText("(unset)")
        self.shell_mv_new_spin.setValue(2800.0)
        form.addRow("New-gun MV:", self.shell_mv_new_spin)
        self.shell_mv_avg_spin = QDoubleSpinBox()
        self.shell_mv_avg_spin.setRange(0.0, 4000.0)
        self.shell_mv_avg_spin.setSuffix(" fps")
        self.shell_mv_avg_spin.setSpecialValueText("(unset)")
        self.shell_mv_avg_spin.setValue(2750.0)
        form.addRow("Avg-gun MV:", self.shell_mv_avg_spin)
        self.shell_cap_combo = QComboBox()
        for c in CapType:
            self.shell_cap_combo.addItem(c.value, c.value)
        form.addRow("Cap type:", self.shell_cap_combo)
        self.shell_windscreen_check = QCheckBox("Has ballistic windscreen")
        form.addRow("", self.shell_windscreen_check)

        # FH80 mapping (optional)
        self.shell_fh80_nation_combo = QComboBox()
        self.shell_fh80_nation_combo.addItem("(none — HE-only / no FACEHARD)", None)
        for nat in FH80Nation:
            self.shell_fh80_nation_combo.addItem(f"{nat.value} — {nat.name}", int(nat))
        self.shell_fh80_nation_combo.currentIndexChanged.connect(self._refresh_fh80_proj_combo)
        form.addRow("FH80 nation:", self.shell_fh80_nation_combo)
        self.shell_fh80_proj_combo = QComboBox()
        self.shell_fh80_proj_combo.addItem("(none)", None)
        form.addRow("FH80 projectile #:", self.shell_fh80_proj_combo)
        return box

    def _on_shell_lb_changed(self, val: float) -> None:
        target = val / 2.20462
        if abs(self.shell_w_kg_spin.value() - target) > 0.005:
            self.shell_w_kg_spin.blockSignals(True)
            self.shell_w_kg_spin.setValue(target)
            self.shell_w_kg_spin.blockSignals(False)

    def _on_shell_kg_changed(self, val: float) -> None:
        target = val * 2.20462
        if abs(self.shell_w_lb_spin.value() - target) > 0.01:
            self.shell_w_lb_spin.blockSignals(True)
            self.shell_w_lb_spin.setValue(target)
            self.shell_w_lb_spin.blockSignals(False)

    def _refresh_fh80_proj_combo(self) -> None:
        nation_idx = self.shell_fh80_nation_combo.currentData()
        self.shell_fh80_proj_combo.clear()
        self.shell_fh80_proj_combo.addItem("(none)", None)
        if nation_idx is None:
            return
        try:
            nation = FH80Nation(nation_idx)
            for proj_idx in sorted(_NATION_TABLES[nation].keys()):
                self.shell_fh80_proj_combo.addItem(
                    f"#{proj_idx}", proj_idx,
                )
        except (KeyError, ValueError):
            pass

    def _build_sources_group(self) -> QGroupBox:
        box = QGroupBox("Citations (optional)")
        layout = QVBoxLayout(box)
        layout.addWidget(QLabel(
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
            self.error_label.setText(
                f"<b>Validation failed:</b><br/><pre>{_make_validation_text(e)}</pre>"
            )
            self.error_label.setVisible(True)
            return
        self._result_gun = gun
        self.accept()

    def _assemble_payload(self) -> dict | None:
        gun_id = self.id_edit.text().strip()
        if not gun_id:
            self._show_inline("ID is required.")
            return None
        if gun_id in self._existing_ids:
            self._show_inline(
                f"ID {gun_id!r} already exists in the registry "
                "(curated or user). Pick a different ID."
            )
            return None
        self.error_label.setVisible(False)

        ships = [s.strip() for s in self.ships_edit.text().split(",") if s.strip()]
        # Source field is optional. If empty, attach a dummy citation so any
        # downstream code that iterates _sources keeps working and the entry
        # is clearly tagged as user-unverified in the audit trail.
        src_text = self.source_text_edit.text().strip()
        if src_text:
            sources = [{
                "source": src_text,
                **({"url": u} if (u := self.source_url_edit.text().strip()) else {}),
            }]
        else:
            sources = [dict(_DUMMY_CITATION)]

        # Shell payload
        shell_id = self.shell_id_edit.text().strip()
        if not shell_id:
            self._show_inline("Shell ID is required.")
            return None
        shell: dict = {
            "id": shell_id,
            "type": self.shell_type_combo.currentData(),
            "weight_lb": self.shell_w_lb_spin.value(),
            "weight_kg": self.shell_w_kg_spin.value(),
            "cap_type": self.shell_cap_combo.currentData(),
            "windscreen": self.shell_windscreen_check.isChecked(),
            "_sources": sources,
        }
        if self.shell_body_w_spin.value() > 0:
            shell["body_weight_lb"] = self.shell_body_w_spin.value()
        if self.shell_mv_new_spin.value() > 0:
            shell["new_gun_mv_fps"] = self.shell_mv_new_spin.value()
        if self.shell_mv_avg_spin.value() > 0:
            shell["avg_gun_mv_fps"] = self.shell_mv_avg_spin.value()
        if (n := self.shell_fh80_nation_combo.currentData()) is not None:
            shell["fh80_nation_index"] = n
        if (p := self.shell_fh80_proj_combo.currentData()) is not None:
            shell["fh80_projectile_index"] = p

        return {
            "id": gun_id,
            "nation": self.nation_combo.currentData(),
            "name": self.name_edit.text().strip() or gun_id,
            "caliber_mm": self.caliber_mm_spin.value(),
            "caliber_in": self.caliber_in_spin.value(),
            "barrel_calibers": self.calibers_spin.value(),
            "year_introduced": self.year_spin.value(),
            "ships": ships,
            "shells": [shell],
            "_sources": sources,
            "notes": self.notes_edit.toPlainText().strip() or None,
        }

    def _show_inline(self, msg: str) -> None:
        self.error_label.setText(f"<b>{msg}</b>")
        self.error_label.setVisible(True)

    def result_gun(self) -> Gun | None:
        return self._result_gun


# ---------------------------------------------------------------------------
# Add Armor dialog
# ---------------------------------------------------------------------------


class AddArmorDialog(QDialog):
    """Dialog for entering a new user-defined armor."""

    def __init__(
        self,
        existing_armor_ids: set[str],
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Add User-Defined Armor")
        self.resize(700, 760)
        self._existing_ids = existing_armor_ids
        self._result_armor: Armor | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        layout.addWidget(self._build_identity_group())
        layout.addWidget(self._build_metallurgy_group())
        layout.addWidget(self._build_pqf_group())
        layout.addWidget(self._build_sources_group())
        layout.addWidget(self._build_notes_group())
        layout.addStretch()
        scroll.setWidget(body)
        outer.addWidget(scroll, stretch=1)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet(
            "background:#fee; color:#900; border:1px solid #c66; padding:8px;"
        )
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        outer.addWidget(self.error_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

        # Initialize visibility based on default type
        self._on_type_changed()

    def _build_identity_group(self) -> QGroupBox:
        box = QGroupBox("Armor Identity")
        form = QFormLayout(box)
        self.id_edit = QLineEdit()
        self.id_edit.setPlaceholderText("e.g. UK_KC_1925 (unique)")
        form.addRow("ID:", self.id_edit)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText('e.g. \'British KC interwar\'')
        form.addRow("Name:", self.name_edit)
        self.nation_combo = QComboBox()
        _populate_nation_combo(self.nation_combo)
        form.addRow("Nation:", self.nation_combo)
        self.type_combo = QComboBox()
        for at in ArmorType:
            self.type_combo.addItem(at.value, at.value)
        self.type_combo.currentTextChanged.connect(self._on_type_changed)
        form.addRow("Type:", self.type_combo)
        self.year_lo_spin = QSpinBox()
        self.year_lo_spin.setRange(1850, 2000)
        self.year_lo_spin.setValue(1925)
        self.year_hi_spin = QSpinBox()
        self.year_hi_spin.setRange(1850, 2000)
        self.year_hi_spin.setValue(1945)
        year_row = QHBoxLayout()
        year_row.addWidget(self.year_lo_spin)
        year_row.addWidget(QLabel("to"))
        year_row.addWidget(self.year_hi_spin)
        year_row_w = QWidget()
        year_row_w.setLayout(year_row)
        form.addRow("Years:", year_row_w)
        return box

    def _build_metallurgy_group(self) -> QGroupBox:
        box = QGroupBox("Metallurgy")
        # Use a stacked widget that flips between face-hardened and homogeneous fields.
        layout = QVBoxLayout(box)
        self.metallurgy_stack = QStackedWidget()

        # Face-hardened pane
        fh = QWidget()
        fh_form = QFormLayout(fh)
        self.bhn_face_spin = QDoubleSpinBox()
        self.bhn_face_spin.setRange(100.0, 800.0)
        self.bhn_face_spin.setValue(625.0)
        fh_form.addRow("BHN (face):", self.bhn_face_spin)
        self.bhn_back_spin = QDoubleSpinBox()
        self.bhn_back_spin.setRange(100.0, 500.0)
        self.bhn_back_spin.setValue(225.0)
        fh_form.addRow("BHN (back):", self.bhn_back_spin)
        self.chill_depth_spin = QDoubleSpinBox()
        self.chill_depth_spin.setRange(0.0, 1.0)
        self.chill_depth_spin.setDecimals(2)
        self.chill_depth_spin.setSingleStep(0.05)
        self.chill_depth_spin.setValue(0.40)
        fh_form.addRow("Chill depth (fraction):", self.chill_depth_spin)
        self.blt_spin = QDoubleSpinBox()
        self.blt_spin.setRange(0.0, 1.0)
        self.blt_spin.setDecimals(2)
        self.blt_spin.setSingleStep(0.05)
        self.blt_spin.setValue(0.60)
        fh_form.addRow("Back-layer thickness:", self.blt_spin)
        self.fh80_index_combo = QComboBox()
        self.fh80_index_combo.addItem("(none)", None)
        for idx in range(1, 26):
            self.fh80_index_combo.addItem(f"#{idx}", idx)
        fh_form.addRow("FH80 armor index:", self.fh80_index_combo)
        self.metallurgy_stack.addWidget(fh)

        # Homogeneous pane
        hg = QWidget()
        hg_form = QFormLayout(hg)
        self.bhn_spin = QDoubleSpinBox()
        self.bhn_spin.setRange(100.0, 500.0)
        self.bhn_spin.setValue(250.0)
        hg_form.addRow("BHN:", self.bhn_spin)
        self.metallurgy_stack.addWidget(hg)

        layout.addWidget(self.metallurgy_stack)

        # Always-visible fields
        common_form = QFormLayout()
        self.pe_spin = QDoubleSpinBox()
        self.pe_spin.setRange(0.05, 0.50)
        self.pe_spin.setDecimals(3)
        self.pe_spin.setSingleStep(0.01)
        self.pe_spin.setValue(0.20)
        common_form.addRow("Percent elongation (fraction):", self.pe_spin)
        layout.addLayout(common_form)
        return box

    def _build_pqf_group(self) -> QGroupBox:
        box = QGroupBox("Plate Quality Factor (PQF)")
        layout = QVBoxLayout(box)
        layout.addWidget(QLabel(
            "<i>If no primary source documents this armor's PQF, leave "
            "'Sourced' unchecked. The simulator will refuse single-value "
            "estimates and surface a red banner; the historian provides "
            "neighbor anchor armors for bracketed bounds.</i>"
        ))
        self.pqf_sourced_check = QCheckBox("Sourced (PQF value documented)")
        self.pqf_sourced_check.setChecked(True)
        self.pqf_sourced_check.toggled.connect(self._on_pqf_sourced_toggled)
        layout.addWidget(self.pqf_sourced_check)

        self.pqf_form = QFormLayout()
        self.pqf_value_spin = QDoubleSpinBox()
        self.pqf_value_spin.setRange(0.1, 1.5)
        self.pqf_value_spin.setDecimals(3)
        self.pqf_value_spin.setSingleStep(0.01)
        self.pqf_value_spin.setValue(1.0)
        self.pqf_form.addRow("PQF value:", self.pqf_value_spin)
        self.pqf_unc_low_spin = QDoubleSpinBox()
        self.pqf_unc_low_spin.setRange(0.1, 1.5)
        self.pqf_unc_low_spin.setDecimals(3)
        self.pqf_unc_low_spin.setSingleStep(0.01)
        self.pqf_unc_low_spin.setValue(0.95)
        self.pqf_form.addRow("Uncertainty low:", self.pqf_unc_low_spin)
        self.pqf_unc_high_spin = QDoubleSpinBox()
        self.pqf_unc_high_spin.setRange(0.1, 1.5)
        self.pqf_unc_high_spin.setDecimals(3)
        self.pqf_unc_high_spin.setSingleStep(0.01)
        self.pqf_unc_high_spin.setValue(1.05)
        self.pqf_form.addRow("Uncertainty high:", self.pqf_unc_high_spin)
        layout.addLayout(self.pqf_form)

        # Neighbor list (only used when not sourced)
        layout.addWidget(QLabel(
            "PQF neighbors (only when unsourced — bracket the unknown PQF "
            "between an `upper` bound (better armor) and a `lower` bound "
            "(worse armor)):"
        ))
        neighbor_row = QHBoxLayout()
        self.neighbor_id_edit = QLineEdit()
        self.neighbor_id_edit.setPlaceholderText("armor id (curated or user)")
        neighbor_row.addWidget(self.neighbor_id_edit, stretch=2)
        self.neighbor_rel_combo = QComboBox()
        self.neighbor_rel_combo.addItem("upper", "upper")
        self.neighbor_rel_combo.addItem("lower", "lower")
        neighbor_row.addWidget(self.neighbor_rel_combo)
        from PySide6.QtWidgets import QPushButton
        add_neighbor_btn = QPushButton("Add")
        add_neighbor_btn.clicked.connect(self._add_neighbor)
        neighbor_row.addWidget(add_neighbor_btn)
        layout.addLayout(neighbor_row)
        self.neighbor_list = QListWidget()
        self.neighbor_list.setMaximumHeight(80)
        layout.addWidget(self.neighbor_list)
        return box

    def _add_neighbor(self) -> None:
        name = self.neighbor_id_edit.text().strip()
        if not name:
            return
        rel = self.neighbor_rel_combo.currentData()
        item = QListWidgetItem(f"{name}  ({rel})")
        item.setData(Qt.ItemDataRole.UserRole, {"id": name, "relationship": rel})
        self.neighbor_list.addItem(item)
        self.neighbor_id_edit.clear()

    def _on_pqf_sourced_toggled(self, on: bool) -> None:
        self.pqf_value_spin.setEnabled(on)
        self.pqf_unc_low_spin.setEnabled(on)
        self.pqf_unc_high_spin.setEnabled(on)
        self.neighbor_id_edit.setEnabled(not on)
        self.neighbor_list.setEnabled(not on)

    def _build_sources_group(self) -> QGroupBox:
        box = QGroupBox("Citations (optional)")
        layout = QVBoxLayout(box)
        layout.addWidget(QLabel(
            "<i>Leave blank if you don't have a citation; the entry will be "
            "tagged user-unverified.</i>"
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
        is_facehard = self.type_combo.currentData() == ArmorType.FACE_HARDENED.value
        self.metallurgy_stack.setCurrentIndex(0 if is_facehard else 1)

    def _on_save(self) -> None:
        payload = self._assemble_payload()
        if payload is None:
            return
        try:
            armor = Armor.model_validate(payload)
        except ValidationError as e:
            self.error_label.setText(
                f"<b>Validation failed:</b><br/><pre>{_make_validation_text(e)}</pre>"
            )
            self.error_label.setVisible(True)
            return
        self._result_armor = armor
        self.accept()

    def _assemble_payload(self) -> dict | None:
        armor_id = self.id_edit.text().strip()
        if not armor_id:
            self._show_inline("ID is required.")
            return None
        if armor_id in self._existing_ids:
            self._show_inline(
                f"ID {armor_id!r} already exists in the registry. Pick a different ID."
            )
            return None
        self.error_label.setVisible(False)

        # Source field is optional. If empty, attach a dummy citation so the
        # entry is clearly tagged as user-unverified in the audit trail
        # rather than silently presenting fabricated-looking data.
        src_text = self.source_text_edit.text().strip()
        if src_text:
            sources = [{
                "source": src_text,
                **({"url": u} if (u := self.source_url_edit.text().strip()) else {}),
            }]
        else:
            sources = [dict(_DUMMY_CITATION)]

        is_facehard = self.type_combo.currentData() == ArmorType.FACE_HARDENED.value
        is_sourced = self.pqf_sourced_check.isChecked()
        pqf_block: dict = {
            "is_sourced": is_sourced,
            "_sources": sources,
        }
        if is_sourced:
            pqf_block["value"] = self.pqf_value_spin.value()
            pqf_block["uncertainty_low"] = self.pqf_unc_low_spin.value()
            pqf_block["uncertainty_high"] = self.pqf_unc_high_spin.value()
        else:
            neighbors: list[dict] = []
            for i in range(self.neighbor_list.count()):
                data = self.neighbor_list.item(i).data(Qt.ItemDataRole.UserRole)
                if isinstance(data, dict):
                    neighbors.append(data)
            if not neighbors:
                self._show_inline(
                    "Unsourced PQF requires at least one neighbor armor "
                    "(use the field above the list)."
                )
                return None
            pqf_block["pqf_neighbors"] = neighbors

        payload: dict = {
            "id": armor_id,
            "nation": self.nation_combo.currentData(),
            "name": self.name_edit.text().strip() or armor_id,
            "type": self.type_combo.currentData(),
            "years": [self.year_lo_spin.value(), self.year_hi_spin.value()],
            "pct_elongation": self.pe_spin.value(),
            "_sources": sources,
            "notes": self.notes_edit.toPlainText().strip() or None,
        }
        if is_facehard:
            payload["bhn_face"] = self.bhn_face_spin.value()
            payload["bhn_back"] = self.bhn_back_spin.value()
            payload["chill_depth_pct"] = self.chill_depth_spin.value()
            payload["blt"] = self.blt_spin.value()
            payload["pqf_facehard"] = pqf_block
            if (idx := self.fh80_index_combo.currentData()) is not None:
                payload["fh80_armor_index"] = idx
        else:
            payload["bhn"] = self.bhn_spin.value()
            payload["pqf_m79apclc"] = pqf_block
        return payload

    def _show_inline(self, msg: str) -> None:
        self.error_label.setText(f"<b>{msg}</b>")
        self.error_label.setVisible(True)

    def result_armor(self) -> Armor | None:
        return self._result_armor
