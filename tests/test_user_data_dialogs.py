"""The Add Gun / Add Armor dialogs and the Manage User Entries dialog.

What is checked, in the order of the audit findings they close:

- nothing is saved that was not entered (no invented defaults);
- an existing entry cannot be replaced, and a failed save keeps the form;
- the FH80 pickers carry Okun's own names, a face-hardened armor needs a
  decision about its FH80 class, and an FH80 projectile class needs a body
  weight or an explicit "not known";
- a PQF marked "Sourced" needs a source;
- neighbor armors come from the existing ids, can be removed, and are never
  dropped without saying so;
- the statements the dialogs make about what each kernel reads are true of
  the kernels (last section).

The dialogs are driven through their real widgets, offscreen, and write only
below pytest's temporary directory.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
import yaml

# Force offscreen Qt platform BEFORE PySide6 is imported anywhere
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog

from alpheidae.calc.facehard import projectile_menu
from alpheidae.calc.facehard.armor_info import FH80ArmorIndex
from alpheidae.calc.facehard.projectile_data import get_projectile
from alpheidae.data.loader import load_all
from alpheidae.data.models import Armor, Gun
from alpheidae.data.packaging import user_data_root
from alpheidae.data.user_data_io import save_user_armor, save_user_gun
from alpheidae.gui import user_data_dialogs
from alpheidae.gui.manage_user_entries_dialog import ManageUserEntriesDialog
from alpheidae.gui.user_data_dialogs import AddArmorDialog, AddGunDialog

ACCEPTED = QDialog.DialogCode.Accepted
EXISTING_GUNS = {"US_16in_50_Mk7", "BR_14in_45_MkVII"}
EXISTING_ARMORS = {"US_STS_ClassB_WWII", "US_ClassA_WWII", "DE_KCnA_1934", "BR_KC_1922"}


@pytest.fixture(autouse=True)
def _isolated_user_data(tmp_path_factory, monkeypatch) -> Path:
    """No test in this module can reach the real per-user data directory.

    (Module-local copy; the same fixture belongs in tests/conftest.py so it
    covers the whole suite.)
    """
    base = tmp_path_factory.mktemp("appdata")
    monkeypatch.setenv("APPDATA", str(base))           # Windows
    monkeypatch.setenv("XDG_DATA_HOME", str(base))     # Linux
    if sys.platform == "darwin":
        monkeypatch.setenv("HOME", str(base))
    assert base in user_data_root().parents
    return base


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication(["test"])
    yield app


def _choose(combo, data) -> None:
    index = combo.findData(data)
    assert index >= 0, f"{data!r} is not offered"
    combo.setCurrentIndex(index)


def _errors(dialog) -> str:
    return "" if dialog.error_label.isHidden() else dialog.error_label.text()


def _yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _load_user_data(user_root: Path):
    """The registry the loader builds from `user_root` on top of an EMPTY
    curated data directory (so these tests do not depend on the shipped data)."""
    curated = user_root / "_empty_curated"
    (curated / "armors").mkdir(parents=True, exist_ok=True)
    (curated / "guns").mkdir(exist_ok=True)
    return load_all(curated, user_root=user_root)


# =============================================================================
# Add Gun
# =============================================================================


def _gun_dialog(tmp_path, *, persist: bool = True, existing=EXISTING_GUNS) -> AddGunDialog:
    return AddGunDialog(set(existing), user_root=tmp_path, persist=persist)


def _fill_minimal_gun(d: AddGunDialog, gun_id: str = "ZZ_8in_test") -> None:
    """Exactly the required fields, nothing else."""
    d.id_edit.setText(gun_id)
    _choose(d.nation_combo, "ZZ")
    d.caliber_in_spin.setValue(8.0)
    d.calibers_spin.setValue(50.0)
    d.shell_id_edit.setText("ZZ_shell")
    _choose(d.shell_type_combo, "SAPC")
    d.shell_w_lb_spin.setValue(256.0)


def test_gun_dialog_starts_with_nothing_filled_in(qapp, tmp_path) -> None:
    d = _gun_dialog(tmp_path)
    for spin in (
        d.caliber_in_spin, d.caliber_mm_spin, d.calibers_spin, d.year_spin,
        d.shell_w_lb_spin, d.shell_w_kg_spin, d.shell_body_w_spin,
        d.shell_mv_new_spin, d.shell_mv_avg_spin,
    ):
        assert spin.text() == "(not set)", spin
        assert user_data_dialogs._entered(spin) is None
    for combo in (d.nation_combo, d.shell_type_combo, d.shell_cap_combo,
                  d.shell_fh80_nation_combo, d.shell_fh80_proj_combo):
        assert combo.currentData() is None, combo.currentText()
    assert d.nation_combo.currentText() == "(choose…)"
    assert d.shell_type_combo.currentText() == "(choose…)"
    assert not d.shell_windscreen_check.isChecked()
    assert not d.shell_body_unknown_check.isChecked()
    assert d.id_edit.text() == d.name_edit.text() == d.shell_id_edit.text() == ""


def test_gun_dialog_empty_save_lists_every_required_field(qapp, tmp_path) -> None:
    d = _gun_dialog(tmp_path)
    d._on_save()
    assert d.result() != ACCEPTED
    assert d.result_gun() is None and d.saved_path() is None
    text = _errors(d)
    for expected in (
        "ID is required.", "Nation: choose one.", "Caliber is required",
        "Barrel length in calibers is required.", "Shell ID is required.",
        "Shell type: choose one.", "Total shell weight is required",
    ):
        assert expected in text, expected
    assert not list(tmp_path.rglob("*.yaml"))


def test_gun_dialog_saves_exactly_what_was_entered(qapp, tmp_path) -> None:
    """Only id and the required fields were given: the file must hold those
    and nothing else — no muzzle velocity, year, cap type or windscreen that
    nobody typed."""
    d = _gun_dialog(tmp_path)
    _fill_minimal_gun(d)
    d._on_save()
    assert _errors(d) == ""
    assert d.result() == ACCEPTED
    path = d.saved_path()
    assert path == tmp_path / "guns" / "ZZ_8in_test.yaml"
    assert _yaml(path) == {
        "id": "ZZ_8in_test",
        "nation": "ZZ",
        "name": "ZZ_8in_test",
        "caliber_mm": 203.2,
        "caliber_in": 8.0,
        "barrel_calibers": 50.0,
        "shells": [{
            "id": "ZZ_shell",
            "type": "SAPC",
            "weight_lb": 256.0,
            "weight_kg": 116.12,
            "_sources": [{"source": "User-defined entry — no source provided (unverified)"}],
        }],
        "_sources": [{"source": "User-defined entry — no source provided (unverified)"}],
    }
    # and it loads back as the same gun, without warnings
    registry = _load_user_data(tmp_path)
    assert registry.guns["ZZ_8in_test"] == d.result_gun()
    assert registry.user_data_warnings == ()


def test_gun_dialog_writes_optional_fields_only_when_entered(qapp, tmp_path) -> None:
    d = _gun_dialog(tmp_path)
    _fill_minimal_gun(d)
    d.name_edit.setText('8"/50 Test')
    d.year_spin.setValue(1925)
    d.ships_edit.setText("County, York , ,Norfolk")
    d.shell_mv_new_spin.setValue(2805.0)
    _choose(d.shell_cap_combo, "hard")
    d.shell_windscreen_check.setChecked(True)
    d.shell_body_w_spin.setValue(200.0)
    d.source_text_edit.setText("Campbell, Naval Weapons of WWII, p. 31")
    d.source_url_edit.setText("http://example.invalid/8-50")
    d.notes_edit.setPlainText("  typed note  ")
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    saved = _yaml(d.saved_path())
    citation = [{"source": "Campbell, Naval Weapons of WWII, p. 31", "url": "http://example.invalid/8-50"}]
    assert saved["name"] == '8"/50 Test'
    assert saved["year_introduced"] == 1925
    assert saved["ships"] == ["County", "York", "Norfolk"]
    assert saved["notes"] == "typed note"
    assert saved["_sources"] == citation
    shell = saved["shells"][0]
    assert shell["new_gun_mv_fps"] == 2805.0
    assert "avg_gun_mv_fps" not in shell           # still not set
    assert shell["cap_type"] == "hard"
    assert shell["windscreen"] is True
    assert shell["body_weight_lb"] == 200.0
    assert shell["_sources"] == citation
    assert "fh80_nation_index" not in shell and "fh80_projectile_index" not in shell


def test_gun_dialog_unit_pairs_convert_with_the_exact_factors(qapp, tmp_path) -> None:
    d = _gun_dialog(tmp_path)
    d.caliber_in_spin.setValue(16.0)
    assert d.caliber_mm_spin.value() == 406.4
    d.caliber_mm_spin.setValue(380.0)
    assert d.caliber_in_spin.value() == pytest.approx(380.0 / 25.4, abs=0.0005)
    assert d.caliber_mm_spin.value() == 380.0          # not rewritten by the round trip
    d.shell_w_kg_spin.setValue(800.0)
    assert d.shell_w_lb_spin.value() == pytest.approx(800.0 * 2.2046226218, abs=0.005)
    assert d.shell_w_kg_spin.value() == 800.0
    d.shell_w_lb_spin.setValue(2700.0)
    assert d.shell_w_kg_spin.value() == pytest.approx(2700.0 * 0.45359237, abs=0.005)


@pytest.mark.parametrize(
    ("new_id", "expected"),
    [
        ("US_16in_50_Mk7", "already used by another gun"),
        ("us_16in_50_mk7", "differs only in upper/lower case from the existing gun ID 'US_16in_50_Mk7'"),
        ("US 16in 50 Mk7", "too close to the existing gun ID 'US_16in_50_Mk7'"),
        ("us/16in/50/mk7", "too close to the existing gun ID 'US_16in_50_Mk7'"),
    ],
)
def test_gun_dialog_refuses_an_id_that_collides_with_the_registry(
    qapp, tmp_path, new_id, expected,
) -> None:
    d = _gun_dialog(tmp_path)
    _fill_minimal_gun(d, new_id)
    d._on_save()
    assert d.result() != ACCEPTED
    assert expected in _errors(d)
    assert d.result_gun() is None
    assert not list(tmp_path.rglob("*.yaml"))


def test_second_gun_cannot_take_the_place_of_the_first(qapp, tmp_path) -> None:
    """The audit's repro: `UK 8in Mk8`, then `UK_8in_Mk8`, then `uk_8in_mk8`
    used to leave one file holding the third gun."""
    first = _gun_dialog(tmp_path)
    _fill_minimal_gun(first, "UK 8in Mk8")
    first._on_save()
    assert first.result() == ACCEPTED
    stored = first.saved_path().read_bytes()

    for colliding in ("UK_8in_Mk8", "uk_8in_mk8", "UK 8IN MK8", "uk 8in mk8"):
        # as after a reload: the registry now knows the first gun
        d = _gun_dialog(tmp_path, existing=EXISTING_GUNS | {"UK 8in Mk8"})
        _fill_minimal_gun(d, colliding)
        d.shell_w_lb_spin.setValue(333.0)
        d._on_save()
        assert d.result() != ACCEPTED, colliding
        assert "UK 8in Mk8" in _errors(d), colliding
        # ... and even if the registry had not been reloaded, the file is found
        d = _gun_dialog(tmp_path, existing=EXISTING_GUNS)
        _fill_minimal_gun(d, colliding)
        d._on_save()
        assert d.result() != ACCEPTED, colliding
        assert "UK_8in_Mk8.yaml" in _errors(d), colliding

    assert [p.name for p in (tmp_path / "guns").iterdir()] == ["UK_8in_Mk8.yaml"]
    assert first.saved_path().read_bytes() == stored


@pytest.mark.parametrize("bad_id", ["日本海軍", "CON", "aux.v2", ".hidden", "é", "x" * 300])
def test_gun_dialog_refuses_an_id_that_cannot_name_a_file(qapp, tmp_path, bad_id) -> None:
    """These used to pass the dialog, close it, and fail in the save —
    taking everything typed with them."""
    d = _gun_dialog(tmp_path, persist=False)
    _fill_minimal_gun(d, bad_id)
    d.notes_edit.setPlainText("long notes the user typed")
    d._on_save()
    assert d.result() != ACCEPTED
    assert _errors(d) != ""
    assert d.result_gun() is None
    assert d.notes_edit.toPlainText() == "long notes the user typed"
    assert d.shell_w_lb_spin.value() == 256.0


def test_gun_dialog_without_persist_validates_but_does_not_write(qapp, tmp_path) -> None:
    """The default: the caller saves result_gun() after exec()."""
    d = _gun_dialog(tmp_path, persist=False)
    _fill_minimal_gun(d)
    d._on_save()
    assert d.result() == ACCEPTED
    assert d.saved_path() is None
    assert not list(tmp_path.rglob("*.yaml"))
    gun = d.result_gun()
    assert isinstance(gun, Gun) and gun.id == "ZZ_8in_test"
    # what the caller then does
    assert save_user_gun(gun, root=tmp_path) == tmp_path / "guns" / "ZZ_8in_test.yaml"


def test_caller_saving_again_after_a_persisting_dialog_changes_nothing(qapp, tmp_path) -> None:
    """main_window calls save_user_gun(dialog.result_gun()) after the dialog
    closes. With persist=True the dialog has already written that very entry;
    the second call must return the same path and leave the file alone."""
    d = _gun_dialog(tmp_path, persist=True)
    _fill_minimal_gun(d)
    d._on_save()
    path = d.saved_path()
    stamp, content = path.stat().st_mtime_ns, path.read_bytes()
    assert save_user_gun(d.result_gun(), root=tmp_path) == path
    assert (path.stat().st_mtime_ns, path.read_bytes()) == (stamp, content)


def test_gun_dialog_keeps_the_form_when_the_save_fails(qapp, tmp_path, monkeypatch) -> None:
    d = _gun_dialog(tmp_path, persist=True)
    _fill_minimal_gun(d)
    d.notes_edit.setPlainText("typed note")

    def disk_full(gun, root=None, **kwargs):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(user_data_dialogs, "save_user_gun", disk_full)
    d._on_save()
    assert d.result() != ACCEPTED
    assert "could not be saved" in _errors(d) and "No space left on device" in _errors(d)
    assert "Nothing you typed is lost" in _errors(d)
    assert d.result_gun() is None and d.saved_path() is None
    assert d.id_edit.text() == "ZZ_8in_test" and d.notes_edit.toPlainText() == "typed note"
    assert d.caliber_in_spin.value() == 8.0

    monkeypatch.setattr(user_data_dialogs, "save_user_gun", save_user_gun)
    d._on_save()                     # the same dialog, once the cause is gone
    assert d.result() == ACCEPTED and _errors(d) == ""
    assert d.saved_path().is_file()


def test_gun_dialog_reports_an_unusable_user_folder_inline(qapp, tmp_path) -> None:
    (tmp_path / "guns").write_text("not a folder", encoding="utf-8")
    d = _gun_dialog(tmp_path, persist=True)
    _fill_minimal_gun(d)
    d._on_save()
    assert d.result() != ACCEPTED
    assert "is a file, not a folder; nothing can be saved there" in _errors(d)
    assert str(tmp_path / "guns") in _errors(d)
    assert d.id_edit.text() == "ZZ_8in_test"
    assert (tmp_path / "guns").read_text(encoding="utf-8") == "not a folder"


def test_save_errors_are_worded_with_the_cause_and_the_path() -> None:
    describe = user_data_dialogs._describe_save_error
    assert describe(PermissionError(13, "Permission denied", "C:/x/guns/a.yaml")) == (
        "Permission denied (C:/x/guns/a.yaml)")
    assert describe(OSError(28, "No space left on device")) == "No space left on device"
    assert describe(OSError("plain message")) == "plain message"
    assert describe(yaml.YAMLError("cannot represent")) == "cannot represent"


# ----- FH80 projectile class and body weight ---------------------------------------


def test_fh80_nation_picker_uses_okuns_nation_names(qapp, tmp_path) -> None:
    d = _gun_dialog(tmp_path)
    combo = d.shell_fh80_nation_combo
    assert combo.itemData(0) is None and "FACEHARD will refuse this shell" in combo.itemText(0)
    assert [combo.itemText(i) for i in range(1, combo.count())] == [
        "1. UNITED STATES", "2. GREAT BRITAIN", "3. GERMANY", "4. FRANCE",
        "5. ITALY", "6. JAPAN", "7. AUSTRO-HUNGARY", "8. RUSSIA",
    ]
    assert [combo.itemData(i) for i in range(1, combo.count())] == list(range(1, 9))


@pytest.mark.parametrize("nation", range(1, 9))
def test_fh80_projectile_picker_shows_okuns_menu_text(qapp, tmp_path, nation) -> None:
    d = _gun_dialog(tmp_path)
    _choose(d.shell_fh80_nation_combo, nation)
    combo = d.shell_fh80_proj_combo
    assert combo.itemData(0) is None and combo.itemText(0) == "(choose…)"
    offered = [(combo.itemData(i), combo.itemText(i)) for i in range(1, combo.count())]
    assert offered == [
        (index, f"{index}. {label}") for index, label in projectile_menu.menu_entries(nation)
    ]
    assert len(offered) == projectile_menu.PROJECTILE_COUNTS[nation]
    # no bare "#N" labels left
    assert not [text for _, text in offered if text.startswith("#")]


def test_fh80_projectile_menu_text_is_the_bas_text(qapp, tmp_path) -> None:
    """Spot checks against the PRINT strings of FH80SBM1.BAS / FH80SBM2.BAS."""
    d = _gun_dialog(tmp_path)
    _choose(d.shell_fh80_nation_combo, 2)
    combo = d.shell_fh80_proj_combo
    assert combo.itemText(combo.findData(15)) == (
        "15. 16-in Mark 1B (NELSON Class) APC (2048 lb & 2.25% Shellite filler) (1925-45)"
    )
    _choose(combo, 16)
    note = d.fh80_note_label.text()
    assert "FH80SBM1.BAS:681-698 (SUB BRITAINPROJ)" in note
    assert "14-in Mark 1B/8B (KING GEORGE V Cl.)" in note
    _choose(d.shell_fh80_nation_combo, 1)
    assert combo.currentData() is None                 # a new nation clears the class
    assert combo.itemText(combo.findData(18)) == "18. 6-in Mk 35-1-8 and 16-in Mk 8-1-5 (to 1944) APC"


def test_fh80_nation_without_a_class_is_refused(qapp, tmp_path) -> None:
    d = _gun_dialog(tmp_path)
    _fill_minimal_gun(d)
    _choose(d.shell_fh80_nation_combo, 2)
    d._on_save()
    assert d.result() != ACCEPTED
    assert "FH80 projectile class: choose the class from Okun's menu" in _errors(d)


def test_fh80_class_needs_a_body_weight_or_an_explicit_unknown(qapp, tmp_path) -> None:
    d = _gun_dialog(tmp_path)
    _fill_minimal_gun(d)                       # total weight 256 lb
    _choose(d.shell_fh80_nation_combo, 2)
    _choose(d.shell_fh80_proj_combo, 12)

    d._on_save()                               # WB not set, not declared unknown
    assert d.result() != ACCEPTED
    assert "Body weight (WB): an FH80 projectile class is chosen" in _errors(d)
    assert "gives no post-impact results" in _errors(d)

    for outside in (127.99, 256.01, 300.0, 1.0):     # FH80SBM2.BAS:359-366
        d.shell_body_w_spin.setValue(outside)
        d._on_save()
        assert d.result() != ACCEPTED, outside
        assert "outside FACEHARD's limits for a 256 lb projectile" in _errors(d), outside
        assert "FH80SBM2.BAS:359-366" in _errors(d)

    d.shell_body_w_spin.setValue(128.0)        # exactly half: allowed
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    shell = _yaml(d.saved_path())["shells"][0]
    assert (shell["fh80_nation_index"], shell["fh80_projectile_index"]) == (2, 12)
    assert shell["body_weight_lb"] == 128.0


def test_body_weight_may_equal_the_total_weight(qapp, tmp_path) -> None:
    d = _gun_dialog(tmp_path)
    _fill_minimal_gun(d)
    d.shell_body_w_spin.setValue(256.0)
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    assert _yaml(d.saved_path())["shells"][0]["body_weight_lb"] == 256.0


def test_fh80_class_with_body_weight_explicitly_unknown(qapp, tmp_path) -> None:
    d = _gun_dialog(tmp_path)
    _fill_minimal_gun(d)
    _choose(d.shell_fh80_nation_combo, 2)
    _choose(d.shell_fh80_proj_combo, 12)
    d.shell_body_w_spin.setValue(5.0)          # a stray value, then declared unknown
    d.shell_body_unknown_check.setChecked(True)
    assert not d.shell_body_w_spin.isEnabled()
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    shell = _yaml(d.saved_path())["shells"][0]
    assert "body_weight_lb" not in shell
    assert (shell["fh80_nation_index"], shell["fh80_projectile_index"]) == (2, 12)


def test_body_weight_rule_applies_without_a_class_too(qapp, tmp_path) -> None:
    d = _gun_dialog(tmp_path)
    _fill_minimal_gun(d)
    d.shell_body_w_spin.setValue(100.0)        # below half of 256 lb
    d._on_save()
    assert d.result() != ACCEPTED
    assert "outside FACEHARD's limits" in _errors(d)


def test_fh80_note_states_what_a_missing_body_weight_costs(qapp, tmp_path) -> None:
    d = _gun_dialog(tmp_path)
    assert "No FH80 class: FACEHARD will refuse this shell" in d.fh80_note_label.text()

    # U.S. 4 is soft-capped, U.S. 20 hard-capped (APCAP of SUB ALLPROJDATA)
    assert abs(get_projectile(1, 4).apcap) == 1
    assert abs(get_projectile(1, 20).apcap) != 1
    _choose(d.shell_fh80_nation_combo, 1)
    assert "Choose the projectile class" in d.fh80_note_label.text()
    _choose(d.shell_fh80_proj_combo, 4)
    note = d.fh80_note_label.text()
    assert "soft AP cap or a hood: without a body weight FACEHARD refuses the shell" in note
    assert "FH80SBM2.BAS:359-366" in note
    _choose(d.shell_fh80_proj_combo, 20)
    note = d.fh80_note_label.text()
    assert "gives no post-impact results" in note
    assert "refuses projectile classes with a soft AP cap or a hood" in note
    # an entry Okun marks (*) says so
    _choose(d.shell_fh80_proj_combo, 1)
    assert projectile_menu.is_estimated(1, 1)
    assert "estimated by Okun from limited data" in d.fh80_note_label.text()


def test_gun_dialog_says_which_fields_the_calculations_read(qapp, tmp_path) -> None:
    note = user_data_dialogs._GUN_KERNEL_NOTE
    for phrase in (
        "Caliber", "Total weight", "FH80 projectile class", "Body weight WB",
        "Krupp All-Purpose", "KD-table range estimate",
        "Descriptive only, read by no calculation: barrel length, year, ships, "
        "shell type, cap type, windscreen.",
    ):
        assert phrase in note, phrase
    d = _gun_dialog(tmp_path)
    from PySide6.QtWidgets import QLabel
    assert any(label.text() == note for label in d.findChildren(QLabel))


# =============================================================================
# Add Armor
# =============================================================================


def _armor_dialog(tmp_path, *, persist: bool = True, existing=EXISTING_ARMORS) -> AddArmorDialog:
    return AddArmorDialog(set(existing), user_root=tmp_path, persist=persist)


def _fill_identity(d: AddArmorDialog, armor_id: str, armor_type: str) -> None:
    d.id_edit.setText(armor_id)
    _choose(d.nation_combo, "ZZ")
    _choose(d.type_combo, armor_type)
    d.year_lo_spin.setValue(1925)
    d.year_hi_spin.setValue(1945)
    d.pe_spin.setValue(0.2)


def _fill_sourced_homogeneous(d: AddArmorDialog, armor_id: str = "ZZ_homog") -> None:
    _fill_identity(d, armor_id, "homogeneous")
    d.bhn_spin.setValue(250.0)
    d.pqf_sourced_check.setChecked(True)
    d.pqf_value_spin.setValue(0.95)
    d.source_text_edit.setText("Test source, p. 1")


def _add_neighbor(d: AddArmorDialog, armor_id: str, relationship: str = "upper") -> None:
    d.neighbor_combo.setEditText(armor_id)
    _choose(d.neighbor_rel_combo, relationship)
    d._add_neighbor()


def test_armor_dialog_starts_with_nothing_filled_in(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    for spin in (
        d.year_lo_spin, d.year_hi_spin, d.bhn_face_spin, d.bhn_back_spin,
        d.chill_depth_spin, d.blt_spin, d.bhn_spin, d.pe_spin,
        d.pqf_value_spin, d.pqf_unc_low_spin, d.pqf_unc_high_spin,
    ):
        assert spin.text() == "(not set)", spin
    assert d.nation_combo.currentData() is None
    assert d.type_combo.currentData() is None
    assert d.fh80_index_combo.currentData() is None
    assert d.metallurgy_stack.currentIndex() == AddArmorDialog._PAGE_NO_TYPE
    # "Sourced" is a claim; it is not made for the user
    assert not d.pqf_sourced_check.isChecked()
    # the dependent widgets agree with that from the start
    assert not d.pqf_value_spin.isEnabled()
    assert d.neighbor_combo.isEnabled() and d.neighbor_add_button.isEnabled()
    assert d.neighbor_combo.currentText() == "" and d.neighbor_list.count() == 0


def test_armor_dialog_empty_save_lists_every_required_field(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    d._on_save()
    assert d.result() != ACCEPTED and d.result_armor() is None
    for expected in (
        "ID is required.", "Nation: choose one.", "Type: choose one.",
        "Years: enter the first and the last year.", "Percent elongation is required",
    ):
        assert expected in _errors(d), expected


def test_homogeneous_armor_saves_exactly_what_was_entered(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    _fill_sourced_homogeneous(d)
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    assert _yaml(d.saved_path()) == {
        "id": "ZZ_homog",
        "nation": "ZZ",
        "name": "ZZ_homog",
        "type": "homogeneous",
        "years": [1925, 1945],
        "bhn": 250.0,
        "pct_elongation": 0.2,
        "pqf_m79apclc": {
            "is_sourced": True,
            "value": 0.95,
            "_sources": [{"source": "Test source, p. 1"}],
        },
        "_sources": [{"source": "Test source, p. 1"}],
    }
    registry = _load_user_data(tmp_path)
    assert registry.armors["ZZ_homog"] == d.result_armor()
    assert registry.user_data_warnings == ()


def test_armor_years_and_uncertainty_are_checked(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    _fill_sourced_homogeneous(d)
    d.year_lo_spin.setValue(1946)
    d.pqf_unc_low_spin.setValue(0.97)          # above the value 0.95
    d.pqf_unc_high_spin.setValue(0.90)         # below it
    d._on_save()
    assert d.result() != ACCEPTED
    assert "Years: the first year is after the last year." in _errors(d)
    assert "PQF uncertainty low is above the PQF value." in _errors(d)
    assert "PQF uncertainty high is below the PQF value." in _errors(d)

    d.year_lo_spin.setValue(1925)
    d.pqf_unc_low_spin.setValue(0.90)
    d.pqf_unc_high_spin.setValue(1.0)
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    block = _yaml(d.saved_path())["pqf_m79apclc"]
    assert (block["uncertainty_low"], block["uncertainty_high"]) == (0.9, 1.0)


@pytest.mark.parametrize(
    ("new_id", "expected"),
    [
        ("US_ClassA_WWII", "already used by another armor"),
        ("us_classa_wwii", "differs only in upper/lower case"),
        ("US ClassA WWII", "too close to the existing armor ID 'US_ClassA_WWII'"),
        ("日本", "has no letter A-Z or digit"),
    ],
)
def test_armor_dialog_refuses_a_colliding_or_unusable_id(qapp, tmp_path, new_id, expected) -> None:
    d = _armor_dialog(tmp_path)
    _fill_sourced_homogeneous(d, new_id)
    d._on_save()
    assert d.result() != ACCEPTED
    assert expected in _errors(d)
    assert not list(tmp_path.rglob("*.yaml"))


def test_armor_dialog_keeps_the_form_when_the_save_fails(qapp, tmp_path, monkeypatch) -> None:
    d = _armor_dialog(tmp_path, persist=True)
    _fill_sourced_homogeneous(d)

    def denied(armor, root=None, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(user_data_dialogs, "save_user_armor", denied)
    d._on_save()
    assert d.result() != ACCEPTED
    assert "could not be saved" in _errors(d) and "Permission denied" in _errors(d)
    assert d.id_edit.text() == "ZZ_homog" and d.pqf_value_spin.value() == 0.95


def test_armor_dialog_without_persist_does_not_write(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path, persist=False)
    _fill_sourced_homogeneous(d)
    d._on_save()
    assert d.result() == ACCEPTED and d.saved_path() is None
    assert not list(tmp_path.rglob("*.yaml"))
    armor = d.result_armor()
    assert isinstance(armor, Armor)
    assert save_user_armor(armor, root=tmp_path).name == "ZZ_homog.yaml"


# ----- finding 9: a sourced PQF needs a source ----------------------------------------


def test_sourced_pqf_without_a_citation_is_refused(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    _fill_sourced_homogeneous(d)
    d.source_text_edit.setText("   ")
    d._on_save()
    assert d.result() != ACCEPTED
    assert "A PQF marked 'Sourced' needs its source" in _errors(d)
    assert not list(tmp_path.rglob("*.yaml"))

    d.source_text_edit.setText("Okun, metalprpsept2009.php")
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    armor = d.result_armor()
    assert [c.source for c in armor.pqf_m79apclc.sources] == ["Okun, metalprpsept2009.php"]
    assert "no source provided" not in d.saved_path().read_text(encoding="utf-8")


def test_sourced_pqf_needs_its_value(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    _fill_sourced_homogeneous(d)
    d.pqf_value_spin.setValue(0.0)             # back to "(not set)"
    d._on_save()
    assert d.result() != ACCEPTED
    assert "PQF value is required when the PQF is marked Sourced." in _errors(d)


def test_unsourced_armor_may_have_no_citation_and_is_tagged(qapp, tmp_path) -> None:
    """Without a source the entry says so in so many words; it does not
    pretend to a citation."""
    d = _armor_dialog(tmp_path)
    _fill_identity(d, "ZZ_unsourced", "homogeneous")
    d.bhn_spin.setValue(250.0)
    _add_neighbor(d, "US_STS_ClassB_WWII")
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    armor = d.result_armor()
    assert [c.source for c in armor.sources] == [
        "User-defined entry — no source provided (unverified)"
    ]
    assert armor.pqf_m79apclc.is_sourced is False
    assert armor.pqf_m79apclc.value is None


# ----- finding 22: neighbor armors --------------------------------------------------


def test_neighbors_are_chosen_from_the_existing_armor_ids(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    offered = [d.neighbor_combo.itemText(i) for i in range(d.neighbor_combo.count())]
    assert offered == sorted(EXISTING_ARMORS)

    _add_neighbor(d, "US_STS_classB_WWII")     # wrong case: not an existing id
    assert d.neighbor_list.count() == 0
    assert "Neighbor 'US_STS_classB_WWII' is not an existing armor ID." in _errors(d)
    assert "Did you mean 'US_STS_ClassB_WWII'?" in _errors(d)

    _add_neighbor(d, "No_Such_Armor")
    assert d.neighbor_list.count() == 0
    assert "Neighbor 'No_Such_Armor' is not an existing armor ID." in _errors(d)
    assert "Did you mean" not in _errors(d)

    _add_neighbor(d, "US_STS_ClassB_WWII", "upper")
    assert d.neighbor_list.count() == 1 and _errors(d) == ""
    assert d.neighbor_combo.currentText() == ""          # ready for the next one

    _add_neighbor(d, "US_STS_ClassB_WWII", "lower")      # the same armor twice
    assert d.neighbor_list.count() == 1
    assert "already listed (as upper)" in _errors(d)


def test_neighbors_can_be_removed(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    _add_neighbor(d, "US_STS_ClassB_WWII", "upper")
    _add_neighbor(d, "DE_KCnA_1934", "lower")
    assert d._neighbors() == [
        {"id": "US_STS_ClassB_WWII", "relationship": "upper"},
        {"id": "DE_KCnA_1934", "relationship": "lower"},
    ]
    d._remove_selected_neighbor()              # nothing selected: nothing happens
    assert d.neighbor_list.count() == 2
    d.neighbor_list.setCurrentRow(0)
    d.neighbor_remove_button.click()
    assert d._neighbors() == [{"id": "DE_KCnA_1934", "relationship": "lower"}]


def test_unsourced_pqf_saves_its_neighbors(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    _fill_identity(d, "ZZ_unsourced", "homogeneous")
    d.bhn_spin.setValue(250.0)
    d._on_save()
    assert d.result() != ACCEPTED
    assert "An unsourced PQF needs at least one neighbor armor" in _errors(d)

    _add_neighbor(d, "US_STS_ClassB_WWII", "upper")
    _add_neighbor(d, "BR_KC_1922", "lower")
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    block = _yaml(d.saved_path())["pqf_m79apclc"]
    assert block["is_sourced"] is False
    assert block["pqf_neighbors"] == [
        {"id": "US_STS_ClassB_WWII", "relationship": "upper"},
        {"id": "BR_KC_1922", "relationship": "lower"},
    ]
    assert "value" not in block and "uncertainty_low" not in block


def test_neighbors_are_not_dropped_when_sourced_is_ticked(qapp, tmp_path) -> None:
    """They used to vanish on save. Now the save is refused until the user
    removes them or unticks 'Sourced' — and they can still be removed."""
    d = _armor_dialog(tmp_path)
    _fill_identity(d, "ZZ_changed_mind", "homogeneous")
    d.bhn_spin.setValue(250.0)
    _add_neighbor(d, "US_STS_ClassB_WWII")
    d.pqf_sourced_check.setChecked(True)
    d.pqf_value_spin.setValue(1.0)
    d.source_text_edit.setText("a source")
    # with 'Sourced' ticked the add row is off, the list and Remove stay on
    assert not d.neighbor_combo.isEnabled() and not d.neighbor_add_button.isEnabled()
    assert d.neighbor_list.isEnabled() and d.neighbor_remove_button.isEnabled()

    d._on_save()
    assert d.result() != ACCEPTED
    assert "Neighbor armors are listed" in _errors(d)
    assert "they are not dropped for you" in _errors(d)
    assert d.neighbor_list.count() == 1

    d.neighbor_list.setCurrentRow(0)
    d.neighbor_remove_button.click()
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    assert "pqf_neighbors" not in _yaml(d.saved_path())["pqf_m79apclc"]


def test_a_neighbor_typed_but_not_added_blocks_the_save(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    _fill_identity(d, "ZZ_pending", "homogeneous")
    d.bhn_spin.setValue(250.0)
    _add_neighbor(d, "US_STS_ClassB_WWII")
    d.neighbor_id_edit.setText("DE_KCnA_1934")           # typed, Add not clicked
    d._on_save()
    assert d.result() != ACCEPTED
    assert "Neighbor 'DE_KCnA_1934' is typed in but was not added" in _errors(d)
    d.neighbor_id_edit.clear()
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)


# ----- finding 12: face-hardened armor and the FH80 armor class -------------------------


def test_fh80_armor_picker_is_labelled_with_the_class_names(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    combo = d.fh80_index_combo
    assert combo.itemText(0) == "(choose…)" and combo.itemData(0) is None
    assert "FACEHARD will refuse this armor" in combo.itemText(1)
    labelled = [(combo.itemData(i), combo.itemText(i)) for i in range(2, combo.count())]
    assert labelled == [(int(i), f"#{int(i)} — {i.name}") for i in FH80ArmorIndex]
    assert len(labelled) == 25
    assert (13, "#13 — BR_1922_KC") in labelled and (20, "#20 — WWII_CLA") in labelled


def _fill_face_hardened(d: AddArmorDialog, armor_id: str = "ZZ_fh") -> None:
    _fill_identity(d, armor_id, "face_hardened")
    d.bhn_face_spin.setValue(600.0)
    d.bhn_back_spin.setValue(225.0)
    d.pqf_sourced_check.setChecked(True)
    d.pqf_value_spin.setValue(0.9)
    d.source_text_edit.setText("a source")


def test_face_hardened_armor_needs_a_decision_about_its_fh80_class(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    _fill_face_hardened(d)
    assert d.metallurgy_stack.currentIndex() == AddArmorDialog._PAGE_FACE_HARDENED
    d._on_save()
    assert d.result() != ACCEPTED
    assert "FH80 armor class: choose which of Okun's 25 classes this armor is" in _errors(d)
    assert "FACEHARD will then refuse this armor" in _errors(d)

    _choose(d.fh80_index_combo, 13)
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    saved = _yaml(d.saved_path())
    assert saved["fh80_armor_index"] == 13
    assert saved["bhn_face"] == 600.0 and saved["bhn_back"] == 225.0
    assert "chill_depth_pct" not in saved and "blt" not in saved      # never entered
    assert saved["pqf_facehard"]["value"] == 0.9


def test_face_hardened_armor_may_be_none_of_okuns_classes_explicitly(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    _fill_face_hardened(d, "ZZ_fh_no_class")
    d.chill_depth_spin.setValue(0.35)
    d.blt_spin.setValue(0.65)
    d.fh80_index_combo.setCurrentIndex(1)      # "None of Okun's 25 classes"
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    saved = _yaml(d.saved_path())
    assert "fh80_armor_index" not in saved
    assert (saved["chill_depth_pct"], saved["blt"]) == (0.35, 0.65)
    assert d.result_armor().fh80_armor_index is None


def test_face_hardened_armor_needs_both_bhn_values(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    _fill_face_hardened(d)
    _choose(d.fh80_index_combo, 13)
    d.bhn_back_spin.setValue(0.0)
    d._on_save()
    assert d.result() != ACCEPTED
    assert "BHN (face) and BHN (back) are required" in _errors(d)


def test_armor_kernel_note_follows_the_type(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    assert "Choose the armor type" in d.kernel_note_label.text()

    _choose(d.type_combo, "face_hardened")
    note = d.kernel_note_label.text()
    assert "FACEHARD reads the <b>FH80 armor class</b> and nothing else" in note
    assert "does <b>not</b> read the BHN values, chill depth, back-layer thickness, " \
           "percent elongation, the PQF value or its uncertainty" in note
    assert "Without a class FACEHARD refuses the armor" in note

    _choose(d.type_combo, "homogeneous")
    note = d.kernel_note_label.text()
    assert "M79APCLC reads the <b>PQF value</b>" in note and "<b>percent elongation</b>" in note
    assert "No kernel reads the BHN" in note
    assert d.metallurgy_stack.currentIndex() == AddArmorDialog._PAGE_SINGLE_BHN

    _choose(d.type_combo, "wrought_iron")
    note = d.kernel_note_label.text()
    assert "No kernel models wrought iron" in note
    assert "their figure for steel" in note


def test_wrought_iron_needs_no_pqf_and_no_bhn(qapp, tmp_path) -> None:
    """No kernel models wrought iron, so nothing is demanded that would only
    be made up: no PQF block, no neighbors, no BHN."""
    d = _armor_dialog(tmp_path)
    _fill_identity(d, "ZZ_wrought_iron", "wrought_iron")
    assert d.bhn_label.text() == "BHN:"
    assert not d.pqf_record_check.isHidden() and not d.pqf_record_check.isChecked()
    assert not d.pqf_sourced_check.isEnabled() and not d.neighbor_combo.isEnabled()
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    saved = _yaml(d.saved_path())
    assert set(saved) == {"id", "nation", "name", "type", "years", "pct_elongation", "_sources"}
    assert d.result_armor().pqf_m79apclc is None and d.result_armor().pqf_facehard is None


def test_wrought_iron_with_a_recorded_pqf(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    _fill_identity(d, "ZZ_wi_pqf", "wrought_iron")
    d.pqf_record_check.setChecked(True)
    assert d.pqf_sourced_check.isEnabled() and d.neighbor_combo.isEnabled()
    d._on_save()                               # recorded, unsourced, no neighbor
    assert d.result() != ACCEPTED
    assert "An unsourced PQF needs at least one neighbor armor" in _errors(d)
    _add_neighbor(d, "US_STS_ClassB_WWII")
    d.pqf_record_check.setChecked(False)       # neighbors listed, PQF no longer recorded
    d._on_save()
    assert d.result() != ACCEPTED
    assert "'Record a PQF for this armor' is not ticked" in _errors(d)
    d.pqf_record_check.setChecked(True)
    d._on_save()
    assert d.result() == ACCEPTED, _errors(d)
    assert _yaml(d.saved_path())["pqf_m79apclc"]["pqf_neighbors"] == [
        {"id": "US_STS_ClassB_WWII", "relationship": "upper"}
    ]


def test_pqf_record_box_is_only_offered_for_wrought_iron(qapp, tmp_path) -> None:
    d = _armor_dialog(tmp_path)
    for armor_type in ("face_hardened", "homogeneous"):
        _choose(d.type_combo, armor_type)
        assert d.pqf_record_check.isHidden()
        assert d._pqf_is_recorded()
        assert d.pqf_sourced_check.isEnabled()


# =============================================================================
# Manage User Entries
# =============================================================================


def test_manage_dialog_lists_the_load_warnings(qapp, tmp_path, monkeypatch) -> None:
    import alpheidae.gui.manage_user_entries_dialog as md

    monkeypatch.setattr(md, "user_data_root", lambda: tmp_path)
    (tmp_path / "guns").mkdir()
    (tmp_path / "guns" / "my_gun.yaml").write_text("id: my_gun\nbarrel_calibres: 50\n", encoding="utf-8")

    warnings = (
        "user gun my_gun.yaml: barrel_calibres: Extra inputs are not permitted",
        "user gun my_gun.yaml: nation: Field required",
    )
    d = ManageUserEntriesDialog(load_warnings=warnings)
    assert d._guns_list.count() == 1           # the file is listed although it did not load
    assert not d._warnings_box.isHidden()
    shown = d._warnings_box.toPlainText()
    assert all(w in shown for w in warnings)
    assert d._warnings_box.isReadOnly()

    quiet = ManageUserEntriesDialog()
    assert quiet._warnings_box.isHidden() and quiet._warnings_box.toPlainText() == ""


# =============================================================================
# The dialogs' statements about the kernels are true of the kernels
# =============================================================================
#
# If one of these fails, a kernel has started (or stopped) reading a field and
# the notes in user_data_dialogs.py (_GUN_KERNEL_NOTE,
# _ARMOR_KERNEL_NOTE_BY_TYPE, the FH80 note) must be brought back into line.


def _shot(armor: Armor, *, shell=None, body_weight_lb=2000.0, thickness_in=12.0,
          diameter_in=16.0, weight_lb=2700.0, obliquity_deg=10.0, vs=1800.0):
    from alpheidae.calc.kernels import ShotInputs
    from alpheidae.data.models import Shell

    shell = shell or Shell.model_validate({
        "id": "S", "type": "APCBC", "weight_lb": weight_lb, "weight_kg": weight_lb * 0.45359237,
        "fh80_nation_index": 1, "fh80_projectile_index": 20,
    })
    return ShotInputs(
        projectile_diameter_in=diameter_in, projectile_weight_lb=weight_lb,
        projectile_body_weight_lb=body_weight_lb, striking_velocity_fps=vs,
        obliquity_deg=obliquity_deg, plate_thickness_in=thickness_in,
        armor=armor, shell=shell,
    )


def _face_hardened(**overrides) -> Armor:
    return Armor.model_validate({
        "id": "FH", "nation": "ZZ", "name": "fh", "type": "face_hardened",
        "years": [1930, 1945], "bhn_face": 650, "bhn_back": 225,
        "chill_depth_pct": 0.45, "blt": 0.55, "pct_elongation": 0.25,
        "pqf_facehard": {"is_sourced": True, "value": 1.0},
        "fh80_armor_index": 20,
        **overrides,
    })


def _homogeneous(**overrides) -> Armor:
    return Armor.model_validate({
        "id": "HG", "nation": "ZZ", "name": "hg", "type": "homogeneous",
        "years": [1930, 1945], "bhn": 225, "pct_elongation": 0.25,
        "pqf_m79apclc": {"is_sourced": True, "value": 1.0},
        **overrides,
    })


def test_facehard_reads_only_the_fh80_class_of_a_face_hardened_armor() -> None:
    from alpheidae.calc.facehard.kernel import FacehardKernel

    kernel = FacehardKernel()
    base = kernel.compute(_shot(_face_hardened()))
    assert not base.is_refused
    other = kernel.compute(_shot(_face_hardened(
        bhn_face=400, bhn_back=150, chill_depth_pct=0.10, blt=0.90, pct_elongation=0.12,
        pqf_facehard={"is_sourced": True, "value": 0.5, "uncertainty_low": 0.4,
                      "uncertainty_high": 0.6},
    )))
    assert (other.naval_limit_fps, other.holing_limit_fps) == (
        base.naval_limit_fps, base.holing_limit_fps)

    another_class = kernel.compute(_shot(_face_hardened(fh80_armor_index=13)))
    assert another_class.naval_limit_fps != base.naval_limit_fps

    no_class = kernel.compute(_shot(_face_hardened(fh80_armor_index=None)))
    assert no_class.is_refused
    assert "index" in no_class.applicability.message

    unsourced = kernel.compute(_shot(_face_hardened(
        pqf_facehard={"is_sourced": False,
                      "pqf_neighbors": [{"id": "X", "relationship": "upper"}]},
    )))
    assert unsourced.is_refused


def test_m79apclc_reads_pqf_value_and_elongation_of_a_homogeneous_armor() -> None:
    from alpheidae.calc.m79apclc import M79APCLCKernel

    kernel = M79APCLCKernel()
    base = kernel.compute(_shot(_homogeneous()))
    assert not base.is_refused
    assert kernel.compute(_shot(_homogeneous(bhn=400, years=[1900, 1901]))).naval_limit_fps \
        == base.naval_limit_fps
    weaker = kernel.compute(_shot(_homogeneous(pqf_m79apclc={"is_sourced": True, "value": 0.8})))
    assert weaker.naval_limit_fps < base.naval_limit_fps
    # PE acts below 25 % for projectiles over 8 inches (M79apclc.bas:68)
    brittle = kernel.compute(_shot(_homogeneous(pct_elongation=0.15)))
    assert brittle.naval_limit_fps < base.naval_limit_fps
    # ... and the program takes 10 % or more (M79apclc.bas:59-61)
    assert kernel.compute(_shot(_homogeneous(pct_elongation=0.09))).is_refused
    assert not kernel.compute(_shot(_homogeneous(pct_elongation=0.10))).is_refused


def test_kernels_refuse_the_armor_types_the_notes_say_they_refuse() -> None:
    from alpheidae.calc.de_marre import DeMarreKernel
    from alpheidae.calc.facehard.kernel import FacehardKernel
    from alpheidae.calc.m79apclc import M79APCLCKernel

    assert M79APCLCKernel().compute(_shot(_face_hardened())).is_refused
    assert DeMarreKernel().compute(_shot(_face_hardened(), thickness_in=6.0)).is_refused
    assert FacehardKernel().compute(_shot(_homogeneous())).is_refused

    wrought_iron = Armor.model_validate({
        "id": "WI", "nation": "ZZ", "name": "wi", "type": "wrought_iron",
        "years": [1860, 1880], "pct_elongation": 0.25,
    })
    assert FacehardKernel().compute(_shot(wrought_iron)).is_refused
    assert M79APCLCKernel().compute(_shot(wrought_iron)).is_refused


def test_de_marre_and_usn_read_nothing_from_a_homogeneous_armor() -> None:
    from alpheidae.calc.de_marre import DeMarreKernel
    from alpheidae.calc.usn_empirical import UsnEmpiricalKernel

    changed = _homogeneous(
        bhn=400, pct_elongation=0.12, years=[1900, 1901],
        pqf_m79apclc={"is_sourced": True, "value": 0.7},
    )
    for kernel in (DeMarreKernel(), UsnEmpiricalKernel()):
        base = kernel.compute(_shot(_homogeneous(), thickness_in=6.0))
        assert not base.is_refused, kernel.name
        assert kernel.compute(_shot(changed, thickness_in=6.0)).naval_limit_fps \
            == base.naval_limit_fps, kernel.name


def test_krupp_refuses_a_pair_that_is_not_in_its_table() -> None:
    from alpheidae.calc.krupp_allpurpose import KruppAllPurposeKernel

    result = KruppAllPurposeKernel().compute(_shot(_homogeneous(), obliquity_deg=0.0))
    assert result.is_refused
    assert "no documented C-value" in result.applicability.message


def test_facehard_without_body_weight_refuses_only_soft_capped_and_hooded_classes() -> None:
    from alpheidae.calc.facehard.kernel import FacehardKernel
    from alpheidae.data.models import Shell

    def shell(nation: int, index: int) -> Shell:
        return Shell.model_validate({
            "id": "S", "type": "APC", "weight_lb": 2700.0, "weight_kg": 1224.7,
            "fh80_nation_index": nation, "fh80_projectile_index": index,
        })

    kernel = FacehardKernel()
    armor = _face_hardened()
    hard_capped = kernel.compute(_shot(armor, shell=shell(1, 20), body_weight_lb=None))
    assert not hard_capped.is_refused
    with_wb = kernel.compute(_shot(armor, shell=shell(1, 20), body_weight_lb=2000.0))
    assert hard_capped.naval_limit_fps == with_wb.naval_limit_fps    # limits do not need WB

    soft_capped = kernel.compute(_shot(armor, shell=shell(1, 4), body_weight_lb=None))
    assert soft_capped.is_refused
    assert "body weight" in soft_capped.applicability.message

    no_class = Shell.model_validate(
        {"id": "S", "type": "HE", "weight_lb": 2700.0, "weight_kg": 1224.7})
    assert kernel.compute(_shot(armor, shell=no_class)).is_refused
