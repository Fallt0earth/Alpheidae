"""Loader smoke test: verify the bundled YAML/CSV files load cleanly."""

from __future__ import annotations

from pathlib import Path

import pytest

from facehard2.data.loader import DataValidationError, load_all
from facehard2.data.models import ArmorType, ShellType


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
    assert len(rt.rows) == 9  # 5kyd .. 42345yd from BuOrd OP 770
    # Spot-check row 5 (20000 yd)
    row_20k = next(r for r in rt.rows if r.range_yd == 20000)
    assert row_20k.aof_deg == 14.92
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
    """FACEHARD2_DOSBOX_EXE env var must take precedence over auto-discovery."""
    from facehard2.data.packaging import find_dosbox_exe

    fake_exe = tmp_path / "fake_dosbox.exe"
    fake_exe.write_bytes(b"")
    monkeypatch.setenv("FACEHARD2_DOSBOX_EXE", str(fake_exe))
    assert find_dosbox_exe() == fake_exe


def test_find_dosbox_exe_returns_none_when_missing(tmp_path, monkeypatch) -> None:
    """Missing dosbox returns None (caller raises a friendly SystemExit)."""
    from facehard2.data.packaging import find_dosbox_exe

    monkeypatch.setenv("FACEHARD2_DOSBOX_EXE", str(tmp_path / "nope.exe"))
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
    the facehard2 application directory."""
    from facehard2.data.packaging import user_data_root

    p = user_data_root()
    assert p.name == "user_data"
    assert p.parent.name == "facehard2"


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
