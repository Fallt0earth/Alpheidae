"""Loader tests.

First half: the bundled YAML/CSV files load cleanly. Second half: what the
loader does with data that is wrong, missing or unreadable — on small
synthetic data directories built in a temporary folder, so those tests do
not depend on (or touch) the shipped data.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from alpheidae.data.loader import (
    DataRootMissingError,
    DataValidationError,
    load_all,
    range_table_row_warnings,
)
from alpheidae.data.models import ArmorType, RangeTable, RangeTableRow, ShellType
from alpheidae.data.packaging import user_data_root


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


@pytest.fixture
def data_root() -> Path:
    """Repo root data dir (not the PyInstaller _MEIPASS path)."""
    return Path(__file__).resolve().parents[1] / "data"


def test_load_all_succeeds(data_root) -> None:
    """All bundled YAML/CSV files validate cleanly with no aggregated errors."""
    registry = load_all(data_root, user_root=False)
    assert len(registry.armors) >= 6, "expected at least 6 priority armors"
    assert len(registry.guns) >= 5, "expected at least 5 priority guns"
    assert len(registry.range_tables) >= 1, "expected at least Iowa range table"


def test_v16_research_findings_2_3_loaded(data_root) -> None:
    """Item 5 data expansion: research findings 2+3 added 32 guns covering the
    P2 (capital ship), P3 (heavy cruiser), P4 (light cruiser), and P5
    (destroyer / secondary AP) tiers. Spot-check a handful of representative
    IDs from each tier to verify integration."""
    registry = load_all(data_root, user_root=False)
    # Total guns: 21 (pre-v1.6) + 32 (research findings 2+3) = 53
    assert len(registry.guns) >= 53, (
        f"expected ≥ 53 guns after v1.6 Item 5; got {len(registry.guns)}"
    )
    # P2 (capital ship)
    assert "UK_16_45_mk2" in registry.guns          # Lion class
    assert "RU_406_50_b37" in registry.guns         # Sovetsky Soyuz
    # P3 (heavy cruiser) — first non-capital-ship coverage in the project
    assert "DE_203_60_skc34" in registry.guns       # Hipper / Prinz Eugen
    assert "JP_203_50_3ns_no2" in registry.guns     # All IJN heavy cruisers post-1932
    # P4 (light cruiser)
    assert "UK_6_50_mk23" in registry.guns          # Town / Edinburgh / Fiji
    assert "JP_155_60_3ns" in registry.guns         # Mogami / Yamato secondary
    # P5 (destroyer / secondary AP)
    assert "DE_12_7cm_45_skc34" in registry.guns    # Z-class destroyer main
    assert "JP_127_50_type3" in registry.guns       # Fubuki onward


def test_us_class_a_loads_with_facehard_mapping(data_root) -> None:
    registry = load_all(data_root, user_root=False)
    armor = registry.armors["US_ClassA_WWII"]
    assert armor.type is ArmorType.FACE_HARDENED
    assert armor.fh80_armor_index == 20
    assert armor.pqf_facehard is not None
    assert armor.pqf_facehard.is_sourced is True
    assert armor.pqf_facehard.value == 1.00


def test_unsourced_russian_armor_loads_with_neighbors(data_root) -> None:
    registry = load_all(data_root, user_root=False)
    armor = registry.armors["RU_legacy_homog_unsourced"]
    assert armor.pqf_m79apclc is not None
    assert armor.pqf_m79apclc.is_sourced is False
    assert armor.pqf_m79apclc.pqf_neighbors is not None
    assert any(nb.id == "US_STS_ClassB_WWII" for nb in armor.pqf_m79apclc.pqf_neighbors)


def test_iowa_gun_has_ap_mk8_with_fh80_mapping(data_root) -> None:
    registry = load_all(data_root, user_root=False)
    gun = registry.guns["US_16in_50_Mk7"]
    assert gun.caliber_in == 16.0
    assert "Iowa" in gun.ships
    shell = registry.shell("US_16in_50_Mk7", "US_AP_Mk8")
    assert shell.weight_lb == 2700.0
    assert shell.fh80_nation_index == 1
    assert shell.fh80_projectile_index == 20
    assert shell.type is ShellType.APCBC


def test_iowa_range_table_loads_with_correct_rows(data_root) -> None:
    registry = load_all(data_root, user_root=False)
    rt = registry.range_tables["us_16in_50_mk7__ap_mk8__mv2500"]
    assert rt.gun_id == "US_16in_50_Mk7"
    assert rt.shell_id == "US_AP_Mk8"
    assert rt.mv_fps == 2500.0
    # 5,000 yd .. 42,345 yd from BuOrd OP 770. (The table is being
    # re-transcribed from the primary source with more rows and one more
    # decimal; the checks below hold for both the 9-row and the fuller table.)
    assert len(rt.rows) >= 9
    assert rt.rows[-1].range_yd == 42345
    # Spot-check the 20,000 yd row
    row_20k = next(r for r in rt.rows if r.range_yd == 20000)
    assert row_20k.aof_deg == pytest.approx(14.92, abs=0.005)
    assert row_20k.vstrike_fps == 1740


def test_cross_reference_gun_links_range_table(data_root) -> None:
    registry = load_all(data_root, user_root=False)
    gun = registry.guns["US_16in_50_Mk7"]
    assert "us_16in_50_mk7__ap_mk8__mv2500" in gun.range_table_ids
    # And the linked range_table actually exists
    rt_id = gun.range_table_ids[0]
    assert rt_id in registry.range_tables


# ----- v1.5 Item 10a: user-data directory loading ---------------------------


def test_find_dosbox_exe_env_override(tmp_path, monkeypatch) -> None:
    """ALPHEIDAE_DOSBOX_EXE env var must take precedence over auto-discovery."""
    from alpheidae.data.packaging import find_dosbox_exe

    fake_exe = tmp_path / "fake_dosbox.exe"
    fake_exe.write_bytes(b"")
    monkeypatch.setenv("ALPHEIDAE_DOSBOX_EXE", str(fake_exe))
    assert find_dosbox_exe() == fake_exe


def test_find_dosbox_exe_legacy_facehard2_env_var_still_works(tmp_path, monkeypatch) -> None:
    """Back-compat shim: $FACEHARD2_DOSBOX_EXE from v1.7 is still honored
    (with a DeprecationWarning) so users who set it in their shell don't
    break on the v1.7 → alpheidae rename."""
    import warnings

    from alpheidae.data.packaging import find_dosbox_exe

    fake_exe = tmp_path / "fake_dosbox.exe"
    fake_exe.write_bytes(b"")
    monkeypatch.delenv("ALPHEIDAE_DOSBOX_EXE", raising=False)
    monkeypatch.setenv("FACEHARD2_DOSBOX_EXE", str(fake_exe))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        assert find_dosbox_exe() == fake_exe
    assert any(issubclass(w.category, DeprecationWarning) for w in caught), (
        "expected a DeprecationWarning when matching the legacy env var"
    )


def test_find_dosbox_exe_new_env_var_takes_precedence_over_legacy(tmp_path, monkeypatch) -> None:
    """If both env vars are set, ALPHEIDAE_DOSBOX_EXE wins."""
    from alpheidae.data.packaging import find_dosbox_exe

    new_exe = tmp_path / "new.exe"
    new_exe.write_bytes(b"")
    legacy_exe = tmp_path / "legacy.exe"
    legacy_exe.write_bytes(b"")
    monkeypatch.setenv("ALPHEIDAE_DOSBOX_EXE", str(new_exe))
    monkeypatch.setenv("FACEHARD2_DOSBOX_EXE", str(legacy_exe))
    assert find_dosbox_exe() == new_exe


def test_find_dosbox_exe_returns_none_when_missing(tmp_path, monkeypatch) -> None:
    """Missing dosbox returns None (caller raises a friendly SystemExit)."""
    from alpheidae.data.packaging import find_dosbox_exe

    monkeypatch.setenv("ALPHEIDAE_DOSBOX_EXE", str(tmp_path / "nope.exe"))
    monkeypatch.delenv("FACEHARD2_DOSBOX_EXE", raising=False)
    monkeypatch.setenv("DOSBOX_EXE", str(tmp_path / "nope2.exe"))
    # Stub PATH lookups + skip Windows install paths by pointing
    # LOCALAPPDATA / ProgramFiles at empty dirs
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path))
    # which() lookup — patch shutil.which to return None
    import shutil
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert find_dosbox_exe() is None


def test_user_data_root_returns_platform_path() -> None:
    """user_data_root() must return a platform-appropriate Path under
    the alpheidae application directory."""
    from alpheidae.data.packaging import user_data_root

    p = user_data_root()
    assert p.name == "user_data"
    assert p.parent.name == "alpheidae"


def test_migrate_legacy_user_data_copies_v1_7_files(tmp_path, monkeypatch) -> None:
    """One-shot migration carries v1.7 saved entries into the alpheidae dir."""
    from alpheidae.data import packaging

    # Redirect APPDATA so we don't touch the real user dir
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr("sys.platform", "win32")

    legacy = tmp_path / "facehard2" / "user_data" / "armors"
    legacy.mkdir(parents=True)
    (legacy / "demo.yaml").write_text("id: DEMO\n", encoding="utf-8")

    msg = packaging.migrate_legacy_user_data()
    assert msg is not None and "Migrated 1" in msg

    new_root = packaging.user_data_root()
    assert (new_root / "armors" / "demo.yaml").read_text() == "id: DEMO\n"
    assert (new_root / ".migrated_from_facehard2").exists()


def test_migrate_legacy_user_data_is_idempotent(tmp_path, monkeypatch) -> None:
    """Second call after a successful migration is a no-op."""
    from alpheidae.data import packaging

    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr("sys.platform", "win32")

    legacy = tmp_path / "facehard2" / "user_data" / "armors"
    legacy.mkdir(parents=True)
    (legacy / "demo.yaml").write_text("id: DEMO\n", encoding="utf-8")

    first = packaging.migrate_legacy_user_data()
    assert first is not None
    second = packaging.migrate_legacy_user_data()
    assert second is None  # marker exists, no-op


def test_migrate_legacy_user_data_no_legacy_dir(tmp_path, monkeypatch) -> None:
    """Cold install (no v1.7 dir) returns None and writes the marker."""
    from alpheidae.data import packaging

    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr("sys.platform", "win32")

    msg = packaging.migrate_legacy_user_data()
    assert msg is None
    assert (packaging.user_data_root() / ".migrated_from_facehard2").exists()


def test_migrate_legacy_user_data_does_not_overwrite_existing(tmp_path, monkeypatch) -> None:
    """If the historian has already saved a same-named file in the new dir,
    the legacy copy is skipped — never clobber user edits."""
    from alpheidae.data import packaging

    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr("sys.platform", "win32")

    legacy = tmp_path / "facehard2" / "user_data" / "armors"
    legacy.mkdir(parents=True)
    (legacy / "demo.yaml").write_text("id: LEGACY\n", encoding="utf-8")

    new_armors = tmp_path / "alpheidae" / "user_data" / "armors"
    new_armors.mkdir(parents=True)
    (new_armors / "demo.yaml").write_text("id: NEW_EDIT\n", encoding="utf-8")

    packaging.migrate_legacy_user_data()
    # The pre-existing edit is preserved
    assert (new_armors / "demo.yaml").read_text() == "id: NEW_EDIT\n"


def test_load_all_with_no_user_data_returns_empty_user_sets(data_root) -> None:
    """When user_root=False, no user IDs are populated."""
    registry = load_all(data_root, user_root=False)
    assert registry.user_armor_ids == frozenset()
    assert registry.user_gun_ids == frozenset()
    assert registry.user_range_table_ids == frozenset()
    assert registry.user_data_warnings == ()


def test_load_all_with_user_armor_merges_in(tmp_path, data_root) -> None:
    """A valid user-armor YAML loads and is flagged on the bundle."""
    user_root = tmp_path / "user_data"
    armor_dir = user_root / "armors"
    armor_dir.mkdir(parents=True)
    (armor_dir / "user_test_armor.yaml").write_text("""\
id: USER_TEST_ARMOR
nation: ZZ
name: "User Test Armor"
type: homogeneous
years: [1900, 1945]
bhn: 250
pct_elongation: 0.25
pqf_m79apclc:
  is_sourced: true
  value: 1.0
  uncertainty_low: 0.95
  uncertainty_high: 1.05
  _sources:
    - source: "User-defined test entry"
fh80_armor_index: ~
_sources:
  - source: "User-defined test entry"
notes: "Test fixture for v1.5 Item 10a loader plumbing."
""", encoding="utf-8")

    registry = load_all(data_root, user_root=user_root)
    assert "USER_TEST_ARMOR" in registry.armors
    assert registry.is_user_armor("USER_TEST_ARMOR")
    assert not registry.is_user_armor("US_ClassA_WWII")  # curated
    assert registry.user_data_warnings == ()


def test_user_armor_id_collision_with_curated_emits_warning(tmp_path, data_root) -> None:
    """Curated entry wins on ID collision; user attempt warns but does not abort."""
    user_root = tmp_path / "user_data"
    armor_dir = user_root / "armors"
    armor_dir.mkdir(parents=True)
    # Use a curated id (US_ClassA_WWII) — the user copy must lose.
    (armor_dir / "fake.yaml").write_text("""\
id: US_ClassA_WWII
nation: ZZ
name: "Fake Override"
type: homogeneous
years: [1900, 1945]
bhn: 250
pct_elongation: 0.25
pqf_m79apclc:
  is_sourced: true
  value: 1.0
  uncertainty_low: 0.95
  uncertainty_high: 1.05
  _sources:
    - source: "Fake collision source"
fh80_armor_index: ~
_sources:
  - source: "User collision test"
""", encoding="utf-8")

    registry = load_all(data_root, user_root=user_root)
    # Curated entry preserved (face_hardened, not the user homogeneous override)
    assert registry.armors["US_ClassA_WWII"].name != "Fake Override"
    # ID is NOT marked as user-origin (curated wins)
    assert not registry.is_user_armor("US_ClassA_WWII")
    # Collision surfaces as a warning, not a fatal issue
    assert any("US_ClassA_WWII" in w and "collides" in w
               for w in registry.user_data_warnings)


def test_malformed_user_yaml_emits_warning_does_not_abort(tmp_path, data_root) -> None:
    """A broken user YAML must NOT lock the historian out of the app."""
    user_root = tmp_path / "user_data"
    armor_dir = user_root / "armors"
    armor_dir.mkdir(parents=True)
    (armor_dir / "broken.yaml").write_text(
        "this: is: not: valid: yaml:::", encoding="utf-8",
    )

    registry = load_all(data_root, user_root=user_root)
    # Curated data still loaded
    assert "US_ClassA_WWII" in registry.armors
    # User warning recorded
    assert len(registry.user_data_warnings) >= 1
    assert any("broken.yaml" in w for w in registry.user_data_warnings)


def test_missing_user_data_dir_is_ignored(data_root) -> None:
    """If user_root points at a non-existent path, loading is silent (no error)."""
    registry = load_all(data_root, user_root=Path("/no/such/path"))
    assert registry.user_data_warnings == ()
    assert registry.user_armor_ids == frozenset()


# =============================================================================
# Loader behaviour on synthetic data (independent of the shipped data files)
# =============================================================================

_ARMOR_YAML = """\
id: {id}
nation: ZZ
name: "{id}"
type: homogeneous
years: [1900, 1945]
bhn: 250
pct_elongation: 0.25
pqf_m79apclc:
  is_sourced: true
  value: 1.0
"""

_UNSOURCED_ARMOR_YAML = """\
id: {id}
nation: ZZ
name: "{id}"
type: homogeneous
years: [1900, 1945]
bhn: 250
pct_elongation: 0.25
pqf_m79apclc:
  is_sourced: false
  pqf_neighbors:
    - {{id: {neighbor}, relationship: upper}}
"""

_GUN_YAML = """\
id: {id}
nation: ZZ
name: "{id}"
caliber_mm: 152.4
caliber_in: 6.0
barrel_calibers: 50
shells:
  - {{id: S1, type: AP, weight_lb: 100.0, weight_kg: 45.36, new_gun_mv_fps: 2500.0}}
"""

_CSV_HEADER = "range_yd,elev_deg,aof_deg,tof_s,vstrike_fps,max_ord_ft\n"
_GOOD_ROWS = ("1000,1.0,1.2,1.5,2300,10", "2000,2.1,2.6,3.2,2100,40")


def _write_table(
    rt_dir: Path, table_id: str, *, gun: str = "G1", shell: str = "S1",
    mv: float = 2500, rows: tuple[str, ...] = _GOOD_ROWS,
) -> None:
    rt_dir.mkdir(parents=True, exist_ok=True)
    (rt_dir / f"{table_id}.yaml").write_text(
        f"id: {table_id}\ngun_id: {gun}\nshell_id: {shell}\nmv_fps: {mv}\n",
        encoding="utf-8",
    )
    (rt_dir / f"{table_id}.csv").write_text(
        _CSV_HEADER + "".join(r + "\n" for r in rows), encoding="utf-8",
    )


@pytest.fixture
def curated(tmp_path) -> Path:
    """A minimal, valid curated data directory: one armor, one gun, one table."""
    root = tmp_path / "data"
    (root / "armors").mkdir(parents=True)
    (root / "guns").mkdir()
    (root / "armors" / "a1.yaml").write_text(_ARMOR_YAML.format(id="A1"), encoding="utf-8")
    (root / "guns" / "g1.yaml").write_text(
        _GUN_YAML.format(id="G1") + "range_table_ids: [T1]\n", encoding="utf-8",
    )
    _write_table(root / "range_tables", "T1")
    return root


@pytest.fixture
def user(tmp_path) -> Path:
    """An empty user-data directory with the three sub-folders."""
    root = tmp_path / "user_data"
    for sub in ("armors", "guns", "range_tables"):
        (root / sub).mkdir(parents=True)
    return root


def test_synthetic_curated_root_loads_without_warnings(curated) -> None:
    registry = load_all(curated, user_root=False)
    assert set(registry.armors) == {"A1"}
    assert set(registry.guns) == {"G1"}
    assert set(registry.range_tables) == {"T1"}
    assert registry.curated_data_warnings == ()
    assert registry.user_data_warnings == ()


# ----- the curated data root itself ------------------------------------------


def test_missing_data_root_is_an_error_not_an_empty_registry(tmp_path) -> None:
    root = tmp_path / "no_such_data"
    with pytest.raises(DataRootMissingError) as excinfo:
        load_all(root, user_root=False)
    err = excinfo.value
    assert isinstance(err, DataValidationError)   # one `except` covers both
    assert err.root == root
    assert err.missing == [root / "armors", root / "guns"]
    text = str(err)
    assert "could not find its data files" in text
    assert str(root) in text
    assert "ALPHEIDAE_DATA_DIR" in text
    assert "pip install -e" in text


def test_data_root_without_a_guns_folder_is_an_error(curated) -> None:
    (curated / "guns" / "g1.yaml").unlink()
    (curated / "guns").rmdir()
    with pytest.raises(DataRootMissingError) as excinfo:
        load_all(curated, user_root=False)
    assert excinfo.value.missing == [curated / "guns"]


def test_data_root_that_is_a_file_is_an_error(tmp_path) -> None:
    root = tmp_path / "data"
    root.write_text("not a folder", encoding="utf-8")
    with pytest.raises(DataRootMissingError):
        load_all(root, user_root=False)


def test_default_data_root_follows_the_environment_variable(curated, monkeypatch) -> None:
    """With no `root` argument load_all uses packaging.data_root(), and the
    error for a wrong ALPHEIDAE_DATA_DIR says where the path came from."""
    monkeypatch.setenv("ALPHEIDAE_DATA_DIR", str(curated))
    assert set(load_all(user_root=False).guns) == {"G1"}

    monkeypatch.setenv("ALPHEIDAE_DATA_DIR", str(curated / "nope"))
    with pytest.raises(DataRootMissingError, match="environment variable ALPHEIDAE_DATA_DIR"):
        load_all(user_root=False)


# ----- problems in curated files: fatal, and reported together ---------------


def test_unreadable_curated_file_is_a_validation_error(curated) -> None:
    """A folder named like a data file cannot be opened; that is reported as
    a data problem, it does not escape as PermissionError / IsADirectoryError."""
    (curated / "armors" / "x.yaml").mkdir()
    with pytest.raises(DataValidationError) as excinfo:
        load_all(curated, user_root=False)
    [issue] = excinfo.value.issues
    assert issue.file.name == "x.yaml"
    assert "cannot be read" in issue.message


def test_duplicate_curated_ids_name_the_other_file(curated) -> None:
    (curated / "armors" / "zz_copy.yaml").write_text(_ARMOR_YAML.format(id="A1"), encoding="utf-8")
    (curated / "guns" / "zz_copy.yaml").write_text(_GUN_YAML.format(id="G1"), encoding="utf-8")
    _write_table(curated / "range_tables", "zz_copy")
    (curated / "range_tables" / "zz_copy.yaml").write_text(
        "id: T1\ngun_id: G1\nshell_id: S1\nmv_fps: 2500\n", encoding="utf-8",
    )
    with pytest.raises(DataValidationError) as excinfo:
        load_all(curated, user_root=False)
    messages = {i.file.parent.name: i.message for i in excinfo.value.issues}
    assert messages == {
        "armors": "duplicate armor id 'A1' (also defined in a1.yaml)",
        "guns": "duplicate gun id 'G1' (also defined in g1.yaml)",
        "range_tables": "duplicate range_table id 'T1' (also defined in T1.yaml)",
    }
    # the whole text stays short: no model repr dumped into it
    assert "PqfBlock(" not in str(excinfo.value)
    assert "Armor(" not in str(excinfo.value)


def test_all_curated_problems_are_reported_in_one_error(curated) -> None:
    (curated / "armors" / "bad1.yaml").write_text(
        _ARMOR_YAML.format(id="B1").replace("pct_elongation: 0.25", "pct_elongation: 25"),
        encoding="utf-8",
    )
    (curated / "guns" / "bad2.yaml").write_text(
        _GUN_YAML.format(id="B2").replace("id: S1,", "id: S1, fh80_nation_index: 2, fh80_projectile_index: 99,"),
        encoding="utf-8",
    )
    with pytest.raises(DataValidationError) as excinfo:
        load_all(curated, user_root=False)
    by_file: dict[str, list[str]] = {}
    for issue in excinfo.value.issues:
        by_file.setdefault(issue.file.name, []).append(issue.message)
    assert set(by_file) == {"bad1.yaml", "bad2.yaml"}
    [armor_message] = by_file["bad1.yaml"]
    assert "pct_elongation is a fraction" in armor_message
    assert "got 25" in armor_message
    shell_message, gun_message = by_file["bad2.yaml"]
    assert shell_message.startswith("shell 'S1': ")
    assert "fh80_projectile_index 99 is not in FACEHARD's projectile menu for nation 2" in shell_message
    assert "1-17" in shell_message
    # the gun is not said to "list no shells": its one shell was refused
    assert gun_message == "none of the gun's shells is valid, so the gun is left out"


@pytest.mark.parametrize("aof", ["-5", "120", "90.5", "nan", "inf"])
def test_curated_angle_of_fall_outside_0_90_is_an_error(curated, aof) -> None:
    # a second table for the same gun and shell, not listed by the gun
    _write_table(curated / "range_tables", "T2", rows=("1000,1.0,1.2,1.5,2300,10", f"2000,2.1,{aof},3.2,2100,40"))
    with pytest.raises(DataValidationError) as excinfo:
        load_all(curated, user_root=False)
    [issue] = excinfo.value.issues
    assert issue.file.name == "T2.yaml"
    assert "T2.csv line 3" in issue.message
    assert "range 2000 yd" in issue.message
    assert "outside 0-90 degrees" in issue.message


@pytest.mark.parametrize("aof", ["0", "0.0", "45", "90"])
def test_angle_of_fall_bounds_are_inclusive(curated, aof) -> None:
    _write_table(curated / "range_tables", "T1", rows=(f"1000,,{aof},,2300,",))
    registry = load_all(curated, user_root=False)
    assert registry.range_tables["T1"].rows[0].aof_deg == float(aof)


def test_range_table_csv_errors_name_the_line(curated) -> None:
    _write_table(curated / "range_tables", "T1", rows=("1000,1.0,abc,1.5,2300,10",))
    with pytest.raises(DataValidationError) as excinfo:
        load_all(curated, user_root=False)
    assert "T1.csv line 2: row parsing error" in excinfo.value.issues[0].message

    (curated / "range_tables" / "T1.csv").write_text(
        "range_yd,elev_deg,tof_s,vstrike_fps\n1000,1.0,1.5,2300\n", encoding="utf-8",
    )
    with pytest.raises(DataValidationError) as excinfo:
        load_all(curated, user_root=False)
    assert "T1.csv line 2: column 'aof_deg' is missing" in excinfo.value.issues[0].message

    _write_table(curated / "range_tables", "T1", rows=("1000,1.0,1.2,1.5,-2300,10",))
    with pytest.raises(DataValidationError) as excinfo:
        load_all(curated, user_root=False)
    assert "T1.csv line 2: vstrike_fps" in excinfo.value.issues[0].message


def test_curated_broken_references_stay_fatal(curated) -> None:
    (curated / "guns" / "g1.yaml").write_text(
        _GUN_YAML.format(id="G1") + "range_table_ids: [T1, NO_SUCH_TABLE]\n", encoding="utf-8",
    )
    (curated / "armors" / "a2.yaml").write_text(
        _UNSOURCED_ARMOR_YAML.format(id="A2", neighbor="a1"), encoding="utf-8",   # wrong case
    )
    with pytest.raises(DataValidationError) as excinfo:
        load_all(curated, user_root=False)
    messages = sorted(f"{i.file}: {i.message}" for i in excinfo.value.issues)
    assert messages == [
        "<armor A2>: unknown pqf_neighbor armor id 'a1'",
        "<gun G1>: unknown range_table id 'NO_SUCH_TABLE'",
    ]


# ----- findings about curated data that are warnings --------------------------


def test_curated_angle_of_fall_below_elevation_is_a_warning(curated) -> None:
    """Impossible with air drag, but possibly a faithful copy of a printed
    table: the table loads, and the row is reported."""
    _write_table(curated / "range_tables", "T1", rows=(
        "5000,2.36,2.50,6.29,2279,158",
        "10000,5.05,5.01,13.24,2074,703",     # fall below elevation
        "15000,8.16,9.78,20.98,1892,1770",
        "20000,,14.92,,1740,",                # no elevation given: nothing to compare
    ))
    registry = load_all(curated, user_root=False)
    assert len(registry.range_tables["T1"].rows) == 4
    [warning] = registry.curated_data_warnings
    assert "range table 'T1'" in warning
    assert "10000 yd" in warning
    assert "5.01" in warning and "5.05" in warning
    assert "below the angle of elevation" in warning
    assert registry.user_data_warnings == ()


def test_range_table_row_warnings_ignores_equal_angles_and_missing_elevation() -> None:
    table = RangeTable(
        id="t", gun_id="g", shell_id="s", mv_fps=2500.0,
        rows=[
            RangeTableRow(range_yd=0, elev_deg=0.0, aof_deg=0.0, vstrike_fps=2500),
            RangeTableRow(range_yd=1000, aof_deg=1.0, vstrike_fps=2400),
            RangeTableRow(range_yd=2000, elev_deg=2.0, aof_deg=2.5, vstrike_fps=2300),
        ],
    )
    assert range_table_row_warnings(table) == []


def test_curated_range_table_matching_no_gun_and_shell_is_a_warning(curated) -> None:
    _write_table(curated / "range_tables", "orphan_gun", gun="G_TYPO")
    _write_table(curated / "range_tables", "orphan_shell", shell="S_TYPO")
    registry = load_all(curated, user_root=False)
    assert {"orphan_gun", "orphan_shell", "T1"} == set(registry.range_tables)
    assert sorted(registry.curated_data_warnings) == [
        "range table 'orphan_gun' is for gun 'G_TYPO', which is not in the "
        "registry; the table is never used",
        "range table 'orphan_shell' is for shell 'S_TYPO', which gun 'G1' "
        "does not have; the table is never used",
    ]
    # neither is ever offered for the real gun and shell
    assert [t.id for t in registry.range_tables_for("G1", "S1")] == ["T1"]


# ----- user data: nothing in it may stop the program --------------------------


def test_oserror_on_one_user_file_is_a_warning_not_a_crash(curated, user) -> None:
    """A folder named x.yaml raises PermissionError / IsADirectoryError when
    opened. It must cost that one entry, not the whole start-up."""
    (user / "armors" / "x.yaml").mkdir()
    (user / "armors" / "good.yaml").write_text(_ARMOR_YAML.format(id="U_GOOD"), encoding="utf-8")
    (user / "guns" / "x.yaml").mkdir()
    (user / "guns" / "good.yaml").write_text(_GUN_YAML.format(id="U_GUN"), encoding="utf-8")
    _write_table(user / "range_tables", "U_T", gun="U_GUN")
    (user / "range_tables" / "bad.yaml").write_text(
        "id: BAD\ngun_id: U_GUN\nshell_id: S1\nmv_fps: 2500\n", encoding="utf-8",
    )
    (user / "range_tables" / "bad.csv").mkdir()

    registry = load_all(curated, user_root=user)

    assert registry.user_armor_ids == {"U_GOOD"}
    assert registry.user_gun_ids == {"U_GUN"}
    assert registry.user_range_table_ids == {"U_T"}
    warnings = sorted(registry.user_data_warnings)
    assert len(warnings) == 3
    assert warnings[0].startswith("user armor x.yaml: cannot be read (")
    assert warnings[1].startswith("user gun x.yaml: cannot be read (")
    assert warnings[2].startswith("user range_table bad.yaml: cannot be read (")


def test_user_data_path_that_is_a_file_is_a_warning(curated, tmp_path) -> None:
    not_a_folder = tmp_path / "user_data"
    not_a_folder.write_text("x", encoding="utf-8")
    registry = load_all(curated, user_root=not_a_folder)
    assert set(registry.guns) == {"G1"}
    [warning] = registry.user_data_warnings
    assert "is a file, not a folder" in warning and str(not_a_folder) in warning


def test_user_subfolder_that_is_a_file_is_a_warning(curated, user) -> None:
    (user / "armors").rmdir()
    (user / "armors").write_text("x", encoding="utf-8")
    (user / "guns" / "good.yaml").write_text(_GUN_YAML.format(id="U_GUN"), encoding="utf-8")
    registry = load_all(curated, user_root=user)
    assert registry.user_gun_ids == {"U_GUN"}
    [warning] = registry.user_data_warnings
    assert "user armor path" in warning and "is a file, not a folder" in warning


def test_unlistable_user_folder_is_a_warning(curated, user, monkeypatch) -> None:
    real_glob = Path.glob

    def glob(self, pattern):
        if self == user / "guns":
            raise PermissionError(13, "Permission denied", str(self))
        return real_glob(self, pattern)

    monkeypatch.setattr(Path, "glob", glob)
    (user / "armors" / "good.yaml").write_text(_ARMOR_YAML.format(id="U_GOOD"), encoding="utf-8")
    registry = load_all(curated, user_root=user)
    assert registry.user_armor_ids == {"U_GOOD"}
    [warning] = registry.user_data_warnings
    assert warning == "user gun guns: folder cannot be listed (Permission denied)"


def test_user_armor_with_unknown_neighbor_warns_and_still_loads(curated, user) -> None:
    (user / "armors" / "u1.yaml").write_text(
        _UNSOURCED_ARMOR_YAML.format(id="U1", neighbor="NOPE"), encoding="utf-8",
    )
    (user / "armors" / "u2.yaml").write_text(
        _UNSOURCED_ARMOR_YAML.format(id="U2", neighbor="A1"), encoding="utf-8",   # curated: fine
    )
    registry = load_all(curated, user_root=user)
    assert registry.user_armor_ids == {"U1", "U2"}
    assert registry.user_data_warnings == (
        "user armor 'U1': unknown pqf_neighbor armor id 'NOPE'",
    )


def test_user_gun_with_bad_range_table_ids_warns_and_still_loads(curated, user) -> None:
    (user / "guns" / "u.yaml").write_text(
        _GUN_YAML.format(id="U_GUN") + "range_table_ids: [does_not_exist, T1]\n",
        encoding="utf-8",
    )
    registry = load_all(curated, user_root=user)
    assert registry.user_gun_ids == {"U_GUN"}
    assert sorted(registry.user_data_warnings) == [
        "user gun 'U_GUN': range_table 'T1' declares gun_id 'G1'",
        "user gun 'U_GUN': unknown range_table id 'does_not_exist'",
    ]
    # the curated gun and its table are unaffected
    assert [t.id for t in registry.range_tables_for("G1", "S1")] == ["T1"]
    assert registry.range_tables_for("U_GUN", "S1") == []


def test_user_range_table_matching_no_gun_and_shell_warns(curated, user) -> None:
    _write_table(user / "range_tables", "U_ORPHAN", gun="NO_SUCH_GUN")
    _write_table(user / "range_tables", "U_WRONG_SHELL", shell="S9")
    _write_table(user / "range_tables", "U_FOR_CURATED", mv=2425)   # a second table for G1/S1
    registry = load_all(curated, user_root=user)
    assert registry.user_range_table_ids == {"U_ORPHAN", "U_WRONG_SHELL", "U_FOR_CURATED"}
    assert sorted(registry.user_data_warnings) == [
        "user range_table 'U_ORPHAN' is for gun 'NO_SUCH_GUN', which is not in "
        "the registry; the table is never used",
        "user range_table 'U_WRONG_SHELL' is for shell 'S9', which gun 'G1' "
        "does not have; the table is never used",
    ]
    # a user table for a curated gun needs no listing and draws no warning
    assert [t.id for t in registry.range_tables_for("G1", "S1")] == ["T1", "U_FOR_CURATED"]
    assert registry.curated_data_warnings == ()


def test_user_range_table_row_problems(curated, user) -> None:
    _write_table(user / "range_tables", "U_BAD", rows=("1000,1,-5,1,2000,1", "2000,1,120,1,1900,1"))
    _write_table(user / "range_tables", "U_ODD", rows=("10000,5.05,5.01,13.24,2074,703",))
    registry = load_all(curated, user_root=user)
    assert registry.user_range_table_ids == {"U_ODD"}       # the bad one is left out
    warnings = sorted(registry.user_data_warnings)
    assert len(warnings) == 2
    assert warnings[0].startswith("user range table 'U_ODD', row at 10000 yd: angle of fall 5.01")
    assert warnings[1].startswith("user range_table U_BAD.yaml: U_BAD.csv line 2 (range 1000 yd): angle of fall -5")


def test_invalid_user_entries_are_left_out_with_the_reason(curated, user) -> None:
    (user / "guns" / "dup_shells.yaml").write_text(
        _GUN_YAML.format(id="U_DUP") + "  - {id: S1, type: HC, weight_lb: 90.0, weight_kg: 40.8}\n",
        encoding="utf-8",
    )
    (user / "guns" / "no_shells.yaml").write_text(
        _GUN_YAML.format(id="U_NONE").split("shells:")[0] + "shells: []\n", encoding="utf-8",
    )
    (user / "guns" / "bad_index.yaml").write_text(
        _GUN_YAML.format(id="U_IDX").replace(
            "id: S1,", "id: S1, fh80_nation_index: 9, fh80_projectile_index: 1,"),
        encoding="utf-8",
    )
    (user / "guns" / "one_bad_of_two.yaml").write_text(
        _GUN_YAML.format(id="U_PARTIAL") + "  - {id: S2, type: NOPE, weight_lb: 1, weight_kg: 1}\n",
        encoding="utf-8",
    )
    (user / "armors" / "bad_pe.yaml").write_text(
        _ARMOR_YAML.format(id="U_PE").replace("pct_elongation: 0.25", "pct_elongation: 25"),
        encoding="utf-8",
    )
    (user / "armors" / "bad_fh.yaml").write_text(
        _ARMOR_YAML.format(id="U_FH") + "fh80_armor_index: 99\n", encoding="utf-8",
    )

    registry = load_all(curated, user_root=user)

    assert registry.user_armor_ids == frozenset()
    # a gun with one valid shell left still loads, with that shell only
    assert registry.user_gun_ids == {"U_PARTIAL"}
    assert [s.id for s in registry.guns["U_PARTIAL"].shells] == ["S1"]
    text = "\n".join(registry.user_data_warnings)
    assert "user gun dup_shells.yaml: gun 'U_DUP' has more than one shell with id 'S1'" in text
    assert "user gun no_shells.yaml: gun 'U_NONE' lists no shells" in text
    assert "user gun bad_index.yaml: shell 'S1': fh80_nation_index must be 1-8" in text
    assert "user gun bad_index.yaml: none of the gun's shells is valid, so the gun is left out" in text
    assert "user gun one_bad_of_two.yaml: shell 'S2': type: Input should be" in text
    assert "user armor bad_pe.yaml: pct_elongation: pct_elongation is a fraction" in text
    assert "user armor bad_fh.yaml: fh80_armor_index: fh80_armor_index must be 1-25" in text
    # curated data is untouched
    assert set(registry.guns) == {"G1", "U_PARTIAL"} and set(registry.armors) == {"A1"}


# ----- warnings carry the ids of the records they are about --------------------


def test_warnings_can_be_looked_up_by_the_exact_record_id(curated, user) -> None:
    """A view shows a warning next to a result that drew on the record. The
    lookup is by whole id: table `T1` must not pick up the warnings of `T10`
    or of a gun whose id merely contains `T1`."""
    _write_table(curated / "range_tables", "T1", rows=("10000,5.05,5.01,13.24,2074,703",))
    _write_table(curated / "range_tables", "T10", gun="G_TYPO")
    (user / "armors" / "u1.yaml").write_text(
        _UNSOURCED_ARMOR_YAML.format(id="U1", neighbor="NOPE"), encoding="utf-8",
    )
    (user / "armors" / "clash.yaml").write_text(_ARMOR_YAML.format(id="A1"), encoding="utf-8")
    (user / "armors" / "broken.yaml").write_text("not: [valid", encoding="utf-8")
    _write_table(user / "range_tables", "U_T1_ODD", rows=("10000,5.05,5.01,13.24,2074,703",))

    registry = load_all(curated, user_root=user)

    [t1] = registry.data_warnings_for("T1")
    assert t1.startswith("range table 'T1', row at 10000 yd")
    [t10] = registry.data_warnings_for("T10")
    assert t10.startswith("range table 'T10' is for gun 'G_TYPO'")
    assert registry.data_warnings_for("U1") == [
        "user armor 'U1': unknown pqf_neighbor armor id 'NOPE'"
    ]
    # the curated armor a user file tried to redefine: the shot uses the curated one
    assert registry.data_warnings_for("A1") == [
        "user armor 'A1' collides with curated entry; curated wins"
    ]
    [odd] = registry.data_warnings_for("U_T1_ODD")
    assert odd.startswith("user range table 'U_T1_ODD', row at 10000 yd")
    # several ids at once, each warning once, curated before user
    assert registry.data_warnings_for("U1", "T1", "T1") == [t1, registry.data_warnings_for("U1")[0]]
    # ids that merely occur inside other ids or texts match nothing
    for not_a_record in ("T", "G1", "G_TYPO", "NOPE", "S1", "", "row"):
        assert registry.data_warnings_for(not_a_record) == [], not_a_record
    assert registry.data_warnings_for() == []

    # every attributed warning is one of the two public lists, and the file
    # that could not be parsed is in the list but attributed to no record
    listed = set(registry.curated_data_warnings) | set(registry.user_data_warnings)
    assert {text for text, _ in registry.warning_record_ids} <= listed
    [unparsed] = [w for w in registry.user_data_warnings if "broken.yaml" in w]
    assert unparsed not in {text for text, _ in registry.warning_record_ids}
