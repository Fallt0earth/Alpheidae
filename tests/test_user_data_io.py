"""Tests for v1.5 Item 10c — user-data persistence layer.

Covers safe_filename_for() path-traversal guard, round-trip save/load of Gun
and Armor models through YAML, and the rule that an existing user entry is
never replaced silently (same id, an id that differs only in case, or an id
that maps to the same file name).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

from alpheidae.data import user_data_io
from alpheidae.data.loader import load_all
from alpheidae.data.models import Armor, Gun
from alpheidae.data.packaging import user_data_root
from alpheidae.data.user_data_io import (
    MAX_USER_ID_LENGTH,
    UserDataPathError,
    UserEntryExistsError,
    delete_user_armor,
    delete_user_gun,
    find_user_entry_conflict,
    find_user_entry_file,
    safe_filename_for,
    save_user_armor,
    save_user_gun,
    user_entry_path,
)


def _load_user_data(user_root: Path):
    """The registry the loader builds from `user_root` on top of an EMPTY
    curated data directory: these tests are about the user files alone and
    must not depend on what the shipped data holds."""
    curated = user_root / "_empty_curated"
    (curated / "armors").mkdir(parents=True, exist_ok=True)
    (curated / "guns").mkdir(exist_ok=True)
    return load_all(curated, user_root=user_root)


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


def _example_armor(**overrides) -> Armor:
    return Armor.model_validate({
        "id": "TEST_ARMOR",
        "nation": "ZZ",
        "name": "Test Armor",
        "type": "homogeneous",
        "years": [1900, 1945],
        "bhn": 250,
        "pct_elongation": 0.25,
        "pqf_m79apclc": {
            "is_sourced": True,
            "value": 1.0,
            "uncertainty_low": 0.95,
            "uncertainty_high": 1.05,
            "_sources": [{"source": "test"}],
        },
        "_sources": [{"source": "test"}],
        **overrides,
    })


def _example_gun(**overrides) -> Gun:
    return Gun.model_validate({
        "id": "TEST_GUN",
        "nation": "ZZ",
        "name": "Test Gun",
        "caliber_mm": 152.4,
        "caliber_in": 6.0,
        "barrel_calibers": 50.0,
        "year_introduced": 1925,
        "ships": ["TestShip"],
        "shells": [{
            "id": "TEST_SHELL",
            "type": "APCBC",
            "weight_lb": 100.0,
            "weight_kg": 45.36,
            "_sources": [{"source": "test"}],
        }],
        "_sources": [{"source": "test"}],
        **overrides,
    })


# ----- safe_filename_for ------------------------------------------------------


def test_safe_filename_passes_through_alnum() -> None:
    assert safe_filename_for("US_16in_50_Mk7") == "US_16in_50_Mk7"
    assert safe_filename_for("user_test.armor-1") == "user_test.armor-1"


def test_safe_filename_blocks_path_traversal() -> None:
    """Slashes collapse to underscores; leading-dot path-traversal attempts
    fail the hidden-file check rather than escape the user-data dir."""
    # Plain slash collapses to underscore — safe.
    assert safe_filename_for("a/b/c") == "a_b_c"
    # Leading dot from "../.." is rejected as a hidden file.
    with pytest.raises(UserDataPathError):
        safe_filename_for("../../etc/passwd")
    # An id that starts safely but contains slashes is rewritten safely.
    assert safe_filename_for("US/16in/MK7") == "US_16in_MK7"


def test_safe_filename_rejects_empty() -> None:
    with pytest.raises(UserDataPathError):
        safe_filename_for("")


def test_safe_filename_rejects_pure_punctuation() -> None:
    with pytest.raises(UserDataPathError):
        safe_filename_for("...")
    with pytest.raises(UserDataPathError):
        safe_filename_for("///")


def test_safe_filename_rejects_ids_without_an_ascii_letter_or_digit() -> None:
    """Such an id sanitizes to nothing but underscores; the message says what
    the file name is built from."""
    for model_id in ("日本海軍", "é", "   "):
        with pytest.raises(UserDataPathError, match="letter A-Z or digit"):
            safe_filename_for(model_id)


def test_safe_filename_rejects_hidden_files() -> None:
    with pytest.raises(UserDataPathError):
        safe_filename_for(".hidden")


def test_safe_filename_rejects_windows_reserved() -> None:
    with pytest.raises(UserDataPathError):
        safe_filename_for("CON")
    with pytest.raises(UserDataPathError):
        safe_filename_for("NUL")
    with pytest.raises(UserDataPathError, match="reserved by Windows"):
        safe_filename_for("aux.v2")


def test_safe_filename_rejects_overlong_id() -> None:
    assert safe_filename_for("x" * MAX_USER_ID_LENGTH) == "x" * MAX_USER_ID_LENGTH
    with pytest.raises(UserDataPathError, match="limit is"):
        safe_filename_for("x" * (MAX_USER_ID_LENGTH + 1))


def test_user_entry_path_and_unknown_kind(tmp_path) -> None:
    assert user_entry_path("guns", "UK 8in Mk8", tmp_path) == tmp_path / "guns" / "UK_8in_Mk8.yaml"
    assert user_entry_path("armors", "A1", tmp_path) == tmp_path / "armors" / "A1.yaml"
    with pytest.raises(ValueError, match="unknown user-entry kind"):
        user_entry_path("shells", "A1", tmp_path)


def test_default_root_is_the_redirected_user_data_directory(_isolated_user_data) -> None:
    """With no `root` argument the entry goes to user_data_root(), which the
    autouse fixture has pointed at a temporary directory."""
    written = save_user_gun(_example_gun())
    assert written == user_data_root() / "guns" / "TEST_GUN.yaml"
    assert _isolated_user_data in written.parents


# ----- Round-trip save → load -------------------------------------------------


def test_save_armor_round_trips_through_loader(tmp_path) -> None:
    """Save an armor to user-data root, then load_all must surface it."""
    armor = _example_armor()
    written = save_user_armor(armor, root=tmp_path)
    assert written.exists()
    assert written.name == "TEST_ARMOR.yaml"

    registry = _load_user_data(tmp_path)
    assert "TEST_ARMOR" in registry.armors
    assert registry.is_user_armor("TEST_ARMOR")
    loaded = registry.armors["TEST_ARMOR"]
    assert loaded == armor
    assert registry.user_data_warnings == ()


def test_save_gun_round_trips_through_loader(tmp_path) -> None:
    gun = _example_gun()
    written = save_user_gun(gun, root=tmp_path)
    assert written.exists()
    assert written.name == "TEST_GUN.yaml"

    registry = _load_user_data(tmp_path)
    assert "TEST_GUN" in registry.guns
    assert registry.is_user_gun("TEST_GUN")
    loaded = registry.guns["TEST_GUN"]
    assert loaded == gun
    assert len(loaded.shells) == 1
    assert loaded.shells[0].id == "TEST_SHELL"
    assert registry.user_data_warnings == ()


def test_saved_file_holds_only_what_was_stated(tmp_path) -> None:
    """Fields the entry's author never gave are not written: the file must
    not freeze model defaults (`cap_type: none`, `windscreen: false`, empty
    lists) as if they were data."""
    written = save_user_gun(_example_gun(), root=tmp_path)
    on_disk = yaml.safe_load(written.read_text(encoding="utf-8"))
    assert set(on_disk) == {
        "id", "nation", "name", "caliber_mm", "caliber_in", "barrel_calibers",
        "year_introduced", "ships", "shells", "_sources",
    }
    assert set(on_disk["shells"][0]) == {"id", "type", "weight_lb", "weight_kg", "_sources"}

    minimal = Gun.model_validate({
        "id": "MINIMAL", "nation": "ZZ", "name": "m",
        "caliber_mm": 152.4, "caliber_in": 6.0, "barrel_calibers": 50.0,
        "shells": [{"id": "S", "type": "AP", "weight_lb": 100.0, "weight_kg": 45.36}],
    })
    on_disk = yaml.safe_load(save_user_gun(minimal, root=tmp_path).read_text(encoding="utf-8"))
    assert "range_table_ids" not in on_disk
    assert "ships" not in on_disk
    assert "_sources" not in on_disk
    assert "cap_type" not in on_disk["shells"][0]
    assert "windscreen" not in on_disk["shells"][0]


# ----- An existing entry is never replaced silently ------------------------------


def test_save_refuses_to_replace_an_existing_entry(tmp_path) -> None:
    """Saving a different entry under an id that is already on disk raises
    and leaves the stored entry untouched."""
    first = _example_armor()
    written = save_user_armor(first, root=tmp_path)
    before = written.read_bytes()

    renamed = _example_armor(name="Renamed Armor")
    with pytest.raises(UserEntryExistsError, match=r"TEST_ARMOR\.yaml already exists"):
        save_user_armor(renamed, root=tmp_path)

    assert written.read_bytes() == before
    assert sorted(p.name for p in (tmp_path / "armors").iterdir()) == ["TEST_ARMOR.yaml"]
    registry = _load_user_data(tmp_path)
    assert registry.armors["TEST_ARMOR"].name == "Test Armor"


def test_save_refuses_ids_that_differ_only_in_case(tmp_path) -> None:
    """`uk_8in_mk8` may not replace `UK_8in_Mk8` — on Windows they are the
    same file, and the check is made the same way on every file system."""
    save_user_gun(_example_gun(id="UK_8in_Mk8"), root=tmp_path)
    with pytest.raises(UserEntryExistsError):
        save_user_gun(_example_gun(id="uk_8in_mk8", name="other"), root=tmp_path)
    assert sorted(p.name for p in (tmp_path / "guns").iterdir()) == ["UK_8in_Mk8.yaml"]
    assert yaml.safe_load(
        (tmp_path / "guns" / "UK_8in_Mk8.yaml").read_text(encoding="utf-8")
    )["id"] == "UK_8in_Mk8"


def test_save_refuses_ids_that_sanitize_to_the_same_file_name(tmp_path) -> None:
    """`UK 8in Mk8` and `UK_8in_Mk8` both become UK_8in_Mk8.yaml."""
    save_user_gun(_example_gun(id="UK 8in Mk8"), root=tmp_path)
    with pytest.raises(UserEntryExistsError):
        save_user_gun(_example_gun(id="UK_8in_Mk8", name="other"), root=tmp_path)
    assert yaml.safe_load(
        (tmp_path / "guns" / "UK_8in_Mk8.yaml").read_text(encoding="utf-8")
    )["id"] == "UK 8in Mk8"


def test_save_refuses_to_replace_a_file_the_loader_cannot_read(tmp_path) -> None:
    """A malformed user file is not in the registry, but it is still the
    user's file: its name is protected like any other."""
    (tmp_path / "armors").mkdir()
    broken = tmp_path / "armors" / "TEST_ARMOR.yaml"
    broken.write_text("this: is: not: valid: yaml:::", encoding="utf-8")
    with pytest.raises(UserEntryExistsError):
        save_user_armor(_example_armor(), root=tmp_path)
    assert broken.read_text(encoding="utf-8") == "this: is: not: valid: yaml:::"


def test_saving_the_identical_entry_again_is_a_no_op(tmp_path) -> None:
    """Re-saving exactly what is stored is not a replacement: same path, file
    untouched. (The Add dialogs may have written the entry before their
    caller saves the same object.)"""
    gun = _example_gun()
    first = save_user_gun(gun, root=tmp_path)
    stamp = first.stat().st_mtime_ns
    content = first.read_bytes()

    again = save_user_gun(gun, root=tmp_path)
    assert again == first
    assert first.read_bytes() == content
    assert first.stat().st_mtime_ns == stamp
    assert [p.name for p in (tmp_path / "guns").iterdir()] == ["TEST_GUN.yaml"]


def test_overwrite_true_replaces_explicitly(tmp_path) -> None:
    written = save_user_armor(_example_armor(), root=tmp_path)
    replaced = save_user_armor(
        _example_armor(name="Renamed Armor"), root=tmp_path, overwrite=True,
    )
    assert replaced == written
    registry = _load_user_data(tmp_path)
    assert registry.armors["TEST_ARMOR"].name == "Renamed Armor"


def test_overwrite_true_reuses_the_existing_file_name(tmp_path) -> None:
    """Replacing through an id that differs in case must not leave two files."""
    save_user_gun(_example_gun(id="UK_8in_Mk8"), root=tmp_path)
    replaced = save_user_gun(_example_gun(id="uk_8in_mk8"), root=tmp_path, overwrite=True)
    assert replaced.name == "UK_8in_Mk8.yaml"
    assert [p.name for p in (tmp_path / "guns").iterdir()] == ["UK_8in_Mk8.yaml"]


def test_save_failure_leaves_no_partial_file(tmp_path, monkeypatch) -> None:
    """An I/O error while writing surfaces as OSError and leaves neither the
    target nor a temporary file behind."""
    def failing_replace(src, dst):
        raise PermissionError(13, "Permission denied", str(dst))

    monkeypatch.setattr(user_data_io.os, "replace", failing_replace)
    with pytest.raises(OSError, match="Permission denied"):
        save_user_gun(_example_gun(), root=tmp_path)
    assert list((tmp_path / "guns").iterdir()) == []


def test_save_reports_an_unusable_folder_as_oserror(tmp_path) -> None:
    """`<root>/guns` exists but is a file: the save fails with OSError, it
    does not write somewhere else."""
    (tmp_path / "guns").write_text("not a folder", encoding="utf-8")
    with pytest.raises(OSError):
        save_user_gun(_example_gun(), root=tmp_path)
    assert (tmp_path / "guns").read_text(encoding="utf-8") == "not a folder"


# ----- find_user_entry_conflict: the check made before accepting a new id --------


def test_no_conflict_for_a_new_id(tmp_path) -> None:
    assert find_user_entry_conflict("guns", "Brand_New", {"US_16in_50_Mk7"}, tmp_path) is None
    # an empty or missing user-data directory is not a problem
    assert find_user_entry_conflict("armors", "Brand_New", (), tmp_path / "nowhere") is None


def test_conflict_with_registry_ids(tmp_path) -> None:
    existing = {"US_16in_50_Mk7", "UK 8in Mk8"}
    exact = find_user_entry_conflict("guns", "US_16in_50_Mk7", existing, tmp_path)
    assert exact is not None and "already used" in exact

    case = find_user_entry_conflict("guns", "us_16in_50_mk7", existing, tmp_path)
    assert case is not None and "upper/lower case" in case and "'US_16in_50_Mk7'" in case

    sanitized = find_user_entry_conflict("guns", "UK_8in_Mk8", existing, tmp_path)
    assert sanitized is not None and "'UK 8in Mk8'" in sanitized and "UK_8in_Mk8.yaml" in sanitized

    both = find_user_entry_conflict("guns", "uk_8in_mk8", existing, tmp_path)
    assert both is not None and "'UK 8in Mk8'" in both


def test_conflict_with_ids_that_cannot_name_a_file(tmp_path) -> None:
    for model_id in ("日本海軍", "CON", ".hidden", "é", "x" * 300):
        reason = find_user_entry_conflict("guns", model_id, (), tmp_path)
        assert reason is not None, model_id
    assert find_user_entry_conflict("guns", "", (), tmp_path) == "The ID is empty."


def test_conflict_with_a_file_on_disk_that_is_not_in_the_registry(tmp_path) -> None:
    """A file the loader rejected is not among the registry ids; the check
    still finds it by name."""
    (tmp_path / "guns").mkdir()
    (tmp_path / "guns" / "My_Gun.yaml").write_text("broken: [", encoding="utf-8")
    reason = find_user_entry_conflict("guns", "my_gun", (), tmp_path)
    assert reason is not None and "My_Gun.yaml" in reason and "would replace it" in reason
    assert find_user_entry_file("guns", "MY_GUN", tmp_path) == tmp_path / "guns" / "My_Gun.yaml"
    assert find_user_entry_file("guns", "another", tmp_path) is None


def test_conflict_with_an_id_held_by_a_differently_named_file(tmp_path) -> None:
    """A hand-renamed file: `old_name.yaml` holds `id: Foo`."""
    save_user_gun(_example_gun(id="Foo"), root=tmp_path)
    (tmp_path / "guns" / "Foo.yaml").rename(tmp_path / "guns" / "old_name.yaml")
    reason = find_user_entry_conflict("guns", "foo", (), tmp_path)
    assert reason is not None and "old_name.yaml" in reason and "'Foo'" in reason
    assert find_user_entry_conflict("guns", "Bar", (), tmp_path) is None


def test_conflict_reports_an_unreadable_folder(tmp_path, monkeypatch) -> None:
    (tmp_path / "guns").mkdir()

    def failing_iterdir(self):
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(Path, "iterdir", failing_iterdir)
    reason = find_user_entry_conflict("guns", "Anything", (), tmp_path)
    assert reason is not None and "cannot be read" in reason and "Permission denied" in reason


def test_conflict_reports_a_file_where_the_folder_should_be(tmp_path) -> None:
    (tmp_path / "armors").write_text("x", encoding="utf-8")
    reason = find_user_entry_conflict("armors", "Anything", (), tmp_path)
    assert reason is not None
    assert "is a file, not a folder" in reason and str(tmp_path / "armors") in reason
    # the other kind is unaffected
    assert find_user_entry_conflict("guns", "Anything", (), tmp_path) is None


def test_conflict_rejects_an_unknown_kind(tmp_path) -> None:
    with pytest.raises(ValueError, match="unknown user-entry kind"):
        find_user_entry_conflict("shells", "x", (), tmp_path)


# ----- delete -----------------------------------------------------------------


def test_delete_user_armor(tmp_path) -> None:
    armor = _example_armor()
    save_user_armor(armor, root=tmp_path)
    assert delete_user_armor("TEST_ARMOR", root=tmp_path) is True
    assert delete_user_armor("TEST_ARMOR", root=tmp_path) is False  # already gone


def test_delete_user_gun(tmp_path) -> None:
    gun = _example_gun()
    save_user_gun(gun, root=tmp_path)
    assert delete_user_gun("TEST_GUN", root=tmp_path) is True
    assert delete_user_gun("TEST_GUN", root=tmp_path) is False
